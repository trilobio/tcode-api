# Changelog

All notable changes to this project will be documented here.
Format: [Semantic Versioning](https://semver.org)

---

## [Unreleased]
### Added
- `tcode_api.rt_api`: message schemas for the real-time protocol (see
  `rt_protocol_design_sketch.md`): robot locks, cartesian jogging, subscribing to events,
  `EVT_FTS`, `EVT_JOINT_POSITIONS`, `EVT_TCODE_STARTED`, `EVT_TCODE_EXECUTED`, and
  `EVT_SERVER_ERROR`.
- `SILA_COMMAND`, `SILA_PROPERTY`, and `SILA_WAIT`: talk to SiLA 2 servers from a module's queue (see
  `sila_passthrough_design_sketch.md`).
- `VALIDATION_BARRIER`: schedule commands without validating them. They can't run until it's removed.
- `tcode_api.rt_api`: `*_SILA_*` messages, for getting data back from those commands.
- `tcode_api.rt_api`: requests to pause, unpause, and cancel TCode, and to reset the servicer between
  runs; and `EVT_RUN_STATE`, which also says why the fleet paused. The TCode queues themselves are mirrored by `sync-deque`.
- `tcode_api.rt_api.EVT_FAKE_TOOL_ERROR`, for testing logic that needs tool feedback we don't have
  hardware for yet.
- `tcode_api.rt_api.RT_PROTOCOL_VERSION`, which must match between client and servicer.

### Removed
- `TCodeServicerClient` no longer answers the servicer's `user_input_request` y/n prompts, and
  `run_script` no longer takes `enable_socketio_user_input`. Only `CALIBRATE_LABWARE_HOLDER` with
  a pipette used them, and it's gone.
- `CALIBRATE_LABWARE_HOLDER` with a pipette (manual teach calibration). It now needs a probe. The
  schema is unchanged; only its description is. `scripts/calibrate_deck_slot.py` only offers the
  probe.

---

## [1.57.0]
### Added
- `command_id`, `depends_on`, and `sync_group` are now part of a TCode command.
    - I decided to change `TCodeCommandV1`, rather than adding `TCodeCommandV2` and also
      version-bumping every TCode command. This is mostly to avoid a bunch of near-meaningless
      changes. Because of `extra="ignore"` and the default factories, old and new `TCodeCommandV1`'s
      are interoperable. The one pitfall is that if you run a new .tc file against an older
      `tcode-api` version, it'll silently drop `sync_group` and `depends_on`, but I think this is
      quite unlikely.

### Changed
- **Breaking:** `TCodeServicerClient.schedule_command` and `schedule_commands` don't take IDs, since
  they're on the commands.
- `TCodeServicerClient.run_script` optionally gives each command a new ID, and translates
  `depends_on` and `sync_group` to match, so you can run the same script twice.
- `TCodeServicerClient.schedule_commands` and `run_script(batch_process=True)` now just send
  commands, rather than `(id, command)` pairs.

### Deprecated
- `command_id`, `depends_on`, and `sync_group` on `ScheduleCommandRequest`. They're now optional, and
  if set, they override the ones on the command.

---

## [1.56.0]
### Removed
- `SEND_WEBHOOK.ignore_external_error` never did anything, so remove it. Bump `SEND_WEBHOOK` to v3.

---

## [1.55.0]
### Removed
- **Breaking:** `LocationRelativeToWorld`. A fleet's transform tree has a root per frame, so
  there's no world frame for it to be relative to. Use `LocationRelativeToRobot`. Migrating a
  script that has one raises `DeprecatedSchemaError`.

### Changed
- `scripts/teach_point.py` moves to its taught points with `LocationRelativeToRobot`, which is the
  frame teach mode reports them in.

---

## [1.54.1]
### Changed
- Updated `MOVE_GRIPPER` and `GripperStateType` description to say that `WIDTH` mode specifies its width starting from closed. Also add in the nominal 127.5mm fully-closed number.

---

## [1.54.0]

### Changed
- `tcode_labware/costar_3603_plate.json`: pinch center is 3mm up, not 10mm up,
  bringing it in line with other spots
  (`aceta/tcode/tcode/labware_structures.py`, and
  `aceta/robot/tests/data/labware/well_plate.json` which is generated from
  `labware_structures.py`).
