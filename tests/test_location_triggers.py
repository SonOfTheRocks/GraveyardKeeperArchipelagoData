import json
import unittest

from . import validation


class TestLocationTriggerData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw_locations = validation._load(validation.ROOT / "locations.json")
        cls.raw_triggers = validation._load(validation.ROOT / "quest_reward_triggers.json")

    def test_no_quest_location_trigger_todos_remain(self):
        todos = {
            location_key: triggers
            for location_key, triggers in self.raw_triggers.items()
            if not triggers
        }
        self.assertFalse(todos, f"Resolve empty trigger mappings before adding new ones: {todos}")

    def test_location_triggers_are_unique_and_contain_no_null_fields(self):
        for location_key, triggers in self.raw_triggers.items():
            with self.subTest(location=location_key):
                self.assertEqual(
                    len(triggers),
                    len({json.dumps(trigger, sort_keys=True) for trigger in triggers}),
                )
                self.assertTrue(all(value is not None for trigger in triggers for value in trigger.values()))

    def test_raw_location_trigger_schema_uses_only_supported_type_specific_fields(self):
        required_fields = {
            "flow_quest_reward": {"graph", "node_id", "runtime_node_id"},
            "flow_relation_reward": {"graph", "node_id", "runtime_node_id"},
            "craft_completion_reward": {"craft_id"},
            "craft_unlock_reward": {"craft_id"},
            "world_item_reward": {"item_id"},
            "technology_reward": {"technology_id"},
        }
        for location_key, triggers in self.raw_triggers.items():
            self.assertIsInstance(triggers, list, location_key)
            for index, trigger in enumerate(triggers):
                with self.subTest(location=location_key, trigger=index):
                    self.assertIsInstance(trigger, dict)
                    self.assertIn(trigger.get("type"), required_fields)
                    allowed = required_fields[trigger["type"]] | {"type"}
                    if trigger["type"].startswith("flow_"):
                        allowed.add("answer_index")
                    if trigger["type"] == "flow_relation_reward":
                        allowed.add("preserve_vanilla")
                    self.assertFalse(required_fields[trigger["type"]] - trigger.keys())
                    self.assertFalse(trigger.keys() - allowed)
                    string_fields = required_fields[trigger["type"]] - {"runtime_node_id"}
                    for field_name in string_fields:
                        self.assertIsInstance(trigger[field_name], str)
                        self.assertTrue(trigger[field_name].strip())
                    if "runtime_node_id" in trigger:
                        self.assertIs(type(trigger["runtime_node_id"]), int)
                        self.assertGreater(trigger["runtime_node_id"], 0)
                    if "answer_index" in trigger:
                        self.assertIs(type(trigger["answer_index"]), int)
                        self.assertGreaterEqual(trigger["answer_index"], 0)
                    if "preserve_vanilla" in trigger:
                        self.assertIs(trigger["preserve_vanilla"], True)

    def test_relation_and_non_relation_flow_rewards_remain_distinguishable(self):
        trigger_types = {
            trigger["type"]
            for triggers in self.raw_triggers.values()
            for trigger in triggers
        }
        self.assertIn("flow_relation_reward", trigger_types)
        self.assertIn("flow_quest_reward", trigger_types)

    def test_equivalent_vanilla_routes_are_all_valid_location_triggers(self):
        expected_alternatives = {
            "LOCATION_INQUISITOR_REWARD_BURN_THE_WITCH_FIREWOOD": {3, 5},
            "LOCATION_INQUISITOR_REWARD_BURN_THE_WITCH_FLYERS": {4, 6},
            "LOCATION_INQUISITOR_REWARD_GET_GRAVEYARD_EXPANSION_PERMISSION": {1, 2},
            "LOCATION_FARMER_REWARD_RECOVER_BELLAS_RING": {0, 7},
        }
        for location_key, answer_indexes in expected_alternatives.items():
            with self.subTest(location=location_key):
                self.assertEqual(
                    answer_indexes,
                    {
                        trigger["answer_index"]
                        for trigger in self.raw_triggers[location_key]
                    },
                )

        farmer_triggers = self.raw_triggers["LOCATION_FARMER_REWARD_REACT_TO_SONS_SECRET_DRINKING"]
        self.assertIn(
            {
                "type": "flow_relation_reward",
                "graph": "farmer_comes_to_pl_house",
                "node_id": "21",
                "runtime_node_id": 10,
            },
            farmer_triggers,
        )
        self.assertIn(
            {
                "type": "flow_relation_reward",
                "graph": "npc_farmer",
                "node_id": "15",
                "runtime_node_id": 6,
                "answer_index": 3,
            },
            farmer_triggers,
        )

    def test_clotho_health_potion_route_checks_the_three_equivalent_relation_rewards(self):
        clotho_locations = (
            "LOCATION_CLOTHO_REWARD_GIVE_CAULDRON",
            "LOCATION_CLOTHO_REWARD_GIVE_HEALTH_POWDER",
            "LOCATION_CLOTHO_REWARD_GIVE_BEE",
        )
        for location_key in clotho_locations:
            with self.subTest(location=location_key):
                triggers = self.raw_triggers[location_key]
                self.assertTrue(all(trigger["type"] == "flow_relation_reward" for trigger in triggers))
                self.assertIn(1, {trigger["answer_index"] for trigger in triggers})
