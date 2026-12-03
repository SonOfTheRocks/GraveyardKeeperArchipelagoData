"""AP network names use Latin letters; native game IDs retain their exact Unicode."""
import unittest
from unittest.mock import patch

from . import validation


class TestNetworkNames(unittest.TestCase):
    def test_non_latin_letters_are_rejected_in_each_network_name_source(self):
        for source in ("item", "location", "research"):
            for letter in ("\u0441", "\u0421", "\u03f2"):
                original_load = validation._load

                def changed(path):
                    result = original_load(path)
                    if source == "item" and path.name == "permanent_buffs.json":
                        result["ITEM_PBUFF_BEER_THIRST"]["label"] = letter + "heese"
                    elif source == "location" and path.name == "locations.json":
                        next(iter(result.values()))["label"] = letter + "heck"
                    elif source == "research" and path.name == "technologies.json":
                        next(t for t in result.values() if t["locations"])["locations"][0] = letter + "heck"
                    return result

                with self.subTest(source=source, codepoint=f"U+{ord(letter):04X}"), \
                        patch.object(validation, "_load", side_effect=changed):
                    with self.assertRaisesRegex(validation.DataValidationError, "Latin letters.*U\\+"):
                        validation.load_and_validate()

    def test_latin_accents_are_allowed_in_network_names(self):
        original_load = validation._load

        def accented(path):
            result = original_load(path)
            if path.name == "permanent_buffs.json":
                result["ITEM_PBUFF_BEER_THIRST"]["label"] = "Caf\u00e9"
            return result

        with patch.object(validation, "_load", side_effect=accented):
            self.assertEqual("Caf\u00e9", validation.load_and_validate()["items"]["ITEM_PBUFF_BEER_THIRST"]["label"])

    def test_native_ids_are_kept_exactly_while_network_names_use_latin_letters(self):
        data = validation.load_and_validate()
        self.assertIn("\u0421omfort of faith", data["technologies"])
        self.assertNotIn("Comfort of faith", data["technologies"])
        item = data["items"]["ITEM_LEARN_CREATE_CHEESE_PATTY"]
        self.assertTrue(item["label"].isascii())
        self.assertEqual(["\u0441heese_patty"], data["grants"]["ITEM_LEARN_CREATE_CHEESE_PATTY"]["craft_ids"])


if __name__ == "__main__":
    unittest.main()
