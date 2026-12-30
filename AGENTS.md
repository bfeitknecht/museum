# museum

GitHub is `origin`. Push there. The knot is a mirror. Run `just release` only on request.

## Boundaries

- Nothing about one gallery belongs here. It goes in the settings (`src/museum/settings.py`).
- `gps` is off by default. Then no published file may hold a position. `tests/` checks this.
- The editor never starts without a login. Keep the Origin check on every write.
- Never write to `originals/`. Never publish an original.
- The pages work without JavaScript. Only the viewer has a keyboard script.
- [exhib](https://github.com/bfeitknecht/exhib) builds on the image. Keep `/data`, `/app/museum.toml`,
  `/app/static`, the ports and the commands stable.

## Finish

- Run `just fmt`, then `just check`. CI runs the same checks.
- For the image or the editor, also run `just build --run`.
- Update [docs/manual.md](docs/manual.md) and `museum.toml` when a setting or a manifest key changes.
