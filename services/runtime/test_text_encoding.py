"""Text files are always read and written as UTF-8.

Windows uses a legacy code page (cp1252) as Python's default file encoding,
so a procedure label like "°C" (UTF-8 bytes C2 B0) was shown as "Â°C".
These tests run the backend under a non-UTF-8 default to reproduce that.
"""

import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent

# Force a non-UTF-8 default encoding (like Windows' cp1252) on Linux/macOS.
LEGACY_ENV = {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}


def run_with_legacy_encoding(code, workdir):
    env = os.environ.copy()
    env.update(LEGACY_ENV)
    env["PYTHONPATH"] = str(RUNTIME) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("BREWIE_AVR_ENABLED", "0")
    env["BREWIE_PAIRING_FILE"] = str(Path(workdir) / "pairings.json")
    env["UI_STATE_FILE"] = str(Path(workdir) / "ui.json")
    return subprocess.run([sys.executable, "-c", code], cwd=str(RUNTIME), env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


class LegacyDefaultEncodingTests(unittest.TestCase):
    def test_yaml_with_degree_sign_round_trips_as_utf8(self):
        with tempfile.TemporaryDirectory() as workdir:
            source = Path(workdir) / "proc.yml"
            source.write_bytes("label: Mash temperature\nunit: °C\n".encode("utf-8"))
            result = run_with_legacy_encoding(
                "import sys, editor_backend as e\n"
                f"data = e.load_yaml_file({str(source)!r})\n"
                "sys.stdout.buffer.write(data['unit'].encode('utf-8'))\n"
                f"e.save_yaml_file({str(source)!r}, data)\n",
                workdir,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "°C")
            self.assertIn("°C".encode("utf-8"), source.read_bytes())


class SourceScanTests(unittest.TestCase):
    def test_every_text_mode_open_names_an_encoding(self):
        offenders = []
        for path in sorted(RUNTIME.glob("*.py")):
            if path.name.startswith("test_"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name not in {"open", "read_text", "write_text"}:
                    continue
                if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                        and node.func.value.id == "os":
                    continue  # os.open works on bytes
                mode = next((a.value for a in node.args[1:2] if isinstance(a, ast.Constant)), "r")
                if name == "open" and "b" in str(mode):
                    continue
                if not any(keyword.arg == "encoding" for keyword in node.keywords):
                    offenders.append(f"{path.name}:{node.lineno}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
