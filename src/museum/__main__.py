"""The ``museum`` command.

In the image (the container runs ``museum serve``):

- ``museum serve``     the supervisor: watcher, SWS and the web editor.
- ``museum watch``     watch the inbox and publish uploads (forever).
- ``museum rebuild``   rebuild the public site once.
- ``museum variants``  make the missing small copies of every image, then rebuild.
- ``museum metadata``  bring published files to the kept metadata, then rebuild.
- ``museum upright``   turn published images with a rotation tag upright, then rebuild.
- ``museum web``       the gallery editor on the data volume.

On your computer:

- ``museum edit [folder] [--port N] [--no-browser]``  the manifest editor on
  ``uploads/``.
- ``museum mixtape <link> <folder>``  write the manifest of a mixtape from a polyphony share link.
- ``museum config``    print the Hugo configuration that the settings give.
"""

from __future__ import annotations

import sys

USAGE = "usage: museum {serve|watch|rebuild|variants|metadata|upright|web|edit|mixtape|config} [args]"


def main() -> int:
    command, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    # Import late: `museum edit` runs on a computer with none of the image tools.
    if command == "serve" and not args:
        from .supervisor import main as run
    elif command == "watch" and not args:
        from .watch import main as run
    elif command == "rebuild" and not args:
        from .watch import rebuild as run
    elif command == "variants" and not args:
        from .watch import variants as run
    elif command == "metadata" and not args:
        from .watch import metadata as run
    elif command == "upright" and not args:
        from .watch import upright as run
    elif command == "web" and not args:
        from .web import main as run
    elif command == "config" and not args:
        from .settings import hugo_config

        print(hugo_config(), end="")
        return 0
    elif command == "edit":
        from .editor.local import main as run

        return run(args)
    elif command == "mixtape":
        from .mixtape import main as run

        return run(args)
    else:
        print(USAGE, file=sys.stderr)
        return 2
    return run() or 0


if __name__ == "__main__":
    sys.exit(main())
