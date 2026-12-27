import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from . import _import_tool, validation

audit = _import_tool("audit_checkouts")


class TestCheckoutAudit(unittest.TestCase):
    def test_selected_identical_checkouts_match(self):
        self.assertEqual([], audit.compare_checkouts(validation.ROOT, validation.ROOT))

    def test_runtime_differences_are_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "data"
            shutil.copytree(validation.ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            path = root / "item_grants.json"
            grants = validation._load(path)
            grants["ITEM_RED_RESEARCH_POINTS"]["amount"] += 1
            path.write_text(json.dumps(grants), encoding="utf-8")
            self.assertEqual(["grants"], audit.compare_checkouts(validation.ROOT, root))

    def test_missing_explicit_checkout_fails_instead_of_skipping(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = subprocess.run([sys.executable, str(validation.ROOT / "audit_checkouts.py"),
                                     "--left", str(validation.ROOT), "--right", str(Path(temporary) / "missing")],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(1, result.returncode)
            self.assertIn("Could not load", result.stderr)
