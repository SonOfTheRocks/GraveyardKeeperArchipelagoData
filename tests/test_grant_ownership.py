import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from . import _import_tool, validation

ownership = _import_tool("grant_ownership")


def example_overlap():
    grants = {
        "ITEM_A": {"type": "progressive_work_unlock", "stages": [["small"], ["large"]]},
        "ITEM_B": {"type": "perk_unlock", "perk_id": "perk", "craft_ids": [], "work_ids": ["large"]},
    }
    exceptions = [{
        "type": "work", "id": "large",
        "sources": ["ITEM_A.stages[1][0]", "ITEM_B.work_ids[0]"],
        "reason": "Synthetic overlap for exception-validation tests only.",
        "evidence": ["Both targets are authored in this test fixture."],
    }]
    return grants, exceptions


class TestGrantOwnership(unittest.TestCase):
    def test_every_schema_grant_type_has_an_ownership_policy(self):
        self.assertEqual(set(validation.GRANT_FIELDS), set(ownership.TARGET_FIELDS) | set(ownership.PROGRESSIVE_TYPES))

    def test_all_direct_target_fields_detect_duplicates(self):
        for grant_type, fields in ownership.TARGET_FIELDS.items():
            for field, kind in fields.items():
                with self.subTest(grant_type=grant_type, field=field):
                    grant = {"type": grant_type, **{name: [] for name in fields}}
                    grant[field] = ["native"] if field.endswith("_ids") else "native"
                    grants = {"ITEM_A": grant, "ITEM_B": deepcopy(grant)}
                    self.assertEqual(2, len(ownership.unlock_owners(grants)[kind, "native"]))
                    with self.assertRaisesRegex(ownership.GrantOwnershipError, "Unexpected overlaps"):
                        ownership.validate_unlock_ownership(grants, [])

    def test_all_progressive_stages_collide_with_direct_and_other_stage_grants(self):
        for grant_type, kind in ownership.PROGRESSIVE_TYPES.items():
            with self.subTest(grant_type=grant_type):
                direct = {"type": f"{kind}_unlock", f"{kind}_ids": ["native"]}
                if kind == "work":
                    direct["perk_ids"] = []
                grants = {"ITEM_A": {"type": grant_type, "stages": [["other"], ["@native"], ["native"]]},
                          "ITEM_B": direct}
                self.assertEqual(["ITEM_A.stages[1][0]", "ITEM_A.stages[2][0]", f"ITEM_B.{kind}_ids[0]"],
                                 ownership.unlock_owners(grants)[kind, "native"])
                with self.assertRaises(ownership.GrantOwnershipError):
                    ownership.validate_unlock_ownership(grants, [])

    def test_namespaces_are_distinct_but_invisible_tokens_alias_the_same_unlock(self):
        grants = {
            "ITEM_C": {"type": "craft_unlock", "craft_ids": ["native"]},
            "ITEM_W": {"type": "work_unlock", "work_ids": ["native"], "perk_ids": []},
            "ITEM_P": {"type": "perk_unlock", "perk_id": "native", "craft_ids": [], "work_ids": []},
        }
        ownership.validate_unlock_ownership(grants, [])
        for kind, key in (("craft", "ITEM_C"), ("work", "ITEM_W"), ("perk", "ITEM_P")):
            with self.subTest(kind=kind):
                changed = deepcopy(grants)
                alias = deepcopy(changed[key])
                alias["perk_id" if kind == "perk" else f"{kind}_ids"] = "@native" if kind == "perk" else ["@native"]
                changed["ITEM_ALIAS"] = alias
                with self.assertRaisesRegex(ownership.GrantOwnershipError, f"'{kind}', 'native'"):
                    ownership.validate_unlock_ownership(changed, [])

    def test_secondary_unlocks_collide_across_different_wrapper_types(self):
        grants = {
            "ITEM_C": {"type": "craft_unlock", "craft_ids": ["craft"]},
            "ITEM_W": {"type": "work_unlock", "work_ids": ["work"], "perk_ids": ["perk"]},
            "ITEM_P": {"type": "perk_unlock", "perk_id": "perk", "craft_ids": ["@craft"], "work_ids": ["@work"]},
        }
        self.assertEqual({("craft", "craft"), ("work", "work"), ("perk", "perk")},
                         {target for target, sources in ownership.unlock_owners(grants).items() if len(sources) > 1})

    def test_exception_allows_only_its_exact_sources_and_must_not_go_stale(self):
        grants, exceptions = example_overlap()
        ownership.validate_unlock_ownership(grants, exceptions)
        for mutation in ("owner", "stage", "removed"):
            with self.subTest(mutation=mutation):
                changed = deepcopy(grants)
                if mutation == "owner":
                    changed["ITEM_EXTRA"] = {"type": "work_unlock", "work_ids": ["large"], "perk_ids": []}
                elif mutation == "stage":
                    changed["ITEM_A"]["stages"].append(["large"])
                else:
                    changed["ITEM_B"]["work_ids"] = []
                with self.assertRaisesRegex(ownership.GrantOwnershipError, "stale exceptions"):
                    ownership.validate_unlock_ownership(changed, exceptions)

    def test_malformed_undocumented_and_repeated_exceptions_are_rejected(self):
        for mutation in ("reason", "evidence", "duplicate", "owners", "type", "shape", "id"):
            with self.subTest(mutation=mutation):
                grants, exceptions = example_overlap()
                if mutation == "duplicate":
                    exceptions.append(deepcopy(exceptions[0]))
                elif mutation == "owners":
                    exceptions[0]["sources"] *= 2
                elif mutation == "type":
                    exceptions[0]["type"] = "unknown"
                elif mutation == "shape":
                    del exceptions[0]["reason"]
                else:
                    exceptions[0][mutation] = [] if mutation == "evidence" else " "
                with self.assertRaises(ownership.GrantOwnershipError):
                    ownership.validate_unlock_ownership(grants, exceptions)
        with self.assertRaises(ownership.GrantOwnershipError):
            ownership.validate_unlock_ownership({}, {})

    def test_unknown_types_and_empty_canonical_ids_are_rejected(self):
        for grant in ({"type": "new_unlock", "ids": ["native"]},
                      {"type": "craft_unlock", "craft_ids": ["@"]}):
            with self.subTest(grant=grant), self.assertRaises(ownership.GrantOwnershipError):
                ownership.unlock_owners({"ITEM_NEW": grant})

    def test_default_validator_rejects_the_original_saw_stockpile_collision(self):
        original_load = validation._load

        def incorrect_saw(path):
            result = original_load(path)
            if path.name == "item_grants.json":
                result["ITEM_BP_PROGRESSIVE_SAW"]["stages"][0] = ["mf_wood_builddesk:p:mf_timber_1_place"]
            return result

        with patch.object(validation, "_load", side_effect=incorrect_saw):
            with self.assertRaisesRegex(validation.DataValidationError, "mf_timber_1_place"):
                validation.load_and_validate()

    def test_validator_cli_rejects_overlap_even_with_python_optimization(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "data"
            shutil.copytree(validation.ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            path = root / "item_grants.json"
            grants = validation._load(path)
            grants["ITEM_PERK_AXEMAN"]["work_ids"] = ["t_wood_big"]
            path.write_text(json.dumps(grants), encoding="utf-8")
            result = subprocess.run([sys.executable, "-O", str(validation.ROOT / "validate_data.py"), str(root)],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(1, result.returncode)
            self.assertIn("Unexpected overlaps", result.stderr)
            self.assertIn("t_wood_big", result.stderr)

            # Exceptions must be read from the selected root, not the tool's root.
            sources = ownership.unlock_owners(grants)["work", "t_wood_big"]
            exceptions = [{"type": "work", "id": "t_wood_big", "sources": sources,
                           "reason": "Temporary fixture only.", "evidence": ["Authored in this test."]}]
            (root / "unlock_overlap_exceptions.json").write_text(json.dumps(exceptions), encoding="utf-8")
            self.assertEqual(grants, validation.load_and_validate(root)["grants"])

    def test_all_production_grants_have_reviewed_ownership(self):
        data = validation.load_and_validate()
        ownership.validate_unlock_ownership(data["grants"], validation._load(validation.ROOT / "unlock_overlap_exceptions.json"))
        self.assertEqual(["ITEM_LEARN_GATHERING_PROGRESSIVE_TREE_FELLING.stages[1][0]"],
                         ownership.unlock_owners(data["grants"])["work", "t_wood_big"])
