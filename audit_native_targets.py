"""Read-only exact-ID audit against local native exports, not a runtime normalizer."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

try:
    from .validate_data import ROOT, load_and_validate
except ImportError:
    from validate_data import ROOT, load_and_validate


def audit_targets(data: dict, balance: dict, graphs: dict) -> dict:
    def ids(table):
        return {row["id"] for row in balance.get(table, [])}

    def canonical(value):
        return value.lstrip("@")  # Native GameSave.CopyLists / TechDefinition.ApplyTech.

    def tech_tokens(field):
        return {canonical(value) for row in balance.get("techs_data", []) for value in row.get(field, [])}

    catalogs = {
        "craft": ids("craft_data") | ids("craft_obj_data") | tech_tokens("crafts"),
        "work": ids("works_data") | tech_tokens("works"),
        "perk": ids("perks_data") | tech_tokens("perks"),
        "item": ids("items_data"), "buff": ids("buffs_data"),
        "npc": ids("objs_data"), "technology": ids("techs_data"), "graph": set(graphs),
    }
    checked = Counter()
    missing = []

    def check(kind, value, source):
        checked[kind] += 1
        if canonical(value) not in catalogs[kind]:
            missing.append({"source": source, "kind": kind, "id": value})

    for key, grant in data["grants"].items():
        for field, kind in (("craft_ids", "craft"), ("work_ids", "work"), ("perk_ids", "perk"),
                            ("technology_ids", "technology")):
            for value in grant.get(field, []):
                check(kind, value, f"{key}.{field}")
        for field, kind in (("item_id", "item"), ("buff_id", "buff"), ("npc_id", "npc"),
                            ("perk_id", "perk"), ("script_id", "graph")):
            if field in grant:
                check(kind, grant[field], f"{key}.{field}")
        for index, stage in enumerate(grant.get("stages", [])):
            for value in stage:
                check("craft" if grant["type"] == "progressive_craft_unlock" else "work",
                      value, f"{key}.stages[{index}]")

    for key, technology in data["technologies"].items():
        check("technology", key, f"technologies.{key}")
        if "recipe_item" in technology:
            check("item", technology["recipe_item"], f"technologies.{key}.recipe_item")

    for key, entries in data["triggers"].items():
        for trigger in entries:
            for field, kind in (("craft_id", "craft"), ("item_id", "item"),
                                ("technology_id", "technology"), ("graph", "graph")):
                if field in trigger:
                    check(kind, trigger[field], f"triggers.{key}.{field}")
            if "graph" not in trigger or trigger["graph"] not in graphs:
                continue
            nodes = graphs[trigger["graph"]]["nodes"]
            index = trigger["runtime_node_id"] - 1
            node = nodes[index] if 0 <= index < len(nodes) else None
            checked["flow_node"] += 1
            if node is None or str(node.get("$id")) != trigger["node_id"]:
                missing.append({"source": key, "kind": "flow_node", "id": trigger})
            elif "answer_index" in trigger and not 0 <= trigger["answer_index"] < len(node.get("answers", [])):
                missing.append({"source": key, "kind": "flow_answer", "id": trigger})

    return {"checked": dict(checked), "missing": missing}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-balance", type=Path, required=True)
    parser.add_argument("--flow-graphs", type=Path, required=True)
    parser.add_argument("--shared", type=Path, default=ROOT)
    args = parser.parse_args()
    if not args.flow_graphs.is_dir():
        parser.error("--flow-graphs must point to the native JSON export directory")
    balance = json.loads(args.game_balance.read_text(encoding="utf-8-sig"))
    graphs = {path.stem: json.loads(path.read_text(encoding="utf-8-sig"))
              for path in args.flow_graphs.glob("*.json")}
    if not graphs:
        parser.error("--flow-graphs contains no JSON exports")
    result = audit_targets(load_and_validate(args.shared), balance, graphs)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return int(bool(result["missing"]))


if __name__ == "__main__":
    raise SystemExit(main())
