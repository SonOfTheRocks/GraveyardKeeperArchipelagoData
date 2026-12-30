import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
import tempfile

from . import validation


def configured_exports(variable, required=()):
    value = os.environ.get(variable)
    if not value:
        raise unittest.SkipTest(f"Set {variable} to enable this native-export audit")
    root = Path(value)
    if not root.is_dir() or any(not (root / name).is_file() for name in required):
        raise AssertionError(f"{variable} must contain the requested exports: {root}, {required}")
    return root


class TestExportSelection(unittest.TestCase):
    def test_absent_optional_export_input_is_explicitly_skipped(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(unittest.SkipTest):
                configured_exports("GK_NATIVE_EXPORTS")

    def test_invalid_explicit_path_or_missing_required_file_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            for path in (Path(temporary), Path(temporary) / "missing"):
                with self.subTest(path=path), patch.dict(os.environ, {"GK_NATIVE_EXPORTS": str(path)}):
                    with self.assertRaises(AssertionError):
                        configured_exports("GK_NATIVE_EXPORTS", ["techs_data.json"])


class TestNativeExports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw_locations = validation._load(validation.ROOT / "locations.json")
        cls.raw_triggers = validation._load(validation.ROOT / "quest_reward_triggers.json")
        cls.raw_grants = validation._load(validation.ROOT / "item_grants.json")

    def test_technology_grant_ids_exist_in_raw_game_data_when_available(self):
        GAME_DATA_ROOT = configured_exports("GK_NATIVE_EXPORTS", ["techs_data.json"])
        techs_path = GAME_DATA_ROOT / "techs_data.json"
        if not techs_path.exists():
            self.skipTest("local raw technology dump is not available")
        technology_ids = {
            technology["id"]
            for technology in json.loads(techs_path.read_text(encoding="utf-8-sig"))
        }
        for item_key, grant in self.raw_grants.items():
            if grant["type"] != "technology_unlock":
                continue
            for technology_id in grant["technology_ids"]:
                with self.subTest(item=item_key, technology=technology_id):
                    self.assertIn(technology_id, technology_ids)

    def test_game_item_grant_ids_exist_in_raw_game_data_when_available(self):
        GAME_DATA_ROOT = configured_exports("GK_NATIVE_EXPORTS", ["items_data.json"])
        items_path = GAME_DATA_ROOT / "items_data.json"
        if not items_path.exists():
            self.skipTest("local raw item dump is not available")
        game_item_ids = {
            item["id"]
            for item in json.loads(items_path.read_text(encoding="utf-8-sig"))
        }
        for item_key, grant in self.raw_grants.items():
            if grant["type"] != "game_item":
                continue
            with self.subTest(item=item_key, game_item=grant["item_id"]):
                self.assertIn(grant["item_id"], game_item_ids)

    def test_real_flow_trigger_nodes_and_answer_indexes_exist_when_dumps_are_available(self):
        FLOW_DUMP_ROOT = configured_exports("GK_FLOWGRAPH_DUMP_DIR")
        if not FLOW_DUMP_ROOT.exists():
            self.skipTest("local companion FlowGraph exports are not available")
        graphs = {}
        for location_key, triggers in self.raw_triggers.items():
            for trigger in triggers:
                if not trigger["type"].startswith("flow_"):
                    continue
                graph_name = trigger["graph"]
                graph_data = graphs.get(graph_name)
                if graph_data is None:
                    graph_path = FLOW_DUMP_ROOT / f"{graph_name}.json"
                    self.assertTrue(graph_path.exists(), f"Missing graph for {location_key}: {graph_path}")
                    graph = json.loads(graph_path.read_text(encoding="utf-8-sig"))
                    graph_nodes = {
                        node.get("$id"): node for node in graph["nodes"] if node.get("$id") is not None
                    }
                    runtime_ids = {
                        node.get("$id"): index
                        for index, node in enumerate(graph["nodes"], start=1)
                        if node.get("$id") is not None
                    }
                    graph_data = graph_nodes, runtime_ids
                    graphs[graph_name] = graph_data
                graph_nodes, runtime_ids = graph_data
                node_id = trigger["node_id"]
                with self.subTest(location=location_key, graph=graph_name, node=node_id):
                    self.assertIn(node_id, graph_nodes)
                    self.assertEqual(runtime_ids[node_id], trigger["runtime_node_id"])
                    node = graph_nodes[node_id]
                    answer_index = trigger.get("answer_index")
                    if "MultiAnswer" in node["$type"]:
                        self.assertIsNotNone(
                            answer_index,
                            f"MultiAnswer trigger must identify the selected answer: {location_key}",
                        )
                    if answer_index is not None:
                        self.assertIn("MultiAnswer", node["$type"])
                        self.assertLess(answer_index, len(node.get("answers", [])))

    def test_non_flow_trigger_ids_exist_in_game_data_when_dumps_are_available(self):
        GAME_DATA_ROOT = configured_exports("GK_NATIVE_EXPORTS", ["craft_data.json", "items_data.json", "techs_data.json"])
        dump_files = {
            "craft_completion_reward": ("craft_data.json", "craft_id"),
            "craft_unlock_reward": ("craft_data.json", "craft_id"),
            "world_item_reward": ("items_data.json", "item_id"),
            "technology_reward": ("techs_data.json", "technology_id"),
        }
        if not all((GAME_DATA_ROOT / file_name).exists() for file_name, _ in dump_files.values()):
            self.skipTest("local raw GameData dumps are not available")
        ids = {
            trigger_type: {
                row["id"] for row in json.loads((GAME_DATA_ROOT / file_name).read_text(encoding="utf-8-sig"))
            }
            for trigger_type, (file_name, _) in dump_files.items()
        }
        craft_objects_path = GAME_DATA_ROOT / "craft_obj_data.json"
        if craft_objects_path.exists():
            craft_ids = {
                row["id"]
                for row in json.loads(craft_objects_path.read_text(encoding="utf-8-sig"))
            }
            ids["craft_completion_reward"].update(craft_ids)
            ids["craft_unlock_reward"].update(craft_ids)
        for location_key, triggers in self.raw_triggers.items():
            for trigger in triggers:
                trigger_type = trigger["type"]
                if trigger_type not in dump_files:
                    continue
                field_name = dump_files[trigger_type][1]
                trigger_id = trigger[field_name]
                with self.subTest(location=location_key, trigger_type=trigger_type, trigger_id=trigger_id):
                    self.assertIn(trigger_id, ids[trigger_type])

    def test_native_urn_inputs_outputs_and_technology_rewards(self):
        root = configured_exports("GK_NATIVE_EXPORTS", ["techs_data.json", "craft_data.json"])
        technologies = {row["id"]: row for row in validation._load(root / "techs_data.json")}
        self.assertIn("funeral_urn_1", technologies["Corpses burning"]["crafts"])
        self.assertIn("funeral_urn_2", technologies["Corpses burning 2"]["crafts"])
        crafts = {row["id"]: row for row in validation._load(root / "craft_data.json")}
        for recipe, material in (("funeral_urn_1", "ceramic_2"), ("funeral_urn_2", "ceramic_3")):
            with self.subTest(recipe=recipe):
                self.assertEqual({material, "ash"}, {need["id"] for need in crafts[recipe]["needs"]})
                self.assertIn(recipe, {item["id"] for item in crafts[recipe]["output"]})
