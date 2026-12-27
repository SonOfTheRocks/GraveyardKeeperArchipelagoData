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
    def test_multi_node_parent_cycle_is_rejected_by_the_validator(self):
        original_load = validation._load

        def cyclic_parents(path):
            result = original_load(path)
            if path.name == "technologies.json":
                first, second = list(result)[:2]
                result[first]["parents"] = [second]
                result[second]["parents"] = [first]
            return result

        from unittest.mock import patch
        with patch.object(validation, "_load", side_effect=cyclic_parents):
            with self.assertRaisesRegex(DataValidationError, "cyclic parent dependencies"):
                load_and_validate()

    def test_technologies_are_validated_as_runtime_data(self):
        data = load_and_validate()
        self.assertEqual(184, len(data["technologies"]))
        self.assertEqual(552, len({location for technology in data["technologies"].values()
                                  for location in technology["locations"]}))
        for game_id, technology in data["technologies"].items():
            with self.subTest(technology=game_id):
                self.assertEqual(3, len(technology["locations"]))

    def test_research_only_dialogues_have_three_checks_per_technology(self):
        data = load_and_validate()
        for game_id, name in (("Vegetable dishes", "Vegetable Dishes"), ("Fish", "Fish Dishes"),
                              ("French cuisine", "Egg Dishes"), ("Gathering", "Gathering"), ("Bread", "Bread"),
                              ("First slice", "First Slice"), ("Grave plate", "Humble Marker"), ("Iron", "Iron")):
            with self.subTest(technology=game_id):
                technology = data["technologies"][game_id]
                self.assertIs(technology["quest_unlock"], True)
                self.assertEqual([f"{name} - Unlock {index}" for index in range(1, 4)], technology["locations"])
                self.assertFalse(any(trigger.get("technology_id") == game_id
                                     for triggers in data["triggers"].values() for trigger in triggers))

    def test_campfire_covers_optional_camp_research(self):
        technologies = load_and_validate()["technologies"]
        marked = {key for key, value in technologies.items() if value.get("campfire_research")}
        camp = {key for key, value in technologies.items() if value["dlc"] == "GAME_OF_CRONE"}
        self.assertEqual(camp - {"tech_bag_universal", "tech_bag_universal_big"}, marked)
        self.assertEqual(20, len(marked))

    def test_invalid_technology_metadata_is_rejected(self):
        for change in ("missing check", "duplicate check", "unknown dlc", "duplicate region",
                       "extra book check", "extra quest check", "manual research with a book"):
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
                elif change == "manual research with a book":
                    technologies["Vegetable set"]["manual_research"] = True
                else:
                    if change == "extra book check":
                        target = next(value for value in technologies.values() if "recipe_item" in value)
                    else:
                        target = technologies[first]
                        target["quest_reward"] = "Tutorial - Get First Flesh"
                    target["locations"].append("Unexpected research check")
                (root / "technologies.json").write_text(json.dumps(technologies), encoding="utf-8")
                with self.assertRaises(DataValidationError):
                    load_and_validate(root)
