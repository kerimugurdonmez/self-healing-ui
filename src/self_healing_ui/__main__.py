"""Allow running via `python -m self_healing_ui`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
