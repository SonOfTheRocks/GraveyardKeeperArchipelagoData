import json
import shutil
import tempfile
import unittest
from pathlib import Path

from . import validation

ROOT = validation.ROOT
DataValidationError = validation.DataValidationError
load_and_validate = validation.load_and_validate


class TestTechnologies(unittest.TestCase):
    def test_technologies_are_validated_as_runtime_data(self):
        data = load_and_validate()
        self.assertEqual(184, len(data["technologies"]))
        self.assertEqual(487, len({location for technology in data["technologies"].values()
                                  for location in technology["locations"]}))
        for game_id, technology in data["technologies"].items():
            with self.subTest(technology=game_id):
                if technology.get("quest_unlock"):
                    self.assertIn(len(technology["locations"]), (1, 3))
                else:
                    expected = 0 if "quest_reward" in technology else 1 if "recipe_item" in technology else 3
                    self.assertEqual(expected, len(technology["locations"]))

    def test_invalid_technology_metadata_is_rejected(self):
        for change in ("missing check", "duplicate check", "unknown dlc", "duplicate region",
                       "extra book check", "extra quest check", "book with direct quest unlock"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / "data"
                shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
                technologies = json.loads((root / "technologies.json").read_text(encoding="utf-8"))
                first = next(key for key, value in technologies.items()
                             if not {"recipe_item", "quest_reward", "quest_unlock"} & value.keys())
                second = next(key for key in technologies if key != first)
                if change == "missing check":
                    technologies[first]["locations"].pop()
                elif change == "duplicate check":
                    technologies[first]["locations"][1] = technologies[first]["locations"][0]
                elif change == "unknown dlc":
                    technologies[first]["dlc"] = "UNKNOWN"
                elif change == "duplicate region":
                    technologies[second]["region"] = technologies[first]["region"]
                elif change == "book with direct quest unlock":
                    next(value for value in technologies.values() if "recipe_item" in value)["quest_unlock"] = True
                else:
                    field = "recipe_item" if change == "extra book check" else "quest_reward"
                    target = next(value for value in technologies.values() if field in value)
                    target["locations"].append("Unexpected research check")
                (root / "technologies.json").write_text(json.dumps(technologies), encoding="utf-8")
                with self.assertRaises(DataValidationError):
                    load_and_validate(root)
