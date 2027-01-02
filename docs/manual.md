# museum manual

## Settings

`museum.toml` holds the settings. [The example](../museum.toml) explains each one. museum
takes the first file that exists: `$MUSEUM_SETTINGS`, `/data/museum.toml`,
`/app/museum.toml`. A `style.css` in the same folder adds your own styles. Restart the
container after a change. A wrong setting stops the start, with a message in the log.

The address must be a host of its own, such as `https://gallery.example.org`. A path such
as `https://example.org/gallery` does not work.

| Variable                | Meaning                                                 |
| ----------------------- | ------------------------------------------------------- |
| `MUSEUM_PASSWORD`       | the password of the editor, at least 12 characters      |
| `MUSEUM_PASSWORD_FILE`  | a file with the password, for container secrets         |
| `MUSEUM_WORKERS`        | images converted at once (default: from CPU and memory) |
| `MUSEUM_MAX_FILE_BYTES` | the largest upload (default 8 GiB)                      |
| `MUSEUM_HUGO_THREADS`   | threads of the site build (default 2)                   |
| `MUSEUM_HUGO_MEMLIMIT`  | memory that the site build aims for (default `1GiB`)    |

## Sign in to the editor

The editor is on port 8081 and asks for the password. Without a password it does not start.
The password travels with every request: use HTTPS for each connection that leaves the machine.

With a login proxy (authentik, Authelia, oauth2-proxy), set `proxy_user` and `proxy_header`.
The editor then trusts that header and ignores the password. **Only the proxy may reach port
8081**, and it must remove this header from what visitors send. Pass the `Host` header on:
the editor compares it with the origin of each change.

## Add something

1. Open the editor. Type a name under **new item**, such as `evening-walk`. It becomes the address.
2. Choose **album** (a grid of images and videos) or **piece** (one work, with text or audio).
3. Drop files on the page. Set the title, date, description and tags.
4. Click a tile for its title, caption, order, crop and rotation, or to make it the cover.
5. Press **publish**. The list shows the progress. If it fails, the draft comes back with the reason.

To change an item, open it, edit and publish again. Files that did not change are not
converted again. Files that you remove go to `/data/trash`.

To delete an item, remove its folders and build the pages again:

```sh
docker exec museum rm -r /data/content/albums/evening-walk /data/originals/album/evening-walk
docker exec museum museum rebuild
```

The sample album is `placeholders`.

| Type  | Formats                                |
| ----- | -------------------------------------- |
| Image | `jpg png webp avif tif heic`           |
| Video | `mov mp4 m4v 3gp mkv webm`             |
| Audio | `mp3 m4a wav flac ogg`, only in pieces |

Give the container 2 GB of memory. Images above about 35 megapixels need more.

## Folders without the editor

A folder with a `manifest.toml` in `/data/incoming/` is published too. Copy it under a hidden
name (`.evening-walk`) and rename it when it is complete. `museum edit uploads/` opens the
editor for such folders on your own computer:

```sh
uvx --from git+https://github.com/bfeitknecht/museum museum edit uploads/
```

```toml
kind = "album" # or "piece"
title = "Evening walk"
date = 2026-11-07T18:30:00
description = "*Markdown* works." # optional, like everything below
tags = ["zurich"]
thumbnail = "street.jpg"          # the cover. Without it: a mosaic
thumbnail_focus = [50, 30]        # the visible part of the cover, in percent
sort = "date"                     # by capture date. Default: "position"
piece_type = "poem"               # for a piece: any label

[[media]] # only for files that need more than their file name
file = "street.jpg"
title = "Street after rain"
caption = "Zurich, *late*."
position = 1
rotate = 90                 # degrees clockwise
crop = [0.1, 0.1, 0.8, 0.8] # x, y, width, height, after the rotation
```

The text of a piece is one `.md` file in the folder. Do not use `? * [ ]` in file names.

## Position and camera data

museum publishes camera, lens, exposure, flash, capture time, artist and copyright. It
drops everything else.

With `gps = false`, it also removes the position from images, videos and audio. Audio files
and videos then lose all their tags. With `gps = true`, the viewer shows the coordinates and the
nearest town. museum finds the town without a network request.

After you turn `gps` off, run `docker exec museum museum metadata`. It cleans what is already
published. The originals in `/data/originals` keep their data and are never served.

## Mixtapes

`mixtapes = "https://…"`, the address of a [polyphony](https://github.com/bfeitknecht/polyphony)
site, adds a third kind: a track list with share links and a QR code. Turning it off later does
not remove published mixtapes.

Run `museum mixtape https://music.example.org/Abcd1234 folder` to read a short link from
the configured site. When you publish, museum sends the title, source and tracks to that
site. Anyone with the short link or QR code can read the stored playlist. Both operations
need a connection to polyphony.

## Commands

`docker exec museum museum COMMAND`:

| Command    | Task                                                            |
| ---------- | --------------------------------------------------------------- |
| `rebuild`  | build the pages again                                           |
| `metadata` | reduce published files to the kept data, then rebuild           |
| `variants` | make missing small copies, then rebuild                         |
| `upright`  | turn published images with a rotation tag upright, then rebuild |

## The volume

| Folder       | Content                                           |
| ------------ | ------------------------------------------------- |
| `originals/` | what you uploaded. **Back this up.** Never served |
| `content/`   | the published items for Hugo. Back this up too    |
| `drafts/`    | items that you edit                               |
| `incoming/`  | items on their way to the gallery                 |
| `trash/`     | files that you removed from an item               |
| `public/`    | the pages. museum can make them again             |

## Your own image

```dockerfile
FROM ghcr.io/bfeitknecht/museum:v0.1.0
COPY museum.toml style.css /app/
COPY static/ /app/static/
```

`/health` on port 8080 answers when the server runs.
