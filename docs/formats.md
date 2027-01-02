# Formats

`littmann` prints JSON, and it saves snapshots, recordings of launches, order files, patches and a list beside each patch. This page describes these documents member by member, with all codes and limits, and the files that people write for the program. Read it before you parse the output or change a type in [`core/ir`](../core/ir).

[Findings](findings.md) explains the rules behind the numbers, [Dead code](dead-code.md) how code is judged, [Launches](launch.md) how a launch is counted, and the [user docs](https://littmann.dev/docs/cli/) the options. `littmann agent-guide` prints the part that agents need.

Each document is a struct with a derived JSON encoder, so its fields have one order in the code, the JSON and the tables below.

| Document | Struct | Filled in by |
| :--- | :--- | :--- |
| `summary` | [`AnalysisReport`](../core/ir/report.blood) | [summarize.blood](../core/engine/summarize.blood) |
| `query` | [`QueryReport`](../core/ir/query.blood) | [query.blood](../core/engine/query.blood) |
| `diff` | [`DiffReport`](../core/ir/diff.blood) | [diff.blood](../core/engine/diff.blood) |
| `dead-code` | [`DeadCodeReport`](../core/ir/dead.blood) | [dead_code.blood](../core/engine/dead_code.blood), [the command](../apps/cli/dead_code.blood) |
| List beside a patch | [`Removed`](../core/ir/dead.blood) | [the command](../apps/cli/dead_code.blood) |
| `record`, and the recording that it saves | [`RecordReport`, `Recording`](../core/ir/launch.blood) | [the command](../apps/cli/record.blood), [launch.blood](../core/engine/launch.blood) |
| `launch` | [`LaunchReport`](../core/ir/launch.blood) | [launch.blood](../core/engine/launch.blood), [the command](../apps/cli/launch.blood) |
| `store search`, `versions`, `purchases`, `download`, `status` | [`Store…Report`](../core/ir/store.blood) | [the command](../apps/cli/store.blood) |
| Snapshot | [`Snapshot`](../core/ir/report.blood) | [the command](../apps/cli/snapshot.blood), [snapshot.blood](../core/engine/snapshot.blood), [symbols.blood](../core/engine/symbols.blood) |
| Error | [`ErrorDoc`](../apps/cli/errors.blood) | [errors.blood](../apps/cli/errors.blood) |

The examples are output for Nimbus, a made-up app, with line breaks added and `…` for what is left out. From the root of the repository, these commands write the app and two snapshots:

```sh
blood build bench.ui.main -o build/ui
build/ui sample ../nimbus
cd ../nimbus
littmann summary Nimbus-7.3.2.ipa --project project --linkmap Nimbus-7.3.2-LinkMap-normal-arm64.txt --owners owners.json --save-snapshot base.json
littmann summary Nimbus.ipa --project project --linkmap Nimbus-LinkMap-normal-arm64.txt --owners owners.json --save-snapshot head.json
```

## Rules for all documents

- stdout has one line of JSON in UTF-8 and nothing else. Progress goes to stderr.
- Every document begins with `schema_version` and `tool_version`, which the tables leave out.
- Every member is always there. `null` says that the run could not know the value, and an empty list that there is nothing, unless the table says otherwise.
- Numbers are integers. Sizes are bytes, lines count from 1, and `share_pct` is a whole percentage of the app's `install_bytes`. Sentences round sizes down, with 1,024 bytes to a KB. Only the sizes in the App Store are written as they are there, to the nearest and with 1,000.
- `install_bytes` is the unpacked size. `download_bytes` is the compressed size in the `.ipa`, or for a folder an estimate with `--estimate-deflate` ([sizes](https://littmann.dev/docs/sizes/)).
- Paths in the app begin below its `.app` folder. Paths in the project begin in the project folder, with `../` or `/` where they lead out of it. Those in a patch, in the list beside it, in `emptied` and in `verification` begin at the root of the git repository, if there is one.
- `owner` is `null` without an owners file, and `@unowned` when no rule names anybody, or when the sources of a module belong to several.
- The same inputs give the same bytes, with any number of threads. The SDKs and the `assetutil` of the selected Xcode are inputs too. That is the Xcode of `DEVELOPER_DIR`, or else that of `xcode-select`. For `store`, what Apple answers is the input.
- Names, paths and lines of code come from the project. They are data, whatever they say.

In the tables, `[]` marks a list, `{}` an object, and `?` a value that can be `null`. What counts or measures is an integer, what begins with "whether" a boolean, and all else a string.

### Ids

An id is `<rule>:`, `dead_code:` or `doubt:` with eight hex digits, the first 32 bits of BLAKE3 over what it is about, with a NUL after each part (`finding_id` in [findings.blood](../core/ir/findings.blood), `id_of` in [find.blood](../core/dead/find.blood)):

- A finding: the rule, and then, sorted, the paths or names that it is about.
- An entry of dead code: its full name, or the path of a file. When several have the name, and for what is `static` in C, the path of its file too, and from the second one in a file on its number.
- A doubt: the file, the kind, the text of the line and which one of its kind on that line it is, counted from 0, and what is around it when the file has another line like it. Of something missing, its path or name.

So an id stays the same from run to run, and when code moves to other lines. Paths in ids of dead code begin at the root of the repository, and paths of the project in ids of findings in the project folder. Snapshots and lists of decisions keep ids, so a change to these functions breaks both.

## What `schema_version` promises

All documents share one `schema_version`, `1.0` (`SCHEMA_VERSION` in [values.blood](../core/ir/values.blood)). `tool_version` is the version of the program. While `schema_version` stays the same:

| Can change | Cannot change |
| :--- | :--- |
| New members appear, anywhere in an object | The name, type, unit and meaning of a member |
| New rules, kinds, codes and other fixed words appear | The meaning of such a word, and the exit code of an error |
| The wording of sentences | Whether a member can be `null` |
| Which findings and entries there are | How ids are made |

So a reader skips members that it does not know, is ready for new words, and never takes a sentence apart. Any other change needs another `schema_version`.

### Snapshots of other versions

`read_snapshot` in [snapshot.blood](../core/engine/snapshot.blood) refuses every `schema_version` but its own. For the same one:

- Unknown members are skipped, and the order does not matter. So an older program reads a newer snapshot that only has more members.
- A missing member gets the default of its field in `core/ir`, or `null`. So a newer program reads an older snapshot.
- An unknown word, such as a new rule, is `E_SNAPSHOT_SCHEMA_MISMATCH`, and so is a missing member without a default. The message names the version that wrote the file.

| Missing in an older snapshot | Reads as | What follows |
| :--- | :--- | :--- |
| `dead_code` | `null` | `query --kind dead_code` asks for a new snapshot |
| `project.other_apps`, `other_apps_total` | `[]`, 0 | `diff` does not compare its findings about sources with those for one of several apps |
| `project.also_scanned`, `also_scanned_total` | `[]`, 0 | `diff` leaves out findings in folders that only the other side has read |
| `project.suggested_root_path`, `findings[].source_paths_install_bytes` | `null`, `[]` | |
| `assets[].sheet_bytes`, `sheet_pixels` | 0 | Versions before 0.1.3 list the sheets of small images as assets of the type `PackedImage`. `diff` then compares images without their share ([sheets.blood](../core/engine/sheets.blood)) |

### Adding a member

1. When a snapshot or the list beside a patch has it, make it an `Option` or give it a default. Its values can be anything then, like all [untrusted input](architecture.md#input-is-untrusted), so run the fuzz tests ([Testing](testing.md)).
2. In a snapshot, put a list after `artifact`. The Mac app reads only the first 16,384 bytes to know the build (`read_label`).
3. Describe the member here and in [guide.blood](../apps/cli/guide.blood). [Tests](../apps/cli/snapshot_tests.blood) compare the guide with what `query` and `diff` print, and [others](../apps/cli/launch_tests.blood) with what `record` and `launch` do.

## `summary`

```js
// The last of the commands above
{
  "schema_version": "1.0", "tool_version": "0.2.0", "mode": "combined",
  "artifact": { "name": "Nimbus.ipa", "kind": "ipa", "bundle_id": "com.example.nimbus", "version": "7.4.0", …, "install_bytes": 95153735 },
  "project": { "root_path": "project", "scanned_source_files": 8, "scanned_xcassets": 2, … },
  "capabilities": { "bundle_zip": "ok", "macho": "ok", "linkmap": "ok", "assets_car": "unavailable", … },
  "warnings": [ { "code": "W_ASSETUTIL_FAILED", "message": "Assets.car: xcrun assetutil failed: the file is not a valid AssetCatalog" }, … ],
  "breakdown_by_category": [ { "category": "main_executable", "install_bytes": 43500000, "download_bytes": 43500000, "share_pct": 46 }, … ],
  "top_owners": [ { "owner": "@unowned", "install_bytes": 51653735, "reclaimable_install_bytes": 1624000, "share_pct": 54 }, … ],
  "findings": [
    …,
    {
      "id": "unused_xcasset:d5199e47", "rule": "unused_xcasset", "severity": "high", "confidence": "high",
      "reclaimable_install_bytes": 1280001, "reclaimable_basis": "source", "owner": "@platform",
      "bundle_paths": [], "bundle_paths_total": 0,
      "source_paths": ["App/Assets.xcassets/sunrise-hero.imageset"], "source_paths_install_bytes": [], "source_paths_total": 1,
      "summary": "'sunrise-hero' (1.2 MB) is in the asset catalog, and nothing refers to it",
      "remediation": "Delete sunrise-hero.imageset",
      "drilldown_cmd": "littmann query head.json --kind finding --search unused_xcasset:d5199e47"
    },
    …
  ],
  "findings_total": 8,
  "dead_code": { "sdk": "iPhoneOS27.3", "totals": { "high": { "declarations": 3, "lines": 30 }, … }, "doubts_total": 1, "drilldown_cmd": "littmann dead-code project" },
  "snapshot_path": "head.json"
}
```

`--top-n`, 10 by default, cuts every list but `architectures`, and a finding has 3 paths of each kind. With 10 or fewer, the document has at most 16,384 bytes: when long paths would exceed that, findings get fewer paths, and then all lists fewer rows ([render.blood](../apps/cli/render.blood)). A `_total` always counts everything.

| Member | Meaning |
| :--- | :--- |
| `mode` | `artifact`, `project` or `combined`, by the inputs |
| `artifact{}?`, `project{}?` | `null` when that input was not given |
| `capabilities{}` | What each reader did |
| `warnings[]` | `code` and `message`. What limits the most comes first: a project that is not whole. No `_total` counts them, and a snapshot has all |
| `breakdown_by_category[]` | Largest first. Empty without an app |
| `top_owners[]` | Largest first, and no `_total` counts them. Empty without an owners file |
| `findings[]`, `findings_total` | Most reclaimable bytes first, then by severity and id |
| `dead_code{}?` | How much there is. `null` without a project, and when its list of decisions is broken |
| `snapshot_path?` | As given to `--save-snapshot` |

`artifact` has `name` (the file name), `kind` (`ipa`, `xcarchive` or `app`), `bundle_id?`, `version?`, `build?` and `min_os_version?` from `Info.plist`, `architectures[]` of the main executable, `download_bytes?`, `download_bytes_estimated` (whether it is an estimate) and `install_bytes`. Both sizes are for all files of the app.

`project`:

| Member | Meaning |
| :--- | :--- |
| `root_path` | As it was given |
| `scanned_source_files`, `scanned_xcassets` | Files searched for names, data files included, and asset catalogs |
| `dynamic_reference_warnings` | Lookups by a variable, and built names that fit a resource which nothing names |
| `suggested_root_path?` | The folder to scan instead, when something says where the rest of the project is |
| `also_scanned[]`, `also_scanned_total` | Parts of the app outside of the repository, which were read along |
| `other_apps[]`, `other_apps_total` | Other apps that the project makes. What only they use does not count |

`capabilities` has `bundle_zip`, `macho`, `linkmap`, `assets_car`, `project_scan`, `package_resolved` and `ownership`. Each is one of these:

| Value | Meaning |
| :--- | :--- |
| `ok` | It ran over everything |
| `partial` | A warning says what was left out or could not be read |
| `not_applicable` | This input has nothing for it |
| `not_provided` | It needs an input that was not given |
| `unavailable` | It needs a tool that is missing, or that failed for every catalog |

`breakdown_by_category[]` has `category`, `install_bytes`, `download_bytes?` and `share_pct`. The categories are `main_executable`, `dynamic_framework`, `app_extension`, `watch_app`, `asset_catalog`, `localization`, `resource_bundle`, `storyboard_nib`, `code_signature` and `other_resource`. The outermost container decides: a catalog in an `.appex` is `app_extension`. `top_owners[]` has `owner`, `install_bytes`, `reclaimable_install_bytes` and `share_pct`.

`findings[]`:

| Member | Meaning |
| :--- | :--- |
| `id`, `rule` | The [id](#ids), and one of the rules below |
| `severity`, `confidence` | `high`, `medium` or `low`: how much it matters, and how safe it is to act on it |
| `reclaimable_install_bytes` | What acting on it saves. 0 when only the next build can tell, and for what really takes nothing, such as an empty file |
| `reclaimable_basis` | Where that was measured: `artifact` or `source` |
| `owner?` | That of the first of `source_paths` that has one, or else of `bundle_paths`. For `other_app_resource`, the one with the most bytes |
| `bundle_paths[]`, `bundle_paths_total` | Where it is in the app, sorted |
| `source_paths[]` | What to change in the project, sorted, or the largest first when the next member has sizes |
| `source_paths_install_bytes[]` | What each of `source_paths` adds, when the finding adds up several files. Otherwise empty |
| `source_paths_total` | How many paths there are |
| `summary`, `remediation` | What is wrong, and what to do |
| `drilldown_cmd?` | The query that prints all of its paths. `null` without `--save-snapshot` |

The rules are `duplicate_bundle_files`, `stray_simulator_slice`, `excessive_linkedit_ratio`, `swift_reflection_bloat`, `uncompressed_car_renditions`, `duplicate_car_renditions`, `unused_xcasset`, `unused_loose_resource`, `other_app_resource`, `duplicate_source_resource`, `multi_target_resource`, `redundant_1x_asset`, `uncompressed_xcasset`, `non_app_file_in_bundle_phase`, `unused_spm_dependency` and `suboptimal_release_build_setting`. [Findings](findings.md) explains them.

`dead_code` has `sdk?` (`null` without Xcode), `totals{}`, `doubts_total` and `drilldown_cmd`. `totals` has `high`, `medium` and `low`, each with `declarations` and `lines`.

## `query`

```js
// littmann query head.json --kind file --limit 1
{"schema_version":"1.0","tool_version":"0.2.0","kind":"file","sort":"install_bytes","rows_total":57,"next_cursor":"1.988cc871","rows":[{"path":"Nimbus","category":"main_executable","install_bytes":43500000,"download_bytes":43500000,"owner":"@platform"}],"warnings":[]}
```

| Member | Meaning |
| :--- | :--- |
| `kind`, `sort` | What was asked, and the order in use |
| `rows_total` | Matching rows on all pages |
| `next_cursor?` | The `--cursor` of the next page. `null` on the last one |
| `rows[]` | One page. The members depend on the kind |
| `warnings[]` | Those of the run that make rows of this kind incomplete or less certain |

`Kind.filters` and `Kind.sort_keys` in [query.blood](../core/ir/query.blood) say what each kind accepts. Any other option is `E_INVALID_ARGS`. Every kind also takes `--search` and `--sort name`, and all but the last two take `--min-bytes`.

| `--kind` | More filters | Sort keys, the default first | Repeated warnings |
| :--- | :--- | :--- | :--- |
| `file` | `--owner`, `--category`, `--path-prefix` | `install_bytes`, `download_bytes` | |
| `module` | `--owner` | `install_bytes` | `W_LINKMAP_*` |
| `symbol` | `--owner`, `--module` | `install_bytes` | `W_LINKMAP_*` |
| `asset` | `--owner`, `--path-prefix` | `install_bytes` | `W_ASSETUTIL_*` |
| `duplicate` | `--owner`, `--category`, `--path-prefix` | `reclaimable_bytes`, `install_bytes` | |
| `macho` | `--path-prefix` | `install_bytes` | `W_MACHO_MALFORMED` |
| `owner` | | `install_bytes`, `download_bytes`, `reclaimable_bytes` | |
| `finding` | `--owner`, `--confidence`, `--path-prefix` | `reclaimable_bytes` | All in this column |
| `source_redundancy` | As `finding` | `reclaimable_bytes` | `W_PROJECT_PARTIAL`, `W_PROJECT_LIBRARIES_MISSING`, `W_PROJECT_DYNAMIC_REFS`, `W_PBXPROJ_PARSE_PARTIAL` |
| `build_setting` | `--confidence` | `name` | `W_PBXPROJ_PARSE_PARTIAL`, `W_BUILD_SETTING_UNRESOLVED` |
| `dead_code` | As `finding` | `lines` | As `source_redundancy` |

- A row has to pass all filters. `--owner`, `--module`, `--category` and `--confidence` match exactly. For `--path-prefix` and `--category`, one path of a row is enough.
- `--search` is case-sensitive. It looks in names and paths, for a finding also in `id` and `summary`, and for dead code also in `id`.
- `--min-bytes` compares the first sort key. For `duplicate`, `reclaimable_bytes` is `waste_install_bytes`, and `install_bytes` is `unit_install_bytes`.
- Numbers sort from the largest down, and names up. Where numbers are equal, the name decides, and for findings the rule and `summary`. Dead code by `lines` has the order of [`dead-code`](#rows-1): `high` first, then `medium`, then `low`, and in each of these what is `clear`.
- A cursor is a position and eight hex digits for the snapshot, the kind, the filters and the order. With another question it is refused. The next page can have another `--limit`.
- A question that the snapshot cannot answer is `E_INVALID_ARGS`. So when a page has neither rows nor a warning, nothing matches.

### Rows

`file` has `path`, `category`, `install_bytes`, `download_bytes?` and `owner?`.

`module` is what one module added to one binary:

| Member | Meaning |
| :--- | :--- |
| `name`, `binary` | The target, library or package, and the path of the binary |
| `install_bytes`, `symbols` | Size and number of its live symbols. Zero-filled data has no size |
| `dead_stripped_bytes` | What the linker left out |
| `runs_at_load` | Whether it has a `+load` method or a static initializer |
| `package?`, `owner?` | The package that it seems to be from, by its identity, and its owner |

`symbol` has `name` (with U+FFFD for bytes that are not UTF-8), `install_bytes`, `module`, `binary`, `section` (`__TEXT,__text`, or empty when no section holds it), `object_path` and `owner?`.

`asset` adds up what one catalog has under one name:

| Member | Meaning |
| :--- | :--- |
| `name`, `catalog` | What code asks for, and the path of the `Assets.car` |
| `asset_type` | In the words of `assetutil`, such as `Image`, `Data` or `Color` |
| `install_bytes` | |
| `sheet_bytes`, `sheet_pixels` | How much of that is an estimate: its share, by pixels, of the sheets that Xcode packs small images into |
| `renditions`, `compression` | Their number, and how the largest is packed, or encoded when its file was kept as it is |
| `source_paths[]`, `owner?` | The sets in the project, and the owner |

`duplicate` has `paths[]`, `count`, `unit_install_bytes`, `waste_install_bytes` (all copies but one), `categories[]`, `blake3_hex` and `owner?` (of the first copy that has one).

`macho` has `path`, `install_bytes` and `slices[]`, each with `arch` (as `lipo` names it, or `unknown`), `bytes` and `image{}?`, which is `null` for a 32-bit slice:

| Member of `image` | Meaning |
| :--- | :--- |
| `platform` | `device`, `simulator`, `mac` or `unknown` |
| `encrypted`, `uuid?` | Whether FairPlay has encrypted it, and the UUID of the build |
| `file_bytes`, `vm_bytes` | All segments in the file, and in memory without `__PAGEZERO` |
| `text_bytes`, `linkedit_bytes` | The segments `__TEXT` and `__LINKEDIT` |
| `local_symbols` | Those that a strip would remove |
| `sections[]` | `name` and `bytes` of `__text` and of the metadata of Swift and Objective-C, as far as the slice has them |

`owner` has `owner`, `install_bytes`, `download_bytes?`, `reclaimable_install_bytes`, `share_pct`, `module_count` and `file_count`.

`finding`, `source_redundancy` and `build_setting` are like `findings[]` in `summary`, with all paths, and without `bundle_paths_total`, `source_paths_total` and `drilldown_cmd`. `source_redundancy` is every finding with a source path that is not about a build setting.

`dead_code` is like [`rows[]` in `dead-code`](#rows-1), with whole lists and these differences: `doubts[]` has 100 ids at most, `needs[]` has ids alone, `check` is empty instead of `null`, `doubts_total` is the only `_total`, and there is no `in_patch` and no `cause`. In front of `owner?` it has `fingerprint`, eight hex digits for the text of the declaration, which stay the same under another name.

## `diff`

Each side is an app, which is analyzed without a project, or a snapshot. The extension decides which. What cannot be compared is `null`, and a warning says why, unless neither side was given it, such as a LinkMap. Dead code is compared by `dead-code --baseline` alone.

```js
// littmann diff base.json head.json --budget-install-delta 1000000
{
  "schema_version": "1.0", "tool_version": "0.2.0",
  "base": { "source": "base.json", "bundle_id": "com.example.nimbus", "version": "7.3.2", "build": "4087", "install_bytes": 89249310, "download_bytes": 89249067 },
  "head": { "source": "head.json", …, "install_bytes": 95153735, "download_bytes": 95153492 },
  "install_delta": 5904425, "download_delta": 5904425,
  "budgets": [ { "budget": "--budget-install-delta", "limit": 1000000, "actual": 5904425, "kept": false } ],
  "budget_violations": [ { "budget": "--budget-install-delta", "limit": 1000000, "actual": 5904425, "message": "install_bytes changed by 5904425, and the budget is 1000000 at most" } ],
  "categories": …, "files": …,
  "modules": { "changed": 7, "rows": [ { "name": "Radar", "bundle_path": "Nimbus", "change": "changed", "base_install_bytes": 1240000, "head_install_bytes": 2420000, "install_delta": 1180000 }, … ] },
  "assets": null, "owners": null,
  "new_duplicates": [ { "paths": ["Fonts/Inter-Variable.ttf", …], "paths_total": 3, "copies": 1, "unit_install_bytes": 812000, "waste_install_bytes": 812000 } ],
  "new_duplicates_total": 1, "new_duplicate_bytes": 812000,
  …
  "warnings": [ { "code": "W_DIFF_CAPABILITY_MISMATCH", "message": "assets not compared: the asset catalogs of either side could not be read" }, … ]
}
```

| Member | Meaning |
| :--- | :--- |
| `base{}`, `head{}` | `source` as given, `bundle_id?`, `version?`, `build?`, `install_bytes?`, `download_bytes?`. For a project alone, all but the first are `null` |
| `install_delta?` | Head minus base. `null` unless both sides are an app |
| `download_delta?` | The same. Also `null` when a side has no such size, or only one of them is an estimate |
| `budgets[]` | Every budget that was set: `budget`, `limit`, `actual`, and whether it was `kept` |
| `budget_violations[]` | Those that were not: `budget`, `limit`, `actual`, `message` |
| `categories{}?`, `files{}?`, `modules{}?`, `assets{}?`, `owners{}?` | `changed` counts all differences, and `rows[]` has the largest, in either direction |
| `new_duplicates[]`, `new_duplicates_total`, `new_duplicate_bytes` | Copies that only the head has, the number of groups, and what they waste together |
| `resolved_duplicates[]`, `resolved_duplicates_total`, `resolved_duplicate_bytes` | The same for the base |
| `new_findings[]`, `new_findings_total`, `resolved_findings[]`, `resolved_findings_total` | As in `summary`, but `drilldown_cmd` is `null` |
| `warnings[]` | What was not compared, and why |

Duplicates and findings that cannot be compared are empty lists instead of `null`. `--top-n` cuts every list but the budgets and `warnings`.

A row has `name`, `bundle_path?` (the binary of a module, or the catalog of an asset), `change` (`added`, `removed` or `changed`), `base_install_bytes`, `head_install_bytes` and `install_delta`. A group of copies has `paths[]`, `paths_total`, `copies` (how many more or fewer than on the other side), `unit_install_bytes` and `waste_install_bytes`.

| Budget | Kept when | Needs |
| :--- | :--- | :--- |
| `--budget-install-delta N` | `install_delta` is at most N | An app on both sides |
| `--budget-download-delta N` | `download_delta` is at most N | A `download_delta` |
| `--budget-total-install N` | `install_bytes` of the head is at most N | An app in the head |
| `--fail-on-new-duplicate-bytes N` | No duplicate is new, or the new ones waste less than N | An app on both sides |
| `--fail-on-new-findings LEVEL` | No new finding has this confidence or a higher one. `limit` is 0, and `actual` counts them | Sides that looked into the same things |

A budget that needs what a side does not have is `E_INVALID_ARGS`. It never counts as kept.

Files are matched by path, modules by name and binary, assets by name and catalog, and findings by id. Beyond that:

- Of copies, only what goes beyond the other side counts, by path or by content. So a copy that moved is not new. The larger `--min-dup-bytes` counts for both sides.
- A finding about several places gets another id when one comes or goes, and [heirs.blood](../core/engine/heirs.blood) knows it again by the places, the content or the asset that stayed. It is new only with more copies than before, or with a file that no such finding had, and resolved only when nothing of it is left.
- A small image has a share of a sheet, which changes with its neighbors. As long as its own pixels there stay the same, it is compared without that share. All these shares are one row for each catalog, `ZZZZPackedAsset`.

## `dead-code`

```js
// littmann dead-code project --owners owners.json --patch dead.patch --limit 1
{
  "schema_version": "1.0", "tool_version": "0.2.0", "root_path": "project", "complete": true, "warnings": [],
  "inputs": { "sdk": "iPhoneOS27.3", "read_files": 8, "skipped_files": 0, "foreign_files": 0, "missing_libraries": 0, "missing_sources": 0, "settled": 0 },
  "totals": { "high": { "declarations": 3, "lines": 30 }, "medium": { "declarations": 5, "lines": 42 }, "low": { "declarations": 0, "lines": 0 } },
  "rows_total": 8, "next_cursor": "1.591cfe3b", "doubts_total": 1,
  "gate": null,
  "patch": { "path": "dead.patch", "removed_path": "dead.patch.json", "apply_cmd": "git -C …/project -c core.autocrlf=false apply --whitespace=nowarn …/dead.patch", "declarations": 3, "files_changed": 1, "files_deleted": 1, "lines_removed": 34, … },
  "verification": null, "about": null,
  "rows": [
    {
      "id": "dead_code:32393e9c", "kind": "struct", "name": "HourStrip", "also_called": [], "state": "unused", "confidence": "high", "by_name": false, "clear": true,
      "places": [ { "path": "App/Weather/HourStrip.swift", "line": 3, "end_line": 17 } ], "places_total": 1, "declared_line": 4, …, "lines": 15,
      "reason": "Nothing refers to it", "check": null, "waits_for": null, …, "in_patch": true, "cause": null, "owner": "@weather"
    }
  ],
  "doubts": [ { "id": "doubt:1f16cc5e", "kind": "method_lookup", "path": "App/Legacy/Router.swift", "line": 6, "text": "perform(Selector(name))", "touches": 2, "alone": 2 } ]
}
```

| Member | Meaning |
| :--- | :--- |
| `root_path` | PROJECT as it was given |
| `complete` | Whether nothing is known to be missing that could use code here. If not, `doubts` or `warnings` say what |
| `warnings[]` | `code` and `message`, all of them, in the order in which they came up |
| `inputs{}` | `sdk?`, `read_files` (with declarations), `skipped_files` (not understood, so all in them counts as used), `foreign_files` (code of others, searched for names), `missing_libraries`, `missing_sources`, `settled` (doubts with an answer) |
| `totals{}` | As in `summary`, whatever the filters are |
| `rows_total` | Entries that the filters leave, on all pages. With `--about`, declarations of that name |
| `next_cursor?` | With `--doubts`, the pages are of `doubts` |
| `doubts_total` | Doubts that hold back something that the filters leave. Without a filter, all |
| `gate{}?`, `patch{}?`, `verification{}?`, `about[]?` | `null` when nobody asked |
| `rows[]` | One page. Empty with `--doubts` and `--about` |
| `doubts[]` | The first 10. One page with `--doubts`, and none with `--about` |

With `--baseline`, `rows_total`, `doubts_total` and both lists are about what is new alone. So is what `--patch` takes out.

### `rows[]`

The most certain come first, then those that are `clear`, then the longest.

| Member | Meaning |
| :--- | :--- |
| `id`, `kind` | The kind is `class`, `struct`, `enum`, `actor`, `protocol`, `type_alias`, `function`, `method`, `property`, `variable` (a `static` one of C), `interface_file` or `source_file` |
| `name`, `also_called[]` | `LegacyBanner.refresh(animated:)`, `-[LGBanner show:]` or a path, and its names in the other language or at run time |
| `state` | `unused`, `tests_only`, `preview_only`, or `not_compiled` for a file that no target compiles |
| `confidence` | `high`, `medium` or `low` |
| `by_name` | Whether the running app can find it, or something that goes with it, by a name. Then it is never `high` |
| `clear` | Whether the project gives no reason to keep it, without any answer to a doubt |
| `places[]`, `places_total` | `path`, `line` and `end_line` of all that goes. The first one has the body |
| `declared_line` | Where the first place says the name. Comments and attributes can begin above it |
| `previews[]`, `previews_total` | Places of Xcode previews that go along |
| `lines` | Of all places, without previews |
| `reason`, `check?` | Why it is dead, and what to find out before it can go. `null` when it is `high` |
| `waits_for?` | `check` in a word. `null` when it is `high`, or when somebody has agreed |
| `doubts[]`, `doubts_total` | Ids of the places to look at |
| `needs[]`, `needs_total` | `id` and `name` of the entries that have to go with it |
| `removable` | Whether a patch can take it out. If not, `left_out` says why when a patch names it |
| `settled_by[]`, `settled_by_total` | Ids of the doubts whose answers it rests on |
| `agreed?` | Why somebody agreed that it may go. Empty when the list gives no reason |
| `in_patch` | Whether the patch of this run takes it out |
| `cause?` | With `--baseline`: `added`, `unused_since` or `kept_before` |
| `owner?` | That of the first of `places` that has one |

| `waits_for` | What is open |
| :--- | :--- |
| `name` | Its name can come from a server, a saved file or a library. Nothing in the project says it |
| `later` | Somebody could keep it for later: no target compiles it, or a preview shows it |
| `build` | A build without it has the answer |
| `doubts` | What the places in `doubts` ask for |
| `missing` | Something is not here that could use it |
| `reading` | Somebody has to read what `check` names: a comment, a document, or code that can mean something else |
| `tests` | Tests refer to it, and have to go first |
| `needs` | An entry in `needs` is not certain |
| `answers` | Nothing, if you trust the answers in `settled_by` |

### `doubts[]`

The one that touches the most comes first. Each has `id`, `kind`, `path`, `line` (0 when there is none), `text` (the line, or how it is known that something is missing), `touches` (how many entries it holds back) and `alone` (how many of these nothing else holds back).

| `kind` | What stands there |
| :--- | :--- |
| `class_lookup`, `method_lookup`, `key_lookup`, `interface_lookup`, `symbol_lookup` | A class, a method, a value, an interface file or a function of C is looked up by a name that the code does not show |
| `text_lookup` | The same for a text and its key. It holds back code that only lists keys for a tool which collects them |
| `name_pattern` | Code, a script or a template puts a name together |
| `missing_source`, `missing_library` | A source, a file with settings, or the code of a library, is not here. When nobody knows its file, `path` is a name that it has to have. `complete` is `false`, even when it touches 0 entries, as a file with settings does |

### `gate`, `patch`, `verification` and `about`

`gate`, with `--baseline`. What was dead before is known again under another name or in another file, and what tests refer to is never new.

| Member | Meaning |
| :--- | :--- |
| `baseline_path` | As given to `--baseline` |
| `level` | What counts has this confidence or a higher one: that of `--fail-on-new`, else of `--confidence`, else `high`, or `low` with `--waits-for` |
| `failed` | Whether `--fail-on-new` was given and something counts. The exit code is 1 then |
| `new[]`, `new_total` | What counts among what the filters leave: `id`, `name`, `cause`, `place{}?` |
| `less_certain[]`, `less_certain_total` | What is new as well, and less certain, whatever `--confidence` says |
| `new_doubts[]`, `new_doubts_total` | Ids of all doubts that the baseline does not have |

`patch`, with `--patch`:

| Member | Meaning |
| :--- | :--- |
| `path`, `removed_path` | The patch, and [the list beside it](#the-list-beside-a-patch) |
| `apply_cmd` | Ready for a shell, from any folder |
| `declarations` | Entries that go. With 0, the patch is an empty file |
| `files_changed`, `files_deleted` | A file is in one of the two. Xcode projects count |
| `lines_removed` | Blank lines, imports and lines of Xcode projects count |
| `left_out[]`, `left_out_total` | `id` and `reason` of what was asked for and stays |
| `along[]`, `along_total` | `id` and `reason` of what goes unasked: a `static` thing of C that only removed code used, or a preview, by the id of what it shows |
| `emptied[]`, `emptied_total` | `path` and `reason` of files that stay with nothing declared in them |

`verification`, with `--verify`:

| Member | Meaning |
| :--- | :--- |
| `passed` | Whether there are no `unpatched_files` and no `leftovers`. If not, the exit code is 1 |
| `names_checked` | How many names it looked for |
| `unpatched_files[]`, `unpatched_files_total` | Files that the patch has not reached: unchanged, or not deleted |
| `other_files[]`, `other_files_total` | Files that somebody has changed or deleted since. No failure |
| `leftovers[]`, `leftovers_total` | `name`, `path` and `line` of names that are still there. In a built app, the path begins with `--artifact`, and the line is 0 |
| `unseen_names[]`, `unseen_names_total` | Names about which the built app says nothing. No failure |

`about[]`, with `--about`, has one answer for each declaration that the name can mean. It is empty when the name is nowhere in the code.

| Member | Meaning |
| :--- | :--- |
| `name`, `also_called[]`, `kind` | As in `rows[]`. The kind can also be `other`: the code says the name, and nothing that is followed here declares it |
| `places[]`, `places_total` | Where it is declared |
| `in_use?`, `because` | Whether something uses it, and why. `null` for `other` |
| `used_by[]`, `used_by_total` | `path`, `line`, `inside` (the declaration around it) and `quoted` (whether it stands in a text, such as a string or an interface file). Of something dead, only other dead code. Never tests |
| `id?`, `confidence?`, `check?` | Those of the entry that it belongs to |

## The list beside a patch

`--patch PATH` also writes `PATH.json`. `--verify` reads it, and it tells which entry an error of the compiler is about.

```js
// dead.patch.json
{
  "schema_version": "1.0", "tool_version": "0.2.0", "folder": "", "projects": ["Nimbus.xcodeproj/project.pbxproj"],
  "names": ["HourDot", "HourStrip", "oldBadge"], "shared_names": [],
  "items": [ { "id": "dead_code:32393e9c", "name": "HourStrip", "kind": "struct", "confidence": "high", "places": [ { "path": "App/Weather/HourStrip.swift", "line": 3, "end_line": 17 } ], "previews": [] }, … ],
  "files": [ …, { "path": "App/Weather/HourStrip.swift", "before": "ae51aab732c06d9c1fd6e6726ae57b2f2415b2ed56b0a239d3a5facb4008d7fd", "after": null } ]
}
```

| Member | Meaning |
| :--- | :--- |
| `folder` | The project folder in its repository. Empty at the root |
| `projects[]` | Up to 5 Xcode projects and manifests. `--verify` refuses a project that has none of them |
| `names[]` | Names with more than three letters that the project does not say afterwards |
| `shared_names[]` | The ones among them that iOS or a library has too |
| `items[]` | `id`, `name`, `kind`, `confidence`, `places[]` and `previews[]` of what goes, with lines from before the patch |
| `files[]` | `path`, with the BLAKE3 of its content `before` and `after?`. `null` stands for a deleted file |

The patch is for `git apply`. It has no `index` lines, and by that the program tells it from a patch of git ([patch.blood](../core/dead/patch.blood)). `--patch` only replaces an empty file, a patch and a list of its own. Anything else at `PATH` or `PATH.json` stays, and the run ends with `E_INVALID_ARGS`. A path in the project or in the baseline is refused too, because the patch would become a part of it.

## `record`

`record` starts a build for the simulator a few times, writes down which of its functions run, and saves that as a [recording](#recordings). Its document says how that went. It is about a run and not about an input, so it is the only one that names a simulator, and it can differ from run to run.

This is the [example app](../examples/README.md), in which somebody has added a telemetry class and a `+load`:

```js
// littmann record Ferry.app --linkmap Ferry-LinkMap-normal-arm64.txt --simulator "iPhone 17" --output new.launch.json
{
  "schema_version": "1.0", "tool_version": "0.3.0", "recording_path": "new.launch.json",
  "app": { "name": "Ferry.app", "bundle_id": "com.example.ferry", "version": "2.2.0", "build": "91", "platform": "simulator" },
  "simulator": "iPhone 17", "device": "iPhone 17", "ios": "26.5", "called": "",
  "launches": [ { "before_main": 1, "launched": 24, "active": 63, "end": 63 }, … ], "same_pct": 100,
  "binaries": [ { "path": "Ferry", "functions": 104, "left_alone": 0, "named": true, "unnamed_ran": 0 } ],
  "warnings": []
}
```

| Member | Meaning |
| :--- | :--- |
| `recording_path` | Where the recording is, as `--output` has it |
| `app{}` | `name` (of the file), `bundle_id?`, `version?`, `build?`, `platform` |
| `simulator`, `device`, `ios`, `called` | Its name, its model, the version of its iOS, and what `--called` said, or an empty string |
| `launches[]` | For each launch, how many functions with a name had run `before_main`, when the app had `launched`, when it was `active`, and at the `end`. What ran without a name is only in `unnamed_ran` of its binary, since nobody knows when it ran |
| `same_pct` | How many of the functions with a name that ran in any launch ran in every one |
| `binaries[]` | `path`, `functions` (watched), `left_alone` (places among them that are data), `named` (whether a LinkMap gave its functions names), `unnamed_ran` (how many ran without one, in the launch with the most) |
| `warnings[]` | `W_LINKMAP_MISSING`, `W_RECORDING_UNEVEN`, and those about LinkMaps |

An app that was never in the simulator starts once more than `launches` has rows, because the first start does not count ([Launches](launch.md#the-simulator)).

## `launch`

`launch` says what the start of a build comes to. Without a recording that is only `before_main{}`, from the headers of its binaries.

The same app, compared with a recording from before that change:

```js
// littmann launch Ferry.app --linkmap Ferry-LinkMap-normal-arm64.txt --recording new.launch.json --since old.launch.json
{
  "schema_version": "1.0", "tool_version": "0.3.0", "app": { "name": "Ferry.app", … }, "until": "active",
  "before_main": { "initializers": 0, "load_methods": 1, "own_libraries": [], "own_libraries_total": 0, "old_fixups": [], "old_fixups_total": 0 },
  "recordings": [ { "path": "new.launch.json", "called": "", "version": "2.2.0", "build": "91", "ios": "26.5", "device": "iPhone 17", "launches": 3, "same_pct": 100, "functions": 63, "unmapped": 0, "found": 63, "found_pct": 100, "pages": 2, "pages_in_order": 1 } ],
  "unmapped": [], "unmapped_total": 0, "recording": 0,
  "totals": { "functions": 104, "ran": 63, "code_bytes": 9084, "pages_total": 2, "pages": 2, "pages_in_order": 1 },
  "phases": [ { "phase": "before_main", "functions": 1, "pages": 1 }, { "phase": "launched", "functions": 23, "pages": 1 }, { "phase": "active", "functions": 39, "pages": 0 } ],
  "binaries": [ { "path": "Ferry", "functions": 104, "ran": 63, "code_bytes": 9084, "pages_total": 2, "pages": 2, "pages_in_order": 1 } ], "binaries_total": 1,
  "modules": [ { "name": "Ferry", "binary": "Ferry", "owner": null, "ran": 60, "before_main": 1, "code_bytes": 7848, "pages": 2 }, … ], "modules_total": 2,
  "since": {
    "path": "old.launch.json", "called": "", "version": "2.1.0", "build": "88", "ios": "26.5", "device": "iPhone 17", "functions_before": 48, "functions": 63, "added": 16, "gone": 1,
    "modules": [ { "name": "Ferry", "binary": "Ferry", "owner": null, "added": 16, "code_bytes": 3616 } ], "modules_total": 1,
    "files": [ { "module": "Ferry", "binary": "Ferry", "object": "FerryApp.o", "whole_module": false, "owner": null, "added": 15 }, … ], "files_total": 2,
    "new_functions": [ { "module": "Ferry", "binary": "Ferry", "object": "FYPromoBanner.o", "name": "+[FYPromoBanner load]" }, … ], "not_compared": [], "not_compared_total": 0
  },
  "order_file": null, "follows": null, "budgets": [], "budget_violations": [], "warnings": []
}
```

| Member | Meaning |
| :--- | :--- |
| `app{}` | As in `record` |
| `until` | `launched`, `active` or `end`. `totals`, `phases`, `binaries`, `modules`, `since` and the pages of a recording count what runs until then, and all else is about the whole launch |
| `before_main{}` | What the headers say of all that iOS loads with the app: `initializers`, `load_methods`, `own_libraries[]` and `own_libraries_total` (frameworks of the app that load first), `old_fixups[]` and `old_fixups_total` (binaries whose pointers all have to be put right at the start, as the linker does it for iOS 13.3 or older, and for simulators before iOS 15) |
| `recordings[]` | For each `--recording`: `path`, `called`, the `version?` and `build?` of the app that was recorded, the `ios` and the `device` of the simulator, `launches`, `same_pct`, how many `functions` it needs, how many of these are `unmapped`, how many of all others were `found` in this build and as `found_pct`, and its `pages` and `pages_in_order`. A recording that has nothing but `unmapped` functions has a `found_pct` of 0, and then nobody knows whether it is one of this build. When the others are a tenth of it or less, they say nothing about the rest either |
| `unmapped[]`, `unmapped_total` | The functions of each recording that nobody can look up, because a LinkMap is missing, by binary: below. No row in `binaries` or `modules` has any of them, and `totals` and `phases` neither |
| `recording?` | Which of these all below is about, by its position in `recordings`: the one that reads the most pages. `null` without a recording |
| `totals{}?` | `functions` in the LinkMaps, those that `ran`, their `code_bytes`, all pages of code (`pages_total`), those that are read (`pages`), and those that would be read with an order file (`pages_in_order`). `null` without a recording |
| `phases[]` | `before_main`, `launched`, `active`, `end`: what runs, and which pages are read, for the first time in each |
| `binaries[]`, `binaries_total` | The same numbers for each binary with a LinkMap, the one with the most pages first |
| `modules[]`, `modules_total` | `name`, `binary`, `owner?`, `ran`, `before_main` (how many of these run before `main`), `code_bytes`, `pages`. Two modules can share a page |
| `since{}?` | What is new since `--since`, below. `null` without one |
| `order_file{}?` | What `--order-file` has written: `path`, `names`, `with_object` (those with their object file in front), `left_out` (functions that no line can name) |
| `follows{}?` | About `--follows`: `path`, its `names`, how many were `found` and as `found_pct`, and `binaries[]` with `binaries_total`, each that has some of them: `path`, `found`, `in_place` (how many of these are where the file puts them), `followed` (whether the linker has used the file there), those first where it has not. With fewer than ten `found`, `false` tells nobody anything, because some can have the names of others by chance. `without_linkmap` counts the binaries that iOS loads at the start and that have no LinkMap here. Names that were not found can be in these, and then nobody knows whether it has used the file there |
| `budgets[]`, `budget_violations[]` | As in `diff` |
| `warnings[]` | Below |

With several recordings, each is about one way to start the app. The order file is for all of them together.

| Member of `unmapped[]` | Meaning |
| :--- | :--- |
| `recording`, `binary` | The position in `recordings`, and the path of the binary in the app |
| `owner?` | Whose the binary is: by a rule about it, or else as the module that is called like it |
| `has_linkmap` | Whether its LinkMap is here. Then it was missing when that was recorded, and only another recording can have the names |
| `functions` | How many of its functions run until the recording ends |
| `before_main?`, `launched?`, `active?` | How many of these had run by then. `null` for functions without a name, and `before_main` also when the recording does not say where `main` begins |

What ran until a mark is `totals.ran` and the numbers of that mark in all rows about the same recording, also in those that `--top-n` has cut off. A framework that came built never has a LinkMap, so some of its functions stay in here for good.

| Member of `since{}` | Meaning |
| :--- | :--- |
| `path`, `called`, `version?`, `build?`, `ios`, `device` | The earlier recording, the build that it is of, and the simulator |
| `functions_before`, `functions` | How many functions the start needed then and needs now |
| `added`, `gone` | How many of these did not run then, and how many ran then and do not now. One that has moved to another file or framework is neither |
| `modules[]`, `modules_total` | Where the new ones are: `name`, `binary`, `owner?`, `added`, `code_bytes` |
| `files[]`, `files_total` | The object files that they are from: `module?`, `binary`, `object`, `whole_module`, `owner?`, `added`. Each is one source file, unless `whole_module` says that it is all of a module. With `--project`, `owner` is that of the source file, and otherwise that of the module. Xcode makes a single object file of a Swift package, and then only the names in `new_functions` say more |
| `new_functions[]` | The new ones themselves, in the order in which they run: `module?`, `binary`, `object`, `name` as the linker has it. `added` counts all of them |
| `not_compared[]`, `not_compared_total` | Binaries that had no LinkMap when one of the two was recorded, or both. Nobody knows what of them is new, and no number here has anything of them |

`module` is `null` for what the recording has and this build does not, or when its binary has no LinkMap here.

| Budget | Kept when | Needs |
| :--- | :--- | :--- |
| `--budget-pages N` | `totals.pages` is at most N | Recordings of which 10% at most is `unmapped`, and 90% of the rest is in this build |
| `--budget-before-main N` | At most N functions run before `main`, in any of the recordings. Those that are `unmapped` count as well, but for those without a name, since nobody knows when they ran | The same, and that they say where `main` begins |

A budget that needs what is not there is `E_INVALID_ARGS`. It never counts as kept.

## Recordings

`record --output PATH` writes one, and `launch` reads it with `--recording` and `--since`. It has names and no addresses, so it can be read beside another build.

```js
{
  "schema_version": "1.0", "tool_version": "0.3.0", "called": "", "bundle_id": "com.example.nimbus", "version": "7.4.0", "build": "4120", "ios": "26.5", "device": "iPhone 17",
  "launches": [ { "main": 94, "launched": 384, "active": 1240, "ran": [0, 1, 2, …] }, … ],
  "binaries": [ { "path": "Nimbus", "functions": 24912, "left_alone": 13, "named": true, "unnamed_ran": 0 }, … ],
  "functions": [ { "binary": 0, "object": "WeatherStore.o", "name": "_$s6Nimbus12WeatherStoreC5startyyF", "bytes": 164, "nth": 0 }, … ]
}
```

| Member | Meaning |
| :--- | :--- |
| `launches[]` | `ran` has positions in `functions`, in the order in which each ran for the first time. `main`, `launched` and `active` say how many of them had run by then |
| `binaries[]` | As in `record` |
| `functions[]` | Every function that ran in any launch: `binary` (a position in `binaries`), `object` (its object file, `Store.o` or `libKit.a(Store.o)`), `name` as the linker has it, `bytes`, and `nth`: how many with this name, object file and size lie in front of it, which is 0 for nearly all |

What it is of stands in front of the lists, so its first 4,096 bytes are enough to choose one of many (`read_label` in [recording.blood](../core/parsers/recording.blood)).

## Order files

`launch --order-file PATH` writes one for Apple's linker. Its first line says what it is, the second what it is about, and each other line has a name, with its object file in front when several functions have it:

```text
# littmann:order 1
# com.example.nimbus 7.4.0 (4120), 3 launches, 2862 functions
_main
_$s6Nimbus12WeatherStoreC5startyyF
CocoaLumberjack.o:___copy_helper_block_e8_32s
```

`--follows` reads any order file, also one that another tool has written, as the linker of Xcode 27.3 does ([Launches](launch.md#what-the-linker-does-with-an-order-file)).

## `store`

```js
// littmann store search nimbus --country us --limit 1
{
  "schema_version": "1.0", "tool_version": "0.3.0", "country": "us", "asked": "nimbus",
  "rows": [
    {
      "app_id": 6400000001, "bundle_id": "com.example.nimbus", "name": "Nimbus: Weather & Radar", "developer": "Example Weather", "version": "7.3.2", "released": "2026-12-18T16:40:00Z",
      "store_bytes": 89249310, "min_os_version": "17.0", "price": "Free", "is_free": true, "url": "https://apps.apple.com/us/app/nimbus/id6400000001"
    }
  ]
}
```

`search` asks Apple's public search and needs no account. All others but `status` need [`ipatool`](app-store.md#who-asks) and an account that is signed in. What the App Store does not say is `null`, also a version of an app that lacks one.

| Document | Members |
| :--- | :--- |
| `search` | `country`, `asked` (as it was typed) and `rows[]`, in the order of the App Store |
| `versions` | `app_id?` or `bundle_id?`, the one that was asked for, `rows_total`, `next_cursor?`, and `rows[]` of `version_id`, `version?` and `released?`, the latest first. About some versions Apple says nothing anymore, and those only have their number |
| `purchases` | `page`, `rows_total`, `next_page?` and `rows[]` as in `search`. The account knows only `app_id`, `bundle_id?`, `name`, `version?` and `is_free?` |
| `download` | `path`, `file_bytes`, `install_bytes`, and what the app in the file says about itself: `name`, `bundle_id?`, `version?`, `build?`. `version_id?` as it was asked for, `license_added` (whether the account got the app only now), and `summary_cmd`, ready for a shell |
| `status` | Apple is not asked for this, so a session that has expired only shows with the next question. `ready`, `ipatool{}?` (`path`, `version?`), `signed_in`, and `next_step?`, a sentence for a person. `ipatool` is `null` when there is none, or only one that is too old. Nobody asks that one whether somebody is signed in, so `signed_in` is `false` then. It never says whose account it is |

| Member of a row | Meaning |
| :--- | :--- |
| `app_id`, `url?` | The number in the address of the app, and that address |
| `version?`, `released?` | The version that people get now, and when it came out |
| `store_bytes?` | The size that the App Store shows. It is of a variant for one device, and not of a build ([sizes](https://littmann.dev/docs/sizes/#store)) |
| `price?`, `is_free?` | As that App Store writes it |

`download` never replaces a file. In a folder, a second one gets a number.

### As tools

`littmann mcp` hands these documents to agents, one for each call of a tool, over the [Model Context Protocol](https://modelcontextprotocol.io/). Its tools are `summary`, `query`, `diff`, `dead_code`, `launch`, `record`, `store_search`, `store_status`, `store_versions`, `store_download` and `guide`, and their arguments are the options of the commands with `_` for `-`. An error is the document below, with `isError`. Unlike the exit code 1 of a command, a broken budget is no error of the tool: the report says it. A new tool or argument can come at any time, and the others stay as they are.

## Markdown and notes for GitHub

`--format markdown` is a page for people. It leaves some members out, and that of `summary` has neither `capabilities` nor `dead_code`. Its layout is no contract. A word with a name after an `@` stands in code there (`prose` in [render.blood](../apps/cli/render.blood)), because GitHub sends a message to whoever has that name when the page becomes a comment. `dead-code --format github` prints notes for a job, and then a sentence with the result ([github.blood](../apps/cli/github.blood)):

```text
::warning file=App/Weather/HourStrip.swift,line=4,title=Dead code::Nothing uses HourStrip. Take it out, or write // littmann:keep and why above it
…
8 declarations that nothing uses
```

A note is an `::error` when a gate or a verification fails, and a `::notice` when it is only worth knowing. Paths begin at the root of the repository. GitHub takes ten notes of a level, so the last of ten names what has no room.

## Snapshots

`summary --save-snapshot PATH` writes the whole analysis to `PATH`. With a LinkMap, the symbols go to `PATH.symbols`.

### The JSON file

```js
// head.json
{"schema_version":"1.0","tool_version":"0.2.0","symbols":{"file":"head.json.symbols","blake3_hex":"dc2c0aa9cfb907be90327af01701bd96051aae42c49fee97baf0102ff393fe8f","rows":1620},"mode":"combined","artifact":{…},"project":{…},"capabilities":{…},"min_dup_bytes":1024,"files":[…],…,"dead_code":{…}}
```

| Member | Meaning |
| :--- | :--- |
| `symbols{}?` | `file` (a name without a folder), `blake3_hex` and `rows` of the symbol file. `null` without one |
| `mode`, `artifact{}?`, `project{}?`, `capabilities{}` | As in `summary`, with nothing cut |
| `min_dup_bytes` | Copies of smaller files were not looked for |
| `files[]` | Rows of `file`, by path |
| `binaries[]` | Rows of `macho` without `install_bytes` |
| `duplicates[]` | `blake3_hex`, `unit_install_bytes`, `paths[]`, `owner?` |
| `modules[]`, `assets[]` | Rows of these kinds, largest first |
| `packages[]` | `identity`, `location` and `version?` of each pin in `Package.resolved` |
| `owners[]` | Rows of `owner` without `share_pct` |
| `findings[]`, `warnings[]` | Rows of `finding`, and all warnings |
| `dead_code{}?` | `sdk?`, `read_files`, `skipped_files`, `foreign_files`, `all[]` (rows of `dead_code`), `doubts[]` |

### The symbol file

Every LinkMap that matched a binary has its live symbols in here, one LinkMap after the other ([symbols.blood](../core/parsers/symbols.blood)). All numbers are unsigned and little-endian. There are `n` symbols, `d` bytes of directory and `m` bytes of names.

| Offset | Bytes | Content |
| :--- | :--- | :--- |
| 0 | 8 | `ipasyms` and the version of the layout, the byte 1 |
| 8 | 8 | `n` |
| 16 | 8 | `d` |
| 24 | 8 | `m` |
| 32 | `8n` | Address of each symbol |
| `32 + 8n` | `8n` | Its size |
| `32 + 16n` | `8n` | Where its name begins, counted from the first name |
| `32 + 24n` | `4n` | Its object file, as an index into `objects` |
| `32 + 28n` | `4n` | Its section, as an index into `sections`, or `0xffffffff` for none |
| `32 + 32n` | `4n` | Length of its name |
| `32 + 36n` | `d` | The directory, as JSON |
| `32 + 36n + d` | `m` | The names as the linker wrote them, with nothing between them |

The directory has `binaries[]` (paths in the app, one for each LinkMap), `sections[]` (`name`, and `in_file`, whether it takes room in the file) and `objects[]` (`path`, `module`, `binary` as an index, `owner?`). A symbol without a section, or in one that takes no room, has an `install_bytes` of 0.

`head.json.symbols` begins like this, for 1,620 symbols, 2,101 bytes of directory and 69,459 bytes of names:

```text
69 70 61 73 79 6d 73 01  54 06 00 00 00 00 00 00
35 08 00 00 00 00 00 00  53 0f 01 00 00 00 00 00
```

[tests/harness/symbols.blood](../tests/harness/symbols.blood) writes the same layout without any code of the program, and [a test](../core/engine/snapshot_tests.blood) compares the two.

### Writing and reading

- A file at `PATH` is replaced when it is empty or a snapshot as the program writes it, which its first three members tell, and one at `PATH.symbols` when it is empty or begins with `ipasyms`. Any other stays, also a report of the program, and the run ends with `E_INVALID_ARGS` before the analysis begins.
- Both files are written aside and then moved into place, the JSON first. When the program ends between the two moves, the digest shows that they do not belong together.
- When the new snapshot has no symbols, the old `PATH.symbols` is deleted.
- Only `query --kind symbol` reads the symbols. It looks beside the snapshot for the name in `symbols.file`, and then for `PATH.symbols`, so both can be renamed together.
- It compares the BLAKE3 of that file with `blake3_hex`, the header with its length, and every number in a row with what it points into. A mismatch is `E_SNAPSHOT_SCHEMA_MISMATCH`.

## Errors

A run that fails prints this in place of its document. stderr says the same as `littmann: error[CODE]: message`, or shows the usage when the command line could not be parsed.

```js
// littmann summary Gone.ipa
{"schema_version":"1.0","tool_version":"0.2.0","error":{"code":"E_FILE_NOT_FOUND","exit_code":2,"message":"artifact not found: Gone.ipa"}}
```

`exit_code` is that of the process. Without an error it is 0.

| Code | Exit code | When |
| :--- | :--- | :--- |
| `E_INVALID_ARGS` | 2 | Options or inputs that do not fit, such as a file for `--project`. An output path that is taken or has no folder. A question or a budget for which the snapshot has no data. A name for `--only`, `--also`, `--keep` or `--settle` that the project does not declare. A baseline that cannot be compared with the project. An `.xcarchive` with several apps. For `record`, a build that cannot be recorded, or no simulator that could be meant |
| `E_FILE_NOT_FOUND` | 2 | An input does not exist or cannot be read. A file for `--linkmap`, `--resolved`, `--owners`, `--decisions`, `--recording`, `--since` or `--follows` has another content, or in `dead-code` a list of decisions in the project is broken. An `.xcarchive` has no app |
| `E_ZIP_CORRUPT` | 2 | The `.ipa` is damaged, exceeds a limit, or does not have exactly one `Payload/*.app` |
| `E_SNAPSHOT_SCHEMA_MISMATCH` | 2 | The file is no snapshot, or this version cannot read it, or its symbol file is damaged or of another one |
| `E_BUDGET_EXCEEDED` | 1 | `diff` or `launch` broke a budget. Only stderr has this code |
| `E_ASSETUTIL_STRICT_FAIL` | 3 | With `--strict-assets`: `assetutil` is missing, failed or took too long |
| `E_STORE_TOOL` | 4 | `ipatool` is not on this Mac, or is too old |
| `E_STORE_SIGN_IN` | 4 | No Apple Account is signed in, Apple wants that once more, or macOS keeps the keychain shut |
| `E_STORE_LICENSE` | 4 | The account does not have the app. A free one comes with `--purchase` |
| `E_STORE_NO_APP` | 4 | The App Store of the account does not have the app |
| `E_STORE_FAILED` | 4 | The App Store cannot be reached, took too long, said something else, did not give a free app to the account in spite of `--purchase`, or has new terms that `ipatool` could not accept. Or another `ipatool` was still at work after a minute |
| `E_LAUNCH_FAILED` | 5 | `record`: the app could not be started, it ended too early, or it was not active in time (`--wait`). Or it was built again meanwhile, or somebody has put another build of it into the simulator, or that went off. Or Xcode or the simulator did not do what they were asked for |
| `E_INTERNAL` | 70 | The program failed, or could not write its output or a file that was asked for |

After exit code 1, stdout has the usual document, and `budget_violations`, `gate.failed` or `verification.passed` says why.

With `--format markdown`, an error leaves stdout empty. Only `dead-code`, `record` and `launch` print a sentence, since their pages go into the summary of a job, where an empty one would look like good news. With `--format github`, it is a note.

## Warnings

A warning never changes the exit code. [findings.blood](../core/ir/findings.blood) defines the codes.

| Code | What it means | What the report lacks |
| :--- | :--- | :--- |
| `W_ASSETUTIL_FAILED`, `W_ASSETUTIL_TIMEOUT` | `assetutil` is missing, failed, or took too long for a catalog | The assets of that catalog, and findings about them. Its size is right |
| `W_BUILD_SETTING_UNRESOLVED` | Only a build knows the value of a setting | A finding about it for these targets |
| `W_COMPANION_SKIPPED` | A `Package.resolved`, owners file or list of decisions in the project cannot be read. In `launch`, only an owners file | Its versions or owners, or all of `dead_code` |
| `W_DECISION_GONE` | Only in `dead-code`: a decision is about something that is gone, in use, or not one entry alone | What it would have done |
| `W_DIFF_CAPABILITY_MISMATCH` | Only in `diff`: the two sides cannot be compared in something | What the message names |
| `W_FAIRPLAY_ENCRYPTED` | The code is encrypted, and hardly compresses | Nothing. `download_bytes` is high |
| `W_INFO_PLIST_UNREADABLE` | The app has no `Info.plist` that parses | `bundle_id`, `version`, `build`, `min_os_version` |
| `W_LINKMAP_ARCH_MISMATCH`, `W_LINKMAP_UNMATCHED` | A LinkMap is for another architecture, or of another build, of no binary in the app, or of one that has a LinkMap already. Beside others, one of an object file is left out without a word: Xcode writes it when it makes a single one of a package | Its modules and symbols |
| `W_LINKMAP_MALFORMED` | Some lines of a LinkMap cannot be read | The symbols on them |
| `W_LINKMAP_MISSING` | Only in `record` and `launch`: something ran in binaries that have no LinkMap here, or had none when that was recorded. Or one is loaded at the start and has none, and no recording says whether anything runs in it | Its modules and its pages. How much ran is in `unmapped`, and for `record` in `unnamed_ran`. No budget can be judged when that is more than 10% |
| `W_MACHO_MALFORMED` | A binary has a damaged header, or the main executable is no Mach-O file | That binary, and findings about it |
| `W_ORDER_NOT_FOLLOWED` | Only in `launch`: the linker has not used the order file for a binary that has ten functions of it or more | Nothing. The order is not there |
| `W_OUTSIDE_PAYLOAD` | The `.ipa` has files beside the app | These files, in every size |
| `W_PBXPROJ_PARSE_PARTIAL` | An Xcode project or a `Package.swift` cannot be read, or not all of it. A project in the format that is new in Xcode 27 (`project.xcproj`) cannot be read yet | Certainty. Nothing unused is `high` |
| `W_PROJECT_APP_UNKNOWN` | The project makes several apps, and the opened one is not among them | A limit to that app. Findings are about all of them |
| `W_PROJECT_DYNAMIC_REFS` | Code asks for resources by a variable, or builds names that fit some | Certainty about these resources |
| `W_PROJECT_LIBRARIES_MISSING` | The code of libraries that the app uses is not here. Each of them can ask for a file or an image of the app by its name | Certainty. No unused image and no unused file is `high`. `--packages` names a folder that has them |
| `W_PROJECT_PARTIAL` | A part of the app, or a source that its code needs, is not in the folder, nothing there says what the app is made of, or something in it cannot be read. In `dead-code`, also what a comparison does not see. In `launch`, only that no Xcode project there says what a module is made of | Certainty. No unused file is `high`. When something cannot be read, or nothing says what the app is made of, no code is either. When a part is elsewhere, that holds only for code that it could use. In `launch`, whose the code is |
| `W_RECORDING_OTHER_BUILD` | Only in `launch`: less than 90% of what can be looked up of a recording is in this build, and that is more than a tenth of it. A LinkMap that is missing is no reason for it | What it says is about another build. No budget can be judged with it |
| `W_RECORDING_OTHER_APP` | Only in `launch`: the recording of `--since` has another `bundle_id`, and more than half of what ran in it does not run now. A beta with an id of its own runs the same code, so the id alone says nothing | Nothing. But what is new or gone can be so for that reason alone |
| `W_RECORDING_OTHER_SYSTEM` | Only in `launch`: the recording of `--since` was made with another iOS, by its first number, or only one of the two with an iPad. Nothing is said when one of them has no `device` | Nothing. But what is new or gone can be so for that reason alone |
| `W_RECORDING_OTHER_VERSION` | Only in `launch`: a recording is of another version than the app, and enough of it is in this build all the same. `7.4` and `7.4.0` are one version, and the number of the build does not count. `0`, `0.0` and `1.0 (1)` are versions that nobody has set, as in a project whose numbers only a job in CI knows, and are never another one | What is new in this version at the start, or left it. Budgets are held |
| `W_RECORDING_UNEVEN` | The launches of a recording differ in more than 10% of their functions. In `launch`, also those of the one for `--since` | Nothing. But another recording could say something else, and something can be new or gone by chance |

## Files that people write

### Owners

`--owners PATH` names one. Otherwise the first of these counts that is in the project folder and can be read, and none above it: `.littmann-owners.json`, `.github/CODEOWNERS`, `CODEOWNERS`, `docs/CODEOWNERS`. A folder that is read along can have one for its own files ([owners.blood](../core/engine/owners.blood)). A name that ends in `.json` means rules like these, and any other `CODEOWNERS`:

```json
{ "rules": [
    { "path": "Features/Home", "owner": "@team-home" },
    { "module": "Media*", "owner": "@team-media" },
    { "bundle": "PlugIns/Widget.appex", "owner": "@team-widgets" }
] }
```

- A rule has an `owner` and exactly one of `path` (files of the project), `module` (by name) and `bundle` (files of the app).
- Among rules of one kind, the last that matches decides. `bundle` and `path` go before `module`, wherever they stand. In `CODEOWNERS`, the first owner on a line stands for all, and a line without one takes ownership away.
- Of a module, the rule about its name goes first, and then whose its sources are: the one owner of all of them that have one. Those of another app of the project that makes a module of the same name, as for the Mac, do not count. In `launch`, which looks for a file in the project only with `--project PATH`, a rule about the binary that it is in comes after that.
- Patterns are those of `.gitignore`, but for a `!` in front, which changes nothing here, and case-sensitive on every disk ([glob.blood](../core/parsers/glob.blood)). `docs/*` stops at the files directly in `docs`. Only a pattern that begins with `../` matches what lies outside of the project.

### Decisions about dead code

`.littmann-dead-code.json` has what people found out. Every one in the project and above it counts, up to the root of the repository, but none in a submodule. `--decisions PATH` takes the place of all. `--settle` and `--keep` say the same for one run.

```json
{
  "settled": [ { "doubt": "doubt:1f16cc5e", "names": ["openStormArchive"], "because": "The start page has only this one" } ],
  "keep": [ { "name": "HourStrip", "because": "It comes back in spring" } ],
  "agreed": [ { "name": "NBPromoBanner", "because": "The server has not sent it since 7.1" } ]
}
```

| List | What it says |
| :--- | :--- |
| `settled` | The place with the id `doubt` can ask for these `names`, with `*` for any letters. An empty list says that it asks for none |
| `keep` | `name` stays, with everything around it, in it and used by it |
| `agreed` | `name` may go, and `--take-agreed` takes it out |

A list and a `because` can be missing. Any other member is refused, because a slip such as `kept` would protect nothing. A file that cannot be read stops `dead-code`, and `summary` goes on without `dead_code`. When there is a slip in it, the message of `dead-code` says near which line.

A name can be an id, or be written as the list has it, without its type, without its labels, with the module in front, or as the other language says it. A file goes by the end of its path. `settled` and `keep` mean everything of that name, and `agreed` has to mean one entry. No decision makes anything `high`.

### Comments and settings that keep code

| What | What it keeps |
| :--- | :--- |
| `// littmann:keep` above a declaration, or after it on the same line | That declaration, as `keep` would |
| `// littmann:keep` above the imports, or `// littmann:keep:all` anywhere | The whole file |
| Either of them anywhere in a file that no target compiles | That file |
| `// periphery:ignore`, `// periphery:ignore:all` | The same, but above the imports only the second one keeps the file |
| `// swiftlint:disable:next unused_declaration`, or with `this`, `previous` or neither | The declarations that SwiftLint would pass over |
| `retain_files`, `report_exclude` and `index_exclude` in a `.periphery.yml` | The sources that these patterns match, seen from the folder of that file |

### Its own files in a project

A snapshot names every asset, and a scan must not take that for a use. So it skips what the program wrote or was told, wherever that lies ([own.blood](../core/parsers/own.blood)): JSON with `schema_version` and `tool_version` in its first 256 bytes, which recordings have too, order files that begin with `# littmann:order `, symbol files, its patches and Markdown pages, the two lists above, the program itself, and copies of the scripts of its skill.

## Limits

| Input | Limit | Beyond it |
| :--- | :--- | :--- |
| `.ipa` | 500,000 entries, and 256 MB for their directory | `E_ZIP_CORRUPT` |
| App | 500,000 files and 8 GB, unpacked | `E_ZIP_CORRUPT` for an `.ipa`, `E_INVALID_ARGS` for a folder |
| `Info.plist` | 4 MB | `W_INFO_PLIST_UNREADABLE` |
| Load commands of a slice | 8 MB | `W_MACHO_MALFORMED` |
| Asset catalog | 15 seconds in `assetutil` | `W_ASSETUTIL_TIMEOUT` |
| LinkMap | 4,000,000 object files | `E_FILE_NOT_FOUND` |
| Recording | 256 MB, 100 launches, 4,000,000 functions, 10,000 binaries | `E_FILE_NOT_FOUND` |
| Order file for `--follows` | 64 MB | `E_FILE_NOT_FOUND` |
| An app that is recorded | 60 seconds until it is active, or `--wait`, and 10 minutes for its simulator to start | `E_LAUNCH_FAILED` |
| Options of `record` | 1 to 20 launches, 1 to 60 seconds, 5 to 600 for `--wait`, and 60 bytes for `--called` | `E_INVALID_ARGS` |
| Project, with what is read along | 1,000,000 files and folders | `W_PROJECT_PARTIAL` |
| File that is searched for names | 256 MB | `W_PROJECT_PARTIAL` |
| Texts within texts in such a file, as in a page that is a text of code, and tags within tags of a script | 1,000,000 steps, and 64 more for each byte of the file | It counts as a lookup by variable in `W_PROJECT_DYNAMIC_REFS`, and no unused image or file is `high` |
| `.gitignore` | 1 MB | `W_PROJECT_PARTIAL` |
| `project.pbxproj`, `Package.swift` | 64 MB, 16 MB | `W_PBXPROJ_PARSE_PARTIAL` |
| `.xcconfig` | 1 MB, 256 files, and 15 includes deep | `W_BUILD_SETTING_UNRESOLVED`. What is set before that place is unknown |
| `Package.resolved`, owners file or list of decisions in the project | 16 MB | As when it is broken |
| An answer of the App Store | 32 MB, and 30 seconds for the search, 10 minutes for a question to `ipatool`, 2 hours for a download | `E_STORE_FAILED` |

`Package.resolved` is read in versions 1 to 3. [Dead code](dead-code.md#limits-against-hostile-input) has the limits of its scan.

| Output | Limit |
| :--- | :--- |
| `summary`, `diff` | 10 rows, or `--top-n`, with 3 paths of each kind. `summary` with 10 or fewer: 16,384 bytes |
| `launch` | 10 rows, or `--top-n`, in each list but `recordings`, `phases` and `budgets`. `since.new_functions` has 1,000 at most |
| `query`, `dead-code` | 25 rows, or 1 to 200 with `--limit`. `query` repeats 10 warnings |
| `summary` and `remediation` of a finding, `message` of a warning | 160 bytes. Some messages of `dead-code` are longer |
| Values of `artifact`, and names in `top_owners` | 256 bytes |
| A row of `dead-code` | 3 of `places`, `previews`, `also_called`, `doubts`, `needs` and `settled_by`. 256 bytes for a name, 160 for `reason`, `check` and `agreed` |
| `doubts` of `dead-code` | 10, or `--limit` with `--doubts`. 120 bytes for `text` |
| `about` | 25 answers with 5 `places` and 5 of `used_by` |
| `store search`, `versions`, `purchases` | 10 rows, 5 and 25, or up to 200, 25 and 100 with `--limit` |
| Each list of `gate` and `verification` | 50 |
| `left_out`, `along`, `emptied` | 20 |

A text that was cut ends in `...`. In the names, sentences and doubts of `dead-code`, letters that nobody sees or that turn the direction of a line become `?`, and a text that a build server could take as a command (`##[group]`) gets a space. `places`, `about`, `verification`, snapshots and the list beside a patch are exact.
