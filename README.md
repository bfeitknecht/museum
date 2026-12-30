# museum

A gallery that you host yourself, for photos, video, audio and writing. You add and edit
everything in the browser. The pages are static and work without JavaScript.

- **Albums and pieces**, with tags, a fullscreen viewer, and RSS and Atom feeds.
- **An editor** for titles, captions, order, cover, crop and rotation, with drafts.
- **Your originals stay private.** museum publishes lossless WebP and small copies, so
  that pages load fast. Videos become WebM.
- **Camera data** next to each photo. The position is off by default, and museum then
  removes it from the published files too.

## Start

```sh
docker run -p 8080:8080 -p 127.0.0.1:8081:8081 -v museum:/data \
  -e MUSEUM_PASSWORD='a long password' ghcr.io/bfeitknecht/museum
```

The gallery is at <http://localhost:8080>. The editor is at <http://localhost:8081>, with
any user name and your password. A sample album shows what a gallery looks like.

For a real gallery, take [compose.yaml](compose.yaml) and [museum.toml](museum.toml), and
read [the manual](docs/manual.md). Before you open the editor to a network, put HTTPS in
front of it.

## Develop

```sh
just serve         # the pages of the sample gallery, http://127.0.0.1:8080
just check         # everything CI runs
just build --run   # the container, with the editor
```

You need Nix. `direnv` or `nix develop` loads the tools.

```text
src/museum/   processor, editor, supervisor (Python, no packages)
layouts/      Hugo templates
static/       CSS, fonts, icon, keyboard script
content/      the sample gallery
```

[exhib](https://github.com/bfeitknecht/exhib) is a gallery built with museum:
[gallery.0xbf.ch](https://gallery.0xbf.ch).

## Credits

Place names: [GeoNames](https://www.geonames.org), CC BY 4.0. Font:
[Commit Mono](https://commitmono.com), OFL.

## License

[MIT](LICENSE).
