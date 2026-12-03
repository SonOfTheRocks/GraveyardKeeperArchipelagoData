"""Regressions against independently checked native targets, not the grant table itself."""
import json
import unittest
from unittest.mock import patch

from . import validation


class TestNativeGrants(unittest.TestCase):
    def test_berserk_grants_only_the_positive_native_effect(self):
        data = validation.load_and_validate()
        self.assertNotIn("ITEM_PBUFF_BERSERK_POISON", data["items"])
        self.assertNotIn("ITEM_PBUFF_BERSERK_POISON", data["grants"])
        self.assertEqual("buff_pot_berserk_damage", data["grants"]["ITEM_PBUFF_BERSERK_DMG"]["buff_id"])
        self.assertFalse(any(grant.get("buff_id") == "buff_pot_berserk_poison"
                             for grant in data["grants"].values()))

    def test_corrected_grants_match_their_native_sources(self):
        evidence = json.loads((validation.ROOT / "tests/fixtures/native_grant_targets.json").read_text(encoding="utf-8-sig"))
        grants = validation.load_and_validate()["grants"]
        self.assertEqual(7, len(evidence["cases"]))
        for key, case in evidence["cases"].items():
            with self.subTest(item=key, source=case["source"]):
                self.assertEqual(case["grant"], grants[key])

    def test_bundled_craft_ids_are_rejected_instead_of_granting_a_nonexistent_recipe(self):
        original_load = validation._load

        def bundled_paper(path):
            result = original_load(path)
            if path.name == "item_grants.json":
                result["ITEM_LEARN_CREATE_CLEAN_PAPER"]["craft_ids"] = ["paper_bad, paper_from_herb"]
            return result

        with patch.object(validation, "_load", side_effect=bundled_paper):
            with self.assertRaisesRegex(validation.DataValidationError, "one native craft"):
                validation.load_and_validate()


if __name__ == "__main__":
    unittest.main()
