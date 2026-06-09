"""Allow `python -m davinci_util` to launch the GUI."""
from .gui.app import main

raise SystemExit(main())
