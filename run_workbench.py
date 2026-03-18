from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from streamlit.web.cli import main as streamlit_main


if __name__ == "__main__":
    sys.argv = ["streamlit", "run", str(ROOT_DIR / "app" / "ui" / "Home.py"), *sys.argv[1:]]
    raise SystemExit(streamlit_main())
