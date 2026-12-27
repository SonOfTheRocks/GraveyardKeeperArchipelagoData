"""Validate exact native grant ownership without importing either consumer."""
from collections import defaultdict


TARGET_FIELDS = {
    "craft_unlock": {"craft_ids": "craft"},
    "work_unlock": {"work_ids": "work", "perk_ids": "perk"},
    "perk_unlock": {"perk_id": "perk", "craft_ids": "craft", "work_ids": "work"},
    "technology_unlock": {"technology_ids": "technology"},
    "game_item": {"item_id": "item"},
    "permanent_buff": {"buff_id": "buff"},
    "relation": {"npc_id": "relation"},
    "research_points": {"color": "research_points"},
    "flow_script": {"script_id": "flow_script"},
    "trap": {"trap_id": "trap"},
}
PROGRESSIVE_TYPES = {"progressive_craft_unlock": "craft", "progressive_work_unlock": "work"}
TARGET_TYPES = {kind for fields in TARGET_FIELDS.values() for kind in fields.values()}


class GrantOwnershipError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise GrantOwnershipError(message)


def unlock_owners(grants):
    """Collect every source, including secondary fields and all stage entries."""
    owners = defaultdict(list)

    def add(kind, native_id, source):
        # Native invisible markers alias the same saved craft/work/perk unlock.
        canonical = native_id.lstrip("@") if kind in {"craft", "work", "perk"} else native_id
        _require(bool(canonical), f"{source}: empty native unlock ID")
        owners[kind, canonical].append(source)

    for key, grant in grants.items():
        kind = grant["type"]
        if kind in PROGRESSIVE_TYPES:
            for stage, ids in enumerate(grant["stages"]):
                for index, native_id in enumerate(ids):
                    add(PROGRESSIVE_TYPES[kind], native_id, f"{key}.stages[{stage}][{index}]")
        else:
            _require(kind in TARGET_FIELDS, f"Unreviewed grant type: {kind} ({key})")
            for field, target_type in TARGET_FIELDS[kind].items():
                values = grant[field]
                if isinstance(values, list):
                    for index, native_id in enumerate(values):
                        add(target_type, native_id, f"{key}.{field}[{index}]")
                else:
                    add(target_type, values, f"{key}.{field}")
    return {target: sorted(sources) for target, sources in sorted(owners.items())}


def validate_unlock_ownership(grants, exceptions):
    """Require exact, documented exceptions; reject stale or broader exemptions.

    Grant shapes must first pass validate_data's type-specific schema checks.
    Ownership errors remain active with python -O; this is a validator, not a
    collection of assertions only exercised by the test runner.
    """
    _require(isinstance(exceptions, list), "unlock_overlap_exceptions: expected a list")
    allowed = {}
    for entry in exceptions:
        _require(isinstance(entry, dict) and set(entry) == {"type", "id", "sources", "reason", "evidence"},
                 "Overlap exception must contain type, id, sources, reason and evidence")
        _require(isinstance(entry["type"], str) and entry["type"] in TARGET_TYPES,
                 "Overlap exception has an unknown target type")
        _require(isinstance(entry["id"], str) and bool(entry["id"].strip()), "Overlap exception needs a native ID")
        _require(isinstance(entry["reason"], str) and bool(entry["reason"].strip()), "Overlap exception needs a reason")
        for field in ("sources", "evidence"):
            values = entry[field]
            _require(isinstance(values, list) and bool(values)
                     and all(isinstance(value, str) and bool(value.strip()) for value in values),
                     f"Overlap exception needs nonempty {field}")
        _require(len(entry["sources"]) >= 2 and len(set(entry["sources"])) == len(entry["sources"]),
                 "Overlap exception needs at least two unique sources")
        target = entry["type"], entry["id"]
        _require(target not in allowed, f"Repeated overlap exception: {target}")
        allowed[target] = sorted(entry["sources"])

    actual = {target: sources for target, sources in unlock_owners(grants).items() if len(sources) > 1}
    unexpected = {target: sources for target, sources in actual.items() if allowed.get(target) != sources}
    stale = {target: sources for target, sources in allowed.items() if actual.get(target) != sources}
    _require(not unexpected and not stale, f"Unexpected overlaps: {unexpected}; stale exceptions: {stale}")
