"""Platform compatibility checks for Windows development hosts."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parent

# Setting a sys.modules entry to None makes the next import raise ImportError,
# which reproduces a Windows host where termios and fcntl do not exist.
_WITHOUT_POSIX = (
    "import sys\n"
    "sys.modules['termios'] = None\n"
    "sys.modules['fcntl'] = None\n"
)


def _run(code):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(RUNTIME_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("BREWIE_AVR_ENABLED", "0")
    return subprocess.run(
        [sys.executable, "-c", _WITHOUT_POSIX + code],
        cwd=str(RUNTIME_DIR), env=env, capture_output=True, text=True, timeout=60,
    )


class WindowsImportTests(unittest.TestCase):
    def test_avr_serial_imports_without_posix_modules(self):
        result = _run("import avr_serial\nprint(avr_serial.termios is None)\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "True")

    def test_opening_serial_port_fails_cleanly_without_posix_modules(self):
        result = _run(
            "import avr_serial\n"
            "bridge = avr_serial.AvrSerialBridge(enabled=False, safe_start=False)\n"
            "try:\n"
            "    bridge._open_serial()\n"
            "except avr_serial.AvrSerialError as error:\n"
            "    print('clean:', error)\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("clean:", result.stdout)
        self.assertIn("POSIX", result.stdout)

    def test_editor_backend_imports_without_posix_modules(self):
        result = _run("import editor_backend\nprint('ok')\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip().splitlines()[-1], "ok")


if __name__ == "__main__":
    unittest.main()
