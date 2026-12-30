"""Regressions against independently checked native targets, not the grant table itself."""
import json
import unittest
from unittest.mock import patch

from . import validation


class TestNativeGrants(unittest.TestCase):
    def test_saw_grants_sawhorse_then_circular_saw_without_granting_stockpile(self):
        # Native construction recipes: mf_beam_gantry_1_place costs 10 sticks;
        # mf_timber_1_place is the separate timber stockpile.
        grants = validation.load_and_validate()["grants"]
        self.assertEqual([["mf_wood_builddesk:p:mf_beam_gantry_1_place"],
                          ["mf_wood_builddesk:p:mf_saw_1_place"]],
                         grants["ITEM_BP_PROGRESSIVE_SAW"]["stages"])
        self.assertEqual(["mf_wood_builddesk:p:mf_timber_1_place"],
                         grants["ITEM_BP_TIMBER_STOCKPILE"]["craft_ids"])

    def test_urns_grant_their_distinct_native_recipes(self):
        # Native Corpses burning / Corpses burning 2 grant funeral_urn_1 / _2.
        grants = validation.load_and_validate()["grants"]
        self.assertEqual(["funeral_urn_1"], grants["ITEM_LEARN_CREATE_CERAMIC_FUNERAL_URN"]["craft_ids"])
        self.assertEqual(["funeral_urn_2"], grants["ITEM_LEARN_CREATE_PORCELAIN_FUNERAL_URN"]["craft_ids"])

    def test_axeman_grants_only_the_perk_and_tree_felling_controls_large_trees(self):
        # AP deliberately separates the two rewards of vanilla Woodcutter.
        grants = validation.load_and_validate()["grants"]
        self.assertEqual({"type": "perk_unlock", "perk_id": "p_axeman", "craft_ids": [], "work_ids": []},
                         grants["ITEM_PERK_AXEMAN"])
        self.assertEqual([["t_wood_small"], ["t_wood_big"]],
                         grants["ITEM_LEARN_GATHERING_PROGRESSIVE_TREE_FELLING"]["stages"])

    def test_material_recovery_uses_the_recipes_for_the_actual_grave_items(self):
        # Native craft_data.needs: grave_bot_wd_1, grave_top_sculpt_stn_1/_2.
        grants = validation.load_and_validate()["grants"]
        self.assertEqual(["grave_bot_wd_1", "@destroy_wd_fence"],
                         grants["ITEM_LEARN_CREATE_WOODEN_GRAVE_FENCE"]["craft_ids"])
        stages = grants["ITEM_LEARN_CREATE_PROGRESSIVE_STONE_GRAVE_MARKER"]["stages"]
        self.assertEqual(12, len(stages))
        for index, suffix in ((6, "1"), (7, "2")):
            self.assertEqual([f"grave_top_sculpt_stn_{suffix}", f"@destroy_grave_top_sculpt_stn_{suffix}"], stages[index])
        for index, suffix in ((10, "4"), (11, "5")):
            self.assertEqual([f"grave_top_sculpt_stn_{suffix}"], stages[index])

    def test_soul_prayers_do_not_add_nonexistent_secondary_recipes(self):
        grants = validation.load_and_validate()["grants"]
        for suffix, native_id in (("REPOSE", "b_grat_points_incr"), ("CONTENTMENT", "b_souls"),
                                  ("THOROUGH_CLEANSING", "b_sin_shard")):
            with self.subTest(prayer=suffix):
                self.assertEqual([native_id], grants[f"ITEM_LEARN_CREATE_PRAY_FOR_SOULS_{suffix}"]["craft_ids"])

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

    def test_raw_game_corrections_are_not_regressed_to_old_factory_values(self):
        self.raw_grants = validation.load_and_validate()["grants"]
        self.assertEqual("p_big_guy", self.raw_grants["ITEM_PERK_BIG_GUY"]["perk_id"])
        self.assertEqual(
            ["souls_builddesk::soul_healing_for_human"],
            self.raw_grants["ITEM_BP_HUMAN_SOUL_HEALING"]["craft_ids"],
        )
        # preach_1 is marked not_used; the Bishop's usable sermon book is b_empty.
        self.assertEqual("b_empty", self.raw_grants["ITEM_CASUAL_PRAYER"]["item_id"])
        self.assertEqual("global_control", self.raw_grants["ITEM_REMOTE_CRAFTING"]["item_id"])
        self.assertEqual(
            {
                "type": "flow_script",
                "script_id": "elevator_and_supplies_place",
            },
            self.raw_grants["ITEM_BP_CRATE_FACTORY"],
        )


if __name__ == "__main__":
    unittest.main()
