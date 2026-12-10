"""The release package must contain every backend module."""

import re
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
PACKAGE_SCRIPT = RUNTIME.parents[1] / "packaging/scripts/package-release.sh"


class ReleasePackageTests(unittest.TestCase):
    def test_every_backend_module_is_packaged(self):
        script = PACKAGE_SCRIPT.read_text(encoding="utf-8")
        packaged = set(re.findall(r'\$RUNTIME_ROOT/([A-Za-z0-9_]+\.py)', script))
        modules = {path.name for path in RUNTIME.glob("*.py") if not path.name.startswith("test_")}
        self.assertEqual(sorted(modules - packaged), [])


if __name__ == "__main__":
    unittest.main()
