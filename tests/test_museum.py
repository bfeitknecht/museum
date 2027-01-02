"""Real conversions in a temporary library. Needs the tools of the Nix shell."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "a long password"
# A process has one set of settings, so each test of them starts its own.
PREAMBLE = "from museum import bundle, watch, web\n"


def run(data: Path, code: str, settings: str = "", **env: str) -> str:
    file = data / "museum.toml"
    file.write_text(settings)
    done = subprocess.run(
        [sys.executable, "-c", PREAMBLE + code],
        env=os.environ
        | {"MUSEUM_DATA": str(data), "MUSEUM_APP": str(ROOT), "TZ": "UTC"}
        | {"MUSEUM_SETTINGS": str(file), "PYTHONPATH": str(ROOT / "src")}
        | env,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode:
        raise AssertionError(done.stderr)
    return done.stdout


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def exif(path: Path) -> dict:
    out = subprocess.run(
        ["exiftool", "-j", "-n", str(path)], capture_output=True, check=True
    )
    return json.loads(out.stdout)[0]


class Library(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name)

    def upload(self, slug: str, manifest: str) -> Path:
        folder = self.data / "incoming" / slug
        folder.mkdir(parents=True)
        (folder / "manifest.toml").write_text(
            f'title = "Test"\ndate = 2026-01-02T03:04:05\n{manifest}'
        )
        return folder

    def photo(self, folder: Path) -> None:
        path = folder / "a-photo.jpg"
        ffmpeg("-f", "lavfi", "-i", "testsrc=s=640x480", "-frames:v", "1", str(path))
        subprocess.run(
            ["exiftool", "-q", "-overwrite_original", "-Model=Test camera"]
            + ["-GPSLatitude=47.3769", "-GPSLatitudeRef=N"]
            + ["-GPSLongitude=8.5417", "-GPSLongitudeRef=E", str(path)],
            check=True,
        )

    def publish(self, slug: str, settings: str = "") -> None:
        code = "watch.prepare_library()\n"
        code += f"bundle.publish_bundle(watch.INCOMING / {slug!r})"
        run(self.data, code, settings)


class Gps(Library):
    def media(self) -> None:
        folder = self.upload("walk", 'kind = "piece"\n')
        self.photo(folder)
        place = ["-metadata", "location=+47.3769+008.5417/"]
        ffmpeg(
            *["-f", "lavfi", "-i", "testsrc=s=64x64:d=1"],
            *[*place, str(folder / "clip.mp4")],
        )
        ffmpeg(
            *["-f", "lavfi", "-i", "sine=d=1"],
            *[*place, str(folder / "sound.m4a")],
        )

    def published(self) -> dict[str, dict]:
        folder = self.data / "content/pieces/walk"
        return {n: exif(folder / n) for n in ("a-photo.webp", "clip.webm", "sound.m4a")}

    def has_place(self, tags: dict) -> bool:
        return "47.3" in json.dumps(tags) or "City" in tags

    def test_off_removes_the_position_from_every_file(self) -> None:
        self.media()
        self.publish("walk")
        for name, tags in self.published().items():
            self.assertFalse(self.has_place(tags), (name, tags))
        self.assertEqual(self.published()["a-photo.webp"]["Model"], "Test camera")
        page = (self.data / "public/pieces/walk/index.html").read_text()
        self.assertIn("Test camera", page)
        self.assertNotIn("Location", page)

    def test_on_shows_it_and_the_metadata_command_removes_it(self) -> None:
        self.media()
        self.publish("walk", "gps = true")
        for name, tags in self.published().items():
            self.assertTrue(self.has_place(tags), (name, tags))
        page = self.data / "public/pieces/walk/index.html"
        self.assertIn("Zürich", page.read_text())
        run(self.data, "watch.metadata()")
        for name, tags in self.published().items():
            self.assertFalse(self.has_place(tags), (name, tags))
        self.assertNotIn("Location", page.read_text())


class Settings(Library):
    def test_the_pages_use_them(self) -> None:
        (self.data / "style.css").write_text("body { color: rebeccapurple }")
        run(
            self.data,
            "watch.prepare_library(); watch.rebuild()",
            'name = "My \\"show\\""\naddress = "https://example.org"\n'
            'footer_name = "me"\nfooter_link = "https://example.org"',
        )
        page = (self.data / "public/index.html").read_text()
        self.assertIn('<h1>My "show"</h1>', page)
        self.assertIn("rebeccapurple", page)
        self.assertRegex(page, r'href="?https://example\.org"?>me<')
        feed = (self.data / "public/atom.xml").read_text()
        self.assertIn("https://example.org/albums/placeholders/", feed)
        self.assertNotIn("/mixtapes/", page)
        self.assertFalse((self.data / "public/mixtapes").exists())

    def test_mistakes_stop_the_start(self) -> None:
        for wrong in (
            "gsp = true",
            'gps = "yes"',
            'address = "example.org"',
            'address = "https://example.org/art"',
            'timezone = "Moon"',
            'style = "x"',
        ):
            with self.subTest(wrong), self.assertRaises(AssertionError):
                run(self.data, "", wrong)

    def test_a_date_without_a_zone_uses_the_setting(self) -> None:
        self.photo(self.upload("zone", 'kind = "album"\n'))
        self.publish("zone", 'timezone = "Asia/Tokyo"')
        page = self.data / "content/albums/zone/_index.md"
        self.assertIn("date = 2026-01-02T03:04:05+09:00", page.read_text())

    def test_mixtapes_need_a_polyphony_address(self) -> None:
        self.upload("tape", 'kind = "mixtape"\n[[tracks]]\ntitle = "a"\nartist = "b"\n')
        with self.assertRaisesRegex(AssertionError, "mixtapes are off"):
            self.publish("tape")
        requests = []

        class Links(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(
                    (
                        self.path,
                        json.loads(
                            self.rfile.read(int(self.headers["Content-Length"]))
                        ),
                    )
                )
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"id":"Abcd1234"}')

            def do_GET(self):
                requests.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(
                    b'{"name":"Test","tracks":[{"title":"a","artist":"b","link":"https://music.example.org/a"}]}'
                )

        server = HTTPServer(("127.0.0.1", 0), Links)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        site = f"http://127.0.0.1:{server.server_port}"
        settings = f'mixtapes = "{site}"'
        code = "from museum import mixtape\n"
        with self.assertRaisesRegex(AssertionError, "short link"):
            run(
                self.data,
                code + "mixtape.read_link('https://wrong.example/Abcd1234')",
                settings,
            )
        folder = self.data / "incoming/tape"
        run(
            self.data,
            code
            + f"assert mixtape.main(['{site}/Abcd1234?to=tidal', {str(folder)!r}]) == 0",
            settings,
        )
        self.publish("tape", settings)
        self.assertEqual(requests[0], "/api/links/Abcd1234")
        self.assertEqual(
            requests[1],
            (
                "/api/links",
                {
                    "name": "Test",
                    "tracks": [
                        {
                            "title": "a",
                            "artist": "b",
                            "link": "https://music.example.org/a",
                        }
                    ],
                },
            ),
        )
        page = (self.data / "public/mixtapes/tape/index.html").read_text()
        self.assertEqual(page.count(f"{site}/Abcd1234"), 4)
        self.assertIn(f"{site}/Abcd1234?to=tidal", page)
        self.assertIn("qr.svg", page)


class Editor(Library):
    def start(self, settings: str = "", **env: str) -> str:
        code = "web.PORT = 0\nweb.WRONG_PASSWORD_DELAY = 0\nserver = web.WebEditor()\n"
        code += "print(server.server_address[1], flush=True)\nserver.serve_forever()"
        file = self.data / "museum.toml"
        file.write_text(settings)
        process = subprocess.Popen(
            [sys.executable, "-c", PREAMBLE + code],
            env=os.environ
            | {"MUSEUM_DATA": str(self.data), "MUSEUM_APP": str(ROOT)}
            | {"MUSEUM_SETTINGS": str(file), "PYTHONPATH": str(ROOT / "src")}
            | env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        timer = threading.Timer(60, process.kill)
        timer.start()
        self.addCleanup(timer.cancel)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return f"127.0.0.1:{int(process.stdout.readline())}"

    def ask(self, host: str, path: str, method: str = "GET", **headers: str) -> int:
        request = urllib.request.Request(
            f"http://{host}{path}",
            method=method,
            headers={k.replace("_", "-"): v for k, v in headers.items()},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status
        except urllib.error.HTTPError as error:
            with error:
                return error.code

    def basic(self, password: str) -> str:
        return "Basic " + base64.b64encode(f"me:{password}".encode()).decode()

    def test_password_and_origin(self) -> None:
        host = self.start(MUSEUM_PASSWORD=PASSWORD)
        good = self.basic(PASSWORD)
        self.assertEqual(self.ask(host, "/"), 401)
        for wrong in ("Basic ?", self.basic("wrong"), self.basic(""), "Bearer x"):
            self.assertEqual(self.ask(host, "/", Authorization=wrong), 401)
        proxy = {"X_authentik_username": "me"}
        self.assertEqual(self.ask(host, "/", **proxy), 401)
        self.assertEqual(self.ask(host, "/", Authorization=good), 200)
        new = "/api/new?f=walk"
        self.assertEqual(self.ask(host, new, "POST", Authorization=good), 403)
        for origin, status in (
            ("https://evil.example", 403),
            ("null", 403),
            (f"http://{host}", 201),
        ):
            got = self.ask(host, new, "POST", Authorization=good, Origin=origin)
            self.assertEqual(got, status, origin)
        self.assertTrue((self.data / "drafts/walk").is_dir())

    def test_proxy_user(self) -> None:
        host = self.start(
            'proxy_user = "ada"\nproxy_header = "X-User"', MUSEUM_PASSWORD=PASSWORD
        )
        self.assertEqual(self.ask(host, "/", X_User="ada"), 200)
        self.assertEqual(self.ask(host, "/", X_User="eve"), 403)
        self.assertEqual(self.ask(host, "/", Authorization=self.basic(PASSWORD)), 403)

    def test_it_does_not_start_without_a_login(self) -> None:
        problem = "print(web.login_error())"
        self.assertIn(
            "set MUSEUM_PASSWORD", run(self.data, problem, MUSEUM_PASSWORD="")
        )
        self.assertIn("12", run(self.data, problem, MUSEUM_PASSWORD="short"))
        self.assertEqual(run(self.data, problem, MUSEUM_PASSWORD=PASSWORD), "\n")


if __name__ == "__main__":
    unittest.main()
