# Graveyard Keeper Archipelago Data

This repository owns the shared source data consumed directly by both the
Graveyard Keeper APWorld and the GraveyardKeepelago client.

- `items/**/*.json`: stable AP item definitions;
- `item_grants.json`: the in-game effect for every received item;
- `locations.json`: explicitly authored AP reward locations;
- `quest_reward_triggers.json`: client-side checks for quest rewards;
- `technologies.json`: native technology IDs, native parents, actual research checks and reward sources;
- `manifest.json`: the explicit compatibility `data_version`.

Data version 27 corrects Casual prayer to the native sermon book `b_empty`.
The legacy `preach_1` item is unused and cannot produce the expected Faith.
AP item names and numeric IDs are unchanged. Rebuild both consumers with this
revision; already-delivered legacy items are not replaced automatically.

Data version 28 corrects three native grant targets: Progressive Saw first
unlocks the sawhorse (`mf_beam_gantry_1_place`), the porcelain funeral urn uses
`funeral_urn_2`, and Axeman grants only `p_axeman`. Large trees (`t_wood_big`)
are exclusively unlocked by Progressive Tree Felling stage 2. Existing saves
that already received the old work are not revoked by this data change.
Names, network IDs and progressive stage counts are unchanged. Both consumers
must use the same version-28 revision.

Data version 26 reduces each red, green and blue research-point AP reward
to 25 points. Use matching consumers for the shared grant contract.

Data version 25 reports the Bishop tool-access check when the current
introduction enables the graveyard tool chest. The donation-box fallback
reports the same location.

Data version 24 removes eight standalone checks that duplicated direct
research. Each research node awards its existing three checks. Consumers
compact the remaining location addresses and require a new development seed.

Data version 23 marks 20 Game of Crone technologies for campfire research
after any ending. The two Universal Bag books keep their mandatory sources.
The campfire reports the existing three checks for each technology.

Data version 13 corrects material-recovery recipes for the wooden grave fence
and two stone sculptures, and removes five nonexistent secondary recipe tokens.
Names, IDs, classifications, pool counts and progressive stage counts are unchanged.
Use matching version-13 consumers and regenerate development seeds.

Data version 12 corrects the native Cheese Patty craft ID to `сheese_patty`.
AP network names use Latin letters (accents are allowed); native IDs retain
their exact game spelling, including Cyrillic letters. Names, IDs and pool
counts are unchanged. Use matching version-12 consumers and regenerate seeds.

Data version 11 removes the standalone Berserk (Poison) AP item: the native
Berserk potion has separate damage and poison effects, and only the positive
damage buff is an AP reward. There are now 487 definitions. This is a pre-release
cleanup; regenerate development seeds and use matching version-11 consumers.
The client retains native periodic effects, including Restoring's healing.

Data version 10 corrects six native grant targets: separate clean-paper recipes,
the beehive, lantern network and water-pump blueprints, the organ-workbench book,
and Miss Chain's relation ID. Names, classifications, pool counts and network IDs
are unchanged. Both consumers must pin the same version-10 revision; regenerate
development seeds from earlier data versions. The client's gameplay gate is a
separate decision and is not enabled by this data update.

Data version 9 introduced only the specific `Bats Trap` (grant `trap_id: bats`) and
`Green Slime Trap` (grant `trap_id: green_slimes`), both classified
`TRAP`. The optional `trap_percentage` replaces filler; relative weights
in the APWorld's `trap_weights` mapping choose the item during generation.
The client queues that exact type and spawns four of its monsters during normal
gameplay. Main icons show the monster; the quality corner shows a skull. Foreign
game previews retain the AP main icon. There is no general random monster trap
or compatibility handler for it. This is an unreleased development project;
The APWorld owns the network item IDs. Both consumers use the data version in
`manifest.json`.

Data version 21 records the audited direct quest and alternate research sources.
Manual research, a book, and a direct quest unlock can award the same three
checks when the native node has more than one obtainable source. Refugee reward
triggers retain relation gains that qualify the player for Teodoro's books.

Data version 22 maps Gerry's two village-return checks to the native
Gathering and Bread unlocks.
There are 487 item definitions; local seeds from earlier data versions must be regenerated.

Data version 20 renames the Merchant loan acceptance check to
`Merchant Reward - Accept Loan` and marks Garden Beds as directly researched
by Horadric's garden dialogue. The loan check keeps the same in-game trigger.

Data version 19 defines three research checks for each of the 184 technology
nodes and retires the five standalone scroll-use checks. Manual research, recipe
books and direct quest research each award the checks for their node.
First Slice, Grave Plate and Iron also award their existing quest reward.
`parents` contains the exact native IDs.

The 25 legacy technology-group items remain defined, but are excluded from new
APWorld pools. Native technology progress/world effects remain separate from
received recipe/work/perk ownership. Book previews and reload recovery use the same
active location subset. Quest-root previews show the three research checks and the extra quest reward. Previews do not publish hints.

There is no generated aggregate file and no content hash. Git pins the exact
data revision used for a build. Because APWorld and client compare
`data_version` exactly, every change to the runtime data files must bump it.
Changes limited to documentation, schemas, validators, or tests do not.

Flow triggers retain the JSON export reference as `node_id` for analysis and
graph-tool traceability. `runtime_node_id` is the corresponding one-based
FlowCanvas node index used by the game client; the two identifiers are not
interchangeable.

Craft triggers distinguish completing a recipe (`craft_completion_reward`)
from receiving a recipe or blueprint (`craft_unlock_reward`). The distinction
prevents recipe access from completing a location that requires actually
crafting its output.

Validate changes with:

```powershell
python validate_data.py
python -m unittest discover -s tests -t .
```

Pure data tests and native grant ownership validation live in this repository.
They use only the Python standard library and need neither Archipelago nor a
client checkout. CI also runs them with `python -I` to exclude consumer import
paths. `validate_data.py` checks duplicate native grant targets across all grant
types, secondary fields and progressive stages. The exact-owner exception list
in `unlock_overlap_exceptions.json` is empty; future entries require a reason and
evidence, and stale exceptions fail validation. See [the ownership and migration
notes](docs/grant_ownership.md) for scope and coverage.

Optional export audits use explicit inputs, with no machine-specific default
paths: set `GK_NATIVE_EXPORTS` to the raw GameData JSON directory,
`GK_FLOWGRAPH_DUMP_DIR` to the FlowGraph exports, and/or
`GK_TECHNOLOGY_ACTIONS_REPORT` to the technology-action report. A supplied invalid
path fails instead of silently skipping the audit.

To compare two consumer checkouts explicitly, run:

```powershell
python audit_checkouts.py --left <apworld>/worlds/graveyard_keeper/data/shared --right <client>/External/GraveyardKeeperData
```

Both selected roots are validated and their runtime data is compared. Normal
data tests never look for a sibling client checkout. APWorld model, rule,
reachability and slot-data tests remain in the APWorld; actual delivery and
receipt-state tests remain in the client. This validation/test migration changes
no runtime data and keeps data version 28.

Pull requests compare against their base branch and reject runtime data changes
that do not increase `data_version`.

Audit exact native targets against local game exports (read-only):

```powershell
python audit_native_targets.py --game-balance <GameBalance.json> --flow-graphs <FlowGraphExports>
```

This checks typed grant references, technology/book IDs, trigger targets and
one-based runtime node IDs against export IDs and answer indices. It accepts
native object-craft IDs and native technology work tokens. It does not prove
Unity execution, native side effects or reachability; run both consumer suites
and the documented in-game checks separately. Native exports are not bundled here.