- `TCodeServicerClient`: if you pass `resume_from_pause=True`, then when the
  fleet pauses (if the script isn't done), prompt the user via stdin to press
  enter to restart it. Useful for running scripts where you want to go do
  something by hand halfway through.
- `scripts/execute_tcode_file.py`: new cmd-line arg `-p` sets
  `resume_from_pause=True`.
- `scripts/calibrate_tool.py` can take a cmd-line argument for which tool to
  calibrate, instead of just a TUI input after starting it.

---

## [1.53.0]
### Added
- `EnterTeachModeRequest.j2_position_mode`, to switch teach mode between zero-G mode (every joint moves by
    hand) and jog mode (J2 holds its position, to be jogged). Needs a tcode servicer with torque
    mode teaching.
- `EnterTeachModeResponse.supports_torque_mode`: whether the robot has zero-G and jog modes.
- `TCodeServicerClient.teach_point`: spacebar switches between zero-G and jog modes; `w`/`s` jog
    J2 and switch to jog mode. Robots without torque mode get the old `w`/`s`/`q` controls.

### Changed
- Teach mode TUI (`TCodeServicerClient.teach_point`) used to queue up motions
  if you pressed `w` or `s` quickly. It now drops the extra presses instead.
  Slower but safer.

---

## [1.52.1]
### Changed
- `py-organelles` bumped to v4.2.0, which adds full support for
    `SerialNumber.from_int(0xFFFFFFFFFFFFFFFF)` and moves the unittest `Factory` entry from
    255 to 254. Nothing here reads either.

---

## [1.52.0]
### Changed
- Now depends on `py-organelles`.
- Schema versioning machinery moved to `py_organelles.schema_versioning`.
    - Moved: `MigrationRegistry`, `SchemaRegistry`, `CompatContext`, `APIHistoryLog`, the compat errors, and the migrate/load functions.
- The guts of `BaseSchemaVersionedModelV1` are now in
  `py_organelles.schema_versioning.BaseSchemaVersionedModel`.
- `load_api_object`, `migrate_data_to_latest`, and `migrate_data_to_version` all handle a
    missing `schema_version` the same way, through a new `unversioned_is_v1` argument: version 1
    if set, `InvalidDataError` if not. In `load_api_object`, a version looked up from
    `api_version` comes first. Nothing sets `unversioned_is_v1` yet.
- It's possible to migrate an unversioned nested schema, though we don't actually do it.

### Fixed
- `SchemaRegistry.build_instance` uses its `key` argument. It used `data["type"]` regardless.

### Removed
- No longer exported; get them from `py_organelles` instead:
    - `APIVersion`, `SchemaName`, `SchemaVersion`
    - Errors: `DeprecatedSchemaError`, `InvalidDataError`, `SchemaVersionMismatchError`, `TargetSchemaExistsError`, `TargetSchemaNotFoundError`

---

## [v1.51.1]
### Added
- `scripts/swap_to_tool.py` script to swap between tools on a robot using Tcode.

---

## [v1.51.0]
### Added
- `ModuleId`: a `LabwareHolder` naming a registered module, so labware can be created on, put
    down onto, or have its lid stored on a module.

### Changed
- `ADD_MODULE` renamed to `REGISTER_MODULE`, taking a `ModuleDescription` under `description` in
    place of a `ModuleDescriptor` under `descriptor`. Modules are never resolved against the
    fleet, so a partial descriptor had nothing to be completed from.
- Stored `ADD_MODULE` payloads migrate via the rename in `APIHistoryLog.migrations` and
    `REGISTER_MODULE`'s v1 to v2 migrator, which raises on a descriptor missing a required field.
- `CREATE_LABWARE` v4, `PUT_DOWN_LABWARE` v2, `REMOVE_LABWARE_LID` v3: `LabwareHolder` gains
    `ModuleId`. No fields change, so each migrator only moves the version.

### Removed
- The `add_module` schema package. `REGISTER_MODULE` v1 reproduces its class.

---

## [v1.50.0]
### Added
- `ADD_MODULE`: registers a module and assigns it an id, mirroring `ADD_ROBOT` and
  `ADD_LABWARE`. A module is a deck-side device that both holds labware at an offset pose and
  accepts commands of its own; registering it gives it an execution queue, so work addressed
  to the module is ordered against the module's other work rather than against a robot's.

  `location` is a discriminated union of two existing location types, distinguishing mobile
  modules from fixed ones: a `LocationAsLabwareHolder` places the module in a deck slot, so it
  can be moved between slots like any other labware; a `LocationRelativeToRobot` fixes it at a
  pose relative to the robot's root node, for modules that are bolted down.
- `ModuleDescription` / `ModuleDescriptor`: a deck-slot module (magdeck, riser) that holds
  other labware at an offset pose, so labware resting on it — and everything derived from that
  pose, such as well locations and gripper pick/place targets — is raised relative to the deck
  slot. The offset is a single `holder_transform` `Matrix`, matching `pinch_offset_transform`
  and the `Location*` types. `supports_liftable_labware` is required, mirroring `pinchable`
  on the labware base: set it `False` for modules whose body blocks the gripper's lift
  paddles, forcing held labware to be PINCH-grasped. The module itself is never lifted — the
  field describes what it permits of the labware it holds.

  Modules are **not** in the `LabwareDescriptor` union; they are registered with `ADD_MODULE`
  rather than `ADD_LABWARE`, so one physical module has exactly one id.
- `RobotStatusDetail.serial_number`: the robot's physical serial number, when resolved.
  Defaults to `None`.
- `GetStatusResponse.mock`: whether the server is running against a mock fleet. Defaults to
  `False`, so a server that does not report it is assumed to be driving real hardware.

### Changed
- `SEND_WEBHOOK` v2 adds a required `module_id`, naming the module registered earlier by
  `ADD_MODULE`. The command executes from that module's queue, so sending a webhook no longer
  occupies a robot; order it against robot motion with `depends_on` or `sync_group` on the
  schedule envelope.

  Previously `SEND_WEBHOOK` named no target at all, so a scheduler routing on an id treated it
  as fleet-level: the command completed at schedule time and never executed, which meant
  `pause_execution` never paused.

  As with `PAUSE` v1→v2, the migrator **raises** rather than fabricating a value. A v1 payload
  names no module and there is no way to infer which device it belonged to.

---

## [v1.49.0]
### Added
- `CALIBRATE_LABWARE_WELL_CENTER` command: probes a well's inner walls to correct a
    labware's well x/y centers.

---

## [v1.48.0]
### Added
- The code that migrates old schemas to newer versions will recursively migrate
  nested schemas.
    - Only works when migrating to the newest known version.
### Changed
- `scripts/execute_tcode_file.py` migrates the tcode to the newest API version
  before running it.

---

## [v1.47.0]
### Fixed
- `TCodeServicerClient.execute_run_loop` (and so `run_script`) raises `RuntimeError` when the
    servicer reports a failed command, instead of logging and returning as if the script had
    completed — callers and CLI exit codes now reflect the failure.

---

## [v1.46.0]
### Added
- Add `ADD_PIPETTE_TIP_GROUP.pipette_tip_locations` value to enable users to explicitly specify where to resolve a given pipette tip group.
- Add default of `None` to `ADD_PIPETTE_TIP_GROUP.descriptor`
- Add the following `ValidationErrorCodes`:
    - `INVALID_INDEX`
    - `INCOMPATIBLE_LABWARE`
    - `INSUFFICIENT_LABWARE_DESCRIPTION`
    - `INVALID_PIPETTE_TIP_GROUP_SHAPE`
    - `INVALID_EITHER_OR_PARAMETERS`
    - `INVALID_LABWARE_DESCRIPTOR`

### Fixed
- tcode_api.api.compat move lidding change registry from v1.46.0 to v1.45.0

---

## [v1.45.0]
### Changed
- Thermo NUNC 266120 plate & lid pinch offsets tuned to work for stacking and lidding/delidding.
- `tcode_api.api.WellPlateDescript[ion|or]` schemas migrated to v5 to include `Liddability` schema.
- Removed `ResolverErrorCode` entries `DESCRIPTOR_INCOMPATIBVLE_WITH_LID`, `ID_EXISTS`, and `LID_ID_REQUIRED` 
    in favor of the `ValidatorErrorCode` entries of the same.
- Modify `describe_well_plate` implementation to not specify liddability unless explicitly told to
    in the arguments.
- `tcode_api.api.LiddabilityDescript[ion|or]` schemas to marshal all data regarding the
    liddability of a labware: can it be lidded, where does the lid go, and what kind of lid is it.
- `supports_lid` argument to `describe_well_plate` that allows the easy creation of an unlidded
    lid-supporting labware while maintaining backward-compatible scripts.

---

## [1.44.0]
### Added
- `prompt_accept_deck_layout` utility function to show user the deck layout and prompt acceptance.

### Changed
- Additional arg documentation for Tcode Client run_script function
- Tcode Client run_script function now runs `prompt_accept_deck_layout` by default, can be turned
    off with a flag arg.
- `scripts/execute_tcode_file.py` now streams the log messages from the client.

---

## [1.43.0]
### Changed
#### `scripts/calibrate_tool.py`
- Added option to change targeted deck slot for tip box
- Added gripper as calibration option
- Added "smart" selection of -z vs -xy when no flag provided

---

## [1.42.1]
### Added
- Added party mode script
- Default progress display for `TCodeServicerClient.run_script()`

### Fixed
- Fixed mismatching batch scheduling type between TCode server and client

---

## [v1.42.0]
### Added
- pull request template, modeled after that of `aceta`
- `runner.py` for standardized, easy running of the linting, formatting, and tests.
- New `ValidatorErrorCode`s:
   - `INCOMPATIBLE_LABWARE`
   - `HOLDER_OCCUPIED`
- New `ResolverCode`s:
   - `DESCRIPTOR_INCOMPATIBLE_WITH_LID`
   - `LID_ID_REQUIRED`
- `pinchable` field on `Lid`, `WellPlate`, `Trash`, `TubeHolder`, and `PipetteTipBox`
  descriptions/descriptors (v4), indicating whether the labware can be lifted with a pinch grip.
  Introduced via new `base/labware_description/v2.py` (`BaseLabwareDescriptionV2`/
  `BaseLabwareDescriptorV2`) so v1-v3 schemas are untouched; v3->v4 migration backfills
  `pinchable` per labware kind (`True` for Lid/WellPlate, `False` for
  Trash/TubeHolder/PipetteTipBox), matching existing pinch-vs-lift behavior in `robot`/`tcode`.
- `pinch_offset_transform` field on `BaseLabwareDescriptionV2`/`BaseLabwareDescriptorV2`, required
  when `pinchable` is `True` (validated) and disallowed otherwise. `Lid`/`WellPlate`'s v3->v4
  migration backfills it from the historical pinch offsets in `tcode.resolver.create_labware`
  (2mm/10mm in z respectively).
- `scripts/migrate_schemas.py` tool to migrate tcode_labware automatically.
- run_tests workflow

### Changed
- `commit-hook` now uses `runner.py`
- `migrate.py` files across `tcode_api.schemas` now type their `MIGRATORS` dict values as
  `Migrator` (from `tcode_api.schemas.registry`) instead of `Callable`.
- Shared base classes (`BaseTCodeCommand`, `BaseLabwareDescription`, etc.) moved from flat
  `base.py` files into versioned `base/<model>/v1.py` packages, one model per file
  (`Description`/`Descriptor` pairs kept together), with class names suffixed `V1`. No
  behavior change; internal-only, not part of the public API.
- Added `DiscoverFleetRequest` and `DiscoverFleetResponse` models for fleet discovery API.
- `LabwareIO` replaced with `SchemaIO` in `tcode_api.utilities`: dispatches by each file's own
  `"type"` field via `schema_registry` instead of a hardcoded `LabwareDescription` adapter, so
  one instance can load a directory mixing schema kinds, and `load()` now migrates data to the
  current version before validating instead of failing on stale fixtures. `load_labware()` keeps
  its prior signature/return type as a thin wrapper. `scripts/migrate_labware.py` renamed to
  `scripts/migrate_schemas.py` and simplified accordingly.

### Fixed
- standardize usage of `Field(examples=...)` in `servicer_api` to avoid `pydantic` warnings about `example=...` being deprecated
- All `Description`/`Descriptor` builders (`_build_lid`, `_build_well_plate`, `_build_grid`,
  etc. -- 15 total) fell back from the strict `Description` to the all-optional `Descriptor`
  on *any* `ValidationError`, silently masking real validation failures (e.g. a `pinchable=True`
  labware missing its required `pinch_offset_transform`) as if the data were merely a partial
  record. New shared `schemas.registry.build_description_or_descriptor` helper narrows the
  fallback to `ValidationError`s where every reported error is a missing field.

### Deprecated
- Dropped support for python 3.11

---

## [1.41.0]
## Added
- `tcode_api.cli.robot_serial_number_annotation` plac canned annotation for providing a target
    robot in preparation for supporting single-robot targeting within fleets.
- Integrate robot targeting by serial number into all tcode_api scripts.
- Update demo plate walkthrough to include pipette volume parametrically

## [1.40.1]
## Fixed
- Fix `TCodeServicerClient` requests call to tcode servicer `serial_number_lookup` endpoint

---

## [1.40.0]
### Added
- `TCodeServicerClient.serial_number_lookup` method
- `SerialNumberLookupRequest`, `SerialNumberLookupResponse`, `SerialNumberLookupResult` models for serial number lookup API.
    - API intended to fetch serial numbers of entities resolved to ids by tcode service

### Fixed

### Refactored

---
