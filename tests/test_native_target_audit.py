import unittest

from . import _import_tool

audit_targets = _import_tool("audit_native_targets").audit_targets


class TestNativeTargetAudit(unittest.TestCase):
    def data(self):
        return {"grants": {}, "technologies": {}, "triggers": {}}

    def test_exact_unicode_object_crafts_and_native_work_tokens_are_accepted(self):
        data = self.data()
        data["grants"] = {
            "recipe": {"type": "craft_unlock", "craft_ids": ["\u0441heese_patty", "desk:p:object"]},
            "work": {"type": "progressive_work_unlock", "stages": [["@t_work"]]},
        }
        balance = {"craft_data": [{"id": "\u0441heese_patty"}],
                   "craft_obj_data": [{"id": "desk:p:object"}],
                   "techs_data": [{"id": "Tech", "works": ["t_work"]}]}
        self.assertEqual([], audit_targets(data, balance, {})["missing"])
        data["grants"]["recipe"]["craft_ids"][0] = "cheese_patty"
        self.assertEqual("cheese_patty", audit_targets(data, balance, {})["missing"][0]["id"])

    def test_unknown_targets_in_scalar_list_and_progressive_payloads_are_reported(self):
        data = self.data()
        data["grants"] = {"item": {"type": "game_item", "item_id": "missing_item"},
                          "recipe": {"type": "craft_unlock", "craft_ids": ["missing_craft"]},
                          "progressive": {"type": "progressive_craft_unlock", "stages": [["missing_stage"]]}}
        self.assertEqual({"missing_item", "missing_craft", "missing_stage"},
                         {entry["id"] for entry in audit_targets(data, {}, {})["missing"]})

    def test_one_based_runtime_node_id_must_match_export_id_and_answer(self):
        data = self.data()
        trigger = {"graph": "graph", "node_id": "40", "runtime_node_id": 2, "answer_index": 0}
        data["triggers"] = {"location": [trigger]}
        graphs = {"graph": {"nodes": [{"$id": "20"}, {"$id": "40", "answers": ["answer"]}]}}
        self.assertEqual([], audit_targets(data, {}, graphs)["missing"])
        for field, value, kind in (("node_id", "41", "flow_node"), ("runtime_node_id", 1, "flow_node"),
                                   ("runtime_node_id", 99, "flow_node"), ("answer_index", 1, "flow_answer")):
            changed = trigger | {field: value}
            data["triggers"]["location"] = [changed]
            with self.subTest(field=field, value=value):
                self.assertEqual(kind, audit_targets(data, {}, graphs)["missing"][0]["kind"])
