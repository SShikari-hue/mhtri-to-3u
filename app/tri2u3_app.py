"""Entry point of the stand-alone app (PyInstaller)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if __name__ == '__main__':
    if '--selftest' in sys.argv:                 # checks the packaged app on made-up data, reads and writes nothing
        from tri2u3.selftest import main as selftest
        sys.exit(selftest())
    from tri2u3.gui import main
    main()
