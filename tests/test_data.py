import json
import unittest

from unittest.mock import patch

from . import validation

ROOT = validation.ROOT
DataValidationError = validation.DataValidationError
_load = validation._load
load_and_validate = validation.load_and_validate


class TestSharedData(unittest.TestCase):
    def test_manifest_version_requires_a_positive_integer(self):
        for value in (0, -1, True, 1.5, "28"):
            def invalid_manifest(path):
                return {"data_version": value} if path.name == "manifest.json" else _load(path)

            with self.subTest(value=value), patch.object(validation, "_load", side_effect=invalid_manifest):
                with self.assertRaises(DataValidationError):
                    load_and_validate()

    def test_casual_prayer_grants_the_native_sermon_book(self):
        self.assertEqual(
            {"type": "game_item", "item_id": "b_empty"},
            load_and_validate()["grants"]["ITEM_CASUAL_PRAYER"],
        )

    def test_research_point_rewards_give_twenty_five_points(self):
        grants = load_and_validate()["grants"]
        for color in ("RED", "GREEN", "BLUE"):
            with self.subTest(color=color):
                self.assertEqual(25, grants[f"ITEM_{color}_RESEARCH_POINTS"]["amount"])

    def test_shared_data_is_valid(self):
        data = load_and_validate()
        self.assertGreater(data["manifest"]["data_version"], 0)
        self.assertEqual(set(data["items"]), set(data["grants"]))

    def test_recipe_progression_must_be_calculated_by_the_apworld(self):
        def load_with_static_progression(path):
            result = _load(path)
            if path.name == "recipes.json" and "ITEM_LEARN_CREATE_ROOF_TILE" in result:
                result["ITEM_LEARN_CREATE_ROOF_TILE"]["classification"] = "PROGRESSION"
            return result

        with patch.object(validation, "_load", side_effect=load_with_static_progression):
            with self.assertRaisesRegex(DataValidationError, "recipe progression is determined by the APWorld"):
                load_and_validate()

    def test_schema_files_are_valid_json(self):
        for name in ("manifest.schema.json", "shared-data.schema.json"):
            with self.subTest(name=name):
                schema = json.loads((ROOT / "schemas" / name).read_text(encoding="utf-8"))
                self.assertEqual("https://json-schema.org/draft/2020-12/schema", schema["$schema"])

    def test_every_flow_trigger_has_a_runtime_node_id(self):
        data = load_and_validate()
        flow_triggers = [
            trigger
            for triggers in data["triggers"].values()
            for trigger in triggers
            if trigger["type"].startswith("flow_")
        ]

        self.assertEqual(299, len(flow_triggers))
        self.assertTrue(all(trigger["runtime_node_id"] > 0 for trigger in flow_triggers))

    def test_entering_morgue_uses_the_automatic_first_slice_technology(self):
        data = load_and_validate()

        self.assertTrue(data["technologies"]["First slice"]["quest_unlock"])
        self.assertNotIn("LOCATION_TUTORIAL_REWARD_ENTER_MORGUE_WITH_CORPSE", data["triggers"])

    def test_craft_completion_and_unlock_triggers_are_distinct(self):
        data = load_and_validate()

        flesh = data["triggers"]["LOCATION_TUTORIAL_REWARD_GET_FIRST_FLESH"]
        donkey = data["triggers"]["LOCATION_DONKEY_MEET"]

        self.assertTrue(all(trigger["type"] == "craft_completion_reward" for trigger in flesh))
        self.assertEqual("craft_unlock_reward", donkey[0]["type"])

    def test_merchant_loan_name_keeps_the_existing_answer_trigger(self):
        data = load_and_validate()
        key = "LOCATION_MERCHANT_REWARD_ACCEPT_LOAN"
        self.assertEqual("Merchant Reward - Accept Loan", data["locations"][key]["label"])
        self.assertEqual(
            [{"type": "flow_quest_reward", "graph": "npc_merchant", "node_id": "231",
              "runtime_node_id": 72, "answer_index": 0}],
            data["triggers"][key],
        )


if __name__ == "__main__":
    unittest.main()
