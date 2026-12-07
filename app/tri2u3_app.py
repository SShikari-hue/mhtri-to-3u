"""Entry point of the stand-alone app (PyInstaller)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tri2u3.gui import main  # noqa: E402

if __name__ == '__main__':
    main()
