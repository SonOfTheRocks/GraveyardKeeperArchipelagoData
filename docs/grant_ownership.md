# Native grant ownership and test ownership

`validate_data.py` owns raw shared-data validation. After validating grant
schemas, it calls `grant_ownership.validate_unlock_ownership` with the selected
root's `unlock_overlap_exceptions.json`. Ownership checks use explicit exceptions,
not Python assertions, so `python -O validate_data.py` retains them.

Targets are namespaced by native effect: craft, work, perk, technology, item,
buff, relation, research color, flow script and trap. Secondary unlock fields
and every progressive stage participate. Leading `@` markers alias the same
craft/work/perk unlock; case, Unicode and remaining punctuation are preserved.
Resource modifier names and icons are metadata, not independently granted
targets. New grant types require an explicit ownership policy.

The exception list is empty. Future exceptions must identify the exact target
and source paths, with a reason and evidence. Source paths use zero-based JSON
array indices. Added owners, additional stages, stale entries, duplicate entries
and missing evidence are rejected. Synthetic test fixtures exercise allowed and
rejected exceptions without exempting any production grants.

## Native regressions

- Progressive Saw grants the sawhorse `mf_wood_builddesk:p:mf_beam_gantry_1_place`
  before the circular saw `mf_wood_builddesk:p:mf_saw_1_place`. The native sawhorse
  recipe costs 10 sticks. `mf_wood_builddesk:p:mf_timber_1_place` is the separately
  controlled timber stockpile.
- Ceramic and porcelain urns grant `funeral_urn_1` and `funeral_urn_2`.
  Native `Corpses burning` / `Corpses burning 2` grant the distinct recipes, with
  `ceramic_2` / `ceramic_3` plus ash as material inputs.
- Axeman grants only `p_axeman`. AP deliberately separates the two rewards of
  vanilla `Woodcutter`: Progressive Tree Felling stage 1 grants `t_wood_small`,
  and stage 2 exclusively grants `t_wood_big`. Already received save unlocks
  are not revoked by data validation.

## Test migration

| Former APWorld checks | Shared Data coverage | APWorld coverage retained |
|---|---|---|
| `test_item_grants.py` | `tests/test_item_grants.py`, `tests/test_native_grants.py`, `tests/test_native_exports.py` | Loaded item/name mappings and slot data |
| `test_saw_blueprints.py` | Existing native-grant regressions from data PR #19 | Recipe/workstation requirements |
| `test_unlock_duplicates.py` and exceptions | `grant_ownership.py`, `tests/test_grant_ownership.py`, root exception list | One smoke test invoking the pinned standalone validator |
| Raw parts of `test_shared_data.py` | Existing manifest, coverage and Casual prayer tests; validator enforces a positive integer version | Generated IDs, network names and runtime serialization |
| Raw parts of `test_technology_mapping.py` | `tests/test_technology_metadata.py`; parent cycles also rejected by the validator | Research-region/Location models and AP unlock-source routes |
| Raw parts of `test_location_triggers.py` | `tests/test_location_triggers.py`, `tests/test_native_exports.py` | Quest reward coverage against AP events, runtime models and slot data |
| Raw classifications in `test_general_data_integrity.py` | `tests/test_item_grants.py` | AP-calculated progression, recipe and workstation references |
| Technology source evidence and raw-source assertions | `tests/test_technology_sources.py`, `tests/fixtures/technology_source_evidence.json` | Book/vendor/quest/reveal route integration using the shared fixture |
| Implicit sibling-checkout comparisons | `audit_checkouts.py` and its standalone CLI tests | Explicit opt-in `test/integration/test_shared_checkouts.py` with `GK_CLIENT_CHECKOUT` |

The church-blueprint and recipe-default tests now compare AP models against
their own pinned shared definitions on every run. Together with the explicit
checkout audit this preserves their former cross-consumer comparison, without
making normal APWorld tests depend on an external checkout.

The schema checks moved without weakening their assertions. The validator now
also rejects empty progressive stages and Boolean values where migrated tests
require actual integers. No runtime payload values, IDs or data version changed.

## Running the suites

From Shared Data:

```powershell
python validate_data.py
python -I -m unittest discover -s tests -t .
python -m unittest discover -s tests -t ..
```

The second discovery form covers package-relative imports in nested checkouts.
Optional native audits use `GK_NATIVE_EXPORTS`, `GK_FLOWGRAPH_DUMP_DIR` and
`GK_TECHNOLOGY_ACTIONS_REPORT`. Missing optional inputs are skipped; invalid
explicit inputs fail. Native exports remain external and read-only.

From the APWorld, after its normal environment setup:

```powershell
python ModuleUpdate.py
python -m pytest worlds/graveyard_keeper/test/data_integrity -q --tb=short
# Explicit integration audit only when requested:
$env:GK_CLIENT_CHECKOUT = '<client checkout root>'
python -m pytest worlds/graveyard_keeper/test/integration -q
```

The client continues to test embedded and legacy grant application, progressive
receipt state and slot-contract compatibility against its pinned shared revision.
