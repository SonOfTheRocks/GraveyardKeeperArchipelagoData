import unittest
from unittest.mock import patch

from . import validation

def load_json_data(name):
    return validation._load(validation.ROOT / name)


class TestItemGrants(unittest.TestCase):
    def test_malformed_grant_payloads_are_rejected_by_the_validator(self):
        original_load = validation._load
        mutations = {
            "unknown type": {"type": "TODO", "reason": "unfinished"},
            "missing fields": {"type": "craft_unlock"},
            "empty stage": {"type": "progressive_craft_unlock", "stages": [[]]},
            "duplicate strings": {"type": "craft_unlock", "craft_ids": ["native", "native"]},
            "invalid scalar": {"type": "game_item", "item_id": " "},
            "boolean amount": {"type": "research_points", "color": "red", "amount": True},
        }
        for mutation, grant in mutations.items():
            def malformed(path):
                result = original_load(path)
                if path.name == "item_grants.json":
                    result["ITEM_BP_PROGRESSIVE_SAW"] = grant
                return result

            with self.subTest(mutation=mutation), patch.object(validation, "_load", side_effect=malformed):
                with self.assertRaises(validation.DataValidationError):
                    validation.load_and_validate()

    @classmethod
    def setUpClass(cls):
        data = validation.load_and_validate()
        cls.raw_items = data["items"]
        cls.raw_grants = data["grants"]

    def test_every_declared_item_has_exactly_one_grant_definition(self):
        self.assertEqual(self.raw_items.keys(), self.raw_grants.keys())

    def test_item_grants_use_supported_type_specific_schema(self):
        schemas = {
            "game_item": ({"item_id"}, set()),
            "craft_unlock": ({"craft_ids"}, set()),
            "progressive_craft_unlock": ({"stages"}, set()),
            "work_unlock": ({"work_ids", "perk_ids"}, set()),
            "progressive_work_unlock": ({"stages"}, set()),
            "perk_unlock": ({"perk_id", "craft_ids", "work_ids"}, set()),
            "permanent_buff": ({"buff_id", "resource_types", "icon"}, set()),
            "relation": ({"npc_id", "amount"}, set()),
            "research_points": ({"color", "amount"}, set()),
            "technology_unlock": ({"technology_ids"}, set()),
            "flow_script": ({"script_id"}, set()),
            "trap": ({"trap_id"}, set()),
            "TODO": ({"reason"}, set()),
        }
        for item_key, grant in self.raw_grants.items():
            with self.subTest(item=item_key):
                self.assertIsInstance(grant, dict)
                self.assertIn(grant.get("type"), schemas)
                required, optional = schemas[grant["type"]]
                self.assertFalse(required - grant.keys())
                self.assertFalse(grant.keys() - required - optional - {"type"})

    def test_scalar_grant_fields_have_valid_values(self):
        string_fields = {
            "item_id", "perk_id", "buff_id", "npc_id", "color", "reason", "script_id", "trap_id",
        }
        for item_key, grant in self.raw_grants.items():
            for field in string_fields & grant.keys():
                with self.subTest(item=item_key, field=field):
                    self.assertIsInstance(grant[field], str)
                    self.assertTrue(grant[field].strip())
            if "amount" in grant:
                with self.subTest(item=item_key, field="amount"):
                    self.assertIs(type(grant["amount"]), int)
                    self.assertGreater(grant["amount"], 0)

    def test_research_point_grants_use_supported_colors(self):
        research_grants = {
            item_key: grant
            for item_key, grant in self.raw_grants.items()
            if grant["type"] == "research_points"
        }
        self.assertEqual(
            {
                "ITEM_RED_RESEARCH_POINTS",
                "ITEM_GREEN_RESEARCH_POINTS",
                "ITEM_BLUE_RESEARCH_POINTS",
            },
            research_grants.keys(),
        )
        self.assertEqual(
            {"red", "green", "blue"},
            {grant["color"] for grant in research_grants.values()},
        )
        self.assertEqual({25}, {grant["amount"] for grant in research_grants.values()})

    def test_list_grant_fields_contain_only_unique_strings(self):
        list_fields = {
            "craft_ids", "work_ids", "perk_ids", "resource_types", "technology_ids",
        }
        for item_key, grant in self.raw_grants.items():
            for field in list_fields & grant.keys():
                values = grant[field]
                with self.subTest(item=item_key, field=field):
                    self.assertIsInstance(values, list)
                    self.assertTrue(all(isinstance(value, str) and value for value in values))
                    self.assertEqual(len(values), len(set(values)))

    def test_progressive_stages_are_non_empty_lists_of_unique_ids(self):
        for item_key, grant in self.raw_grants.items():
            if "stages" not in grant:
                continue
            with self.subTest(item=item_key):
                self.assertIsInstance(grant["stages"], list)
                self.assertTrue(grant["stages"])
                for stage in grant["stages"]:
                    self.assertIsInstance(stage, list)
                    self.assertTrue(stage)
                    self.assertTrue(all(isinstance(value, str) and value for value in stage))
                    self.assertEqual(len(stage), len(set(stage)))

    def test_technology_group_grants_match_declared_research_roots(self):
        unlocks = load_json_data("items/unlocks.json")
        technology_grants = {
            item_key: grant
            for item_key, grant in self.raw_grants.items()
            if grant["type"] == "technology_unlock"
        }

        self.assertEqual(unlocks.keys(), technology_grants.keys())
        for item_key, unlock in unlocks.items():
            with self.subTest(item=item_key):
                self.assertEqual(
                    len(unlock["researches"]),
                    len(technology_grants[item_key]["technology_ids"]),
                )

    def test_item_grants_have_no_unresolved_todos(self):
        unresolved = {
            item_key: grant["reason"]
            for item_key, grant in self.raw_grants.items()
            if grant["type"] == "TODO"
        }
        self.assertEqual({}, unresolved)

    def test_unlocks_have_progression_classification(self):
        unlocks_json = load_json_data("items/unlocks.json")
        for unlock_name, unlock_json in unlocks_json.items():
            self.assertEqual(
                unlock_json["classification"],
                "PROGRESSION",
                f"unlock '{unlock_name}' does not have PROGRESSION classification!"
            )

    def test_blueprint_defaults_are_filler_or_useful(self):
        decorative_items = [
            "ITEM_BP_BURNING_WITCH",
            "ITEM_BP_BISHOPS_CHOICE",
            "ITEM_BP_INQUISITORS_JOY",
            "ITEM_BP_MS_CHARM_MONROE",
            "ITEM_BP_DONKEYS_OF_THE_WORLD_UNITE",
            "ITEM_BP_SPICY_ORANGE"
        ]
        item_root = validation.ROOT / "items"
        blueprint_filenames = (entry for entry in (path for path in sorted(item_root.rglob("*.json")) if "unused" not in path.relative_to(item_root).parts) if entry.name == "blueprints.json")
        for blueprint_filename in blueprint_filenames:
            for blueprint_name, blueprint_json in validation._load(blueprint_filename).items():
                with self.subTest(file=str(blueprint_filename), blueprint=blueprint_name):
                    if blueprint_name in decorative_items:
                        self.assertEqual(
                            blueprint_json["classification"],
                            "FILLER",
                            f"decorative blueprint '{blueprint_name}' doesn't have FILLER classification!"
                        )
                    else:
                        self.assertIn(
                            blueprint_json["classification"],
                            ["FILLER", "USEFUL"],
                            f"blueprint '{blueprint_name}' has invalid classification!"
                        )

    def test_all_items_have_dlc_classification(self):
        item_root = validation.ROOT / "items"
        item_filenames = (path for path in sorted(item_root.rglob("*.json")) if "unused" not in path.relative_to(item_root).parts)
        for item_filename in item_filenames:
            for item_key, item_data in validation._load(item_filename).items():
                with self.subTest(file=str(item_filename), item=item_key):
                    self.assertIn("dlc", item_data)
                    self.assertIn(
                        item_data["dlc"],
                        ["BASE_GAME", "GAME_OF_CRONE", "STRANGER_SINS", "BETTER_SAVE_SOUL"]
                    )
