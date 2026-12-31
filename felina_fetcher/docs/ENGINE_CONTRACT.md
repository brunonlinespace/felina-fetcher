# Lindo Engine API 3 — Felina Fetcher 0.3.0

## 0.3.0 standard repository layout and management

New repositories expose exactly entry.py, engine.json, README.md, LICENSE and engine/. The implementation directory contains __init__.py, requirements.txt, ENGINE_MANIFEST.sha256, assets, documentation and modules. Manifest paths remain relative to the repository root; exclude the manifest itself. The metadata logo path is root-relative (for example engine/assets/logo.png), documentation is README.md, and logical module/function targets remain unchanged. The host maps the physical engine/ implementation to the same felina_fetcher.engines.<package> namespace; entry.py at root retains package-relative imports. The public descriptor API 3 and schema 2 are unchanged. Legacy flat packages are still accepted. Engine Manager is the sole graphical installation/removal interface; Ctrl+Shift+E opens it. Ctrl+Shift+I is no longer reserved by the host. Both stores are displayed separately. Close all other instances before removing an engine; registered packages are removed only after the local workspace shutdown barrier. Invalid packages require manual inspection.

## 0.2.9 repository ZIP installation

The host normalizes repository archive wrappers in private staging using the declared canonical package name; the engine API, metadata schema and installed-directory integrity rules are unchanged. See the distribution section below. No individually registered engines or release assets are required.

## 0.2.8 host presentation and documentation

API 3 public descriptors, schema 2 fields, payload verification, engine dependency sets and workers are unchanged. Help contributes host/common actions first, then grouped host identity commands, active engine identity commands and engine-specific Help. View leads with the selector. Reserve Ctrl+Shift+E for Engine Manager and Ctrl+Shift+I for Install Engine; engine descriptors should not use them. Sbooqydoo 0.2.1 declares Ctrl+Alt+E for Extract / Export Results. No other engine shortcuts were reassigned. The active engine README is the package-local public README, and the corresponding 0.2.8 engine releases declare the canonical brunonlinespace repository path.

## 0.2.7 host presentation

The API 3 descriptors, schema 2 fields, payload integrity rules, processing contracts and worker dispatch are unchanged. Selector placement, labels/logos, engine cycling, About, shortcut catalogue, title bar and paired Help commands are host responsibilities. Engine documentation remains the validated package-local path. Public repository and Issues links are derived from the validated engine ID under `https://github.com/brunonlinespace/`; the repository field must use that canonical namespace for new packages. The exact previously issued API 3 manifests still identify the same ID under the former pythoine namespace; those unmodified packages are accepted, without mutating their metadata or processing identities. No earlier API is accepted.

## 0.2.6 native menu ownership

The host's permanent menu projections own all exported QAction and QMenu identities. Private controller actions remain operational state holders; their logical shortcuts are projected to the host's active proxy, which owns real shortcut registration. On switching, callbacks are rebound, inactive entries hidden/disabled and shortcut registrations cleared. Common actions/submenus are reused by semantic key; no private QAction is inserted into the native menu tree. Engine descriptors and controller callbacks are unchanged. Do not insert private menus into the host menu bar. SQLite and XML collection anchors extend the shared runtime for Librina without adding a third-party package.

## API 3: framework-owned presentation

API 3 is the sole supported contract from Felina Fetcher 0.2.5. API 3 uses schema 2 with `api_version: 3` and a package-local zero-argument `entry_point` returning a `WorkspaceSpec`. Discovery still imports no package. The host, not the engine, constructs and owns the QWidget hierarchy. Controllers are trusted plain Python classes, not QWidget subclasses; framework-owned methods cannot be overridden. This is a presentation boundary, not a security sandbox.

The public descriptors are imported from `felina_fetcher.engine_api`: `WorkspaceSpec`, `SourceSpec`, `ConfigurationSpec`, `FieldSpec`, `ReviewSpec`, `PreviewSpec`, `ActionSpec`, `ActionGroupSpec`, `MenuSpec`, `StatusSpec`. The implementation and exact constructor signatures are in `core/workspace_spec.py`; see Qrawlina 0.4.1, Youlina 0.3.4, Sbooqydoo 0.2.0 Syndina 0.0.6 and Librina 0.0.5 entry.py for production declarations and QA test-workspace-api3.py for an unrelated synthetic fixture.

- SOURCE: labeled text/URL input, optional normalization/drop/submit callback and optional browse action.
- CONFIGURATION: declarative text, check, integer, choice, editable integer-choice and action fields; common destination and log controls.
- REVIEW: stable page keys, read-only log, sortable tree/table with optional search and resizable read-only preview; selection callback can provide preview content. Reordering and default page are host-managed.
- PROGRESS: the host creates the progress strip and text-only primary start/stop button; controllers update progress and call the common button-state method.
- Menus: file/operation declarations reference named ActionSpec callbacks; View, Help, Exit, layout and keyboard-shortcut display are generated by the host. Layout order is Top (Ctrl+1), Right Sidebar (Ctrl+2), Bottom (Ctrl+3), Left Sidebar (Ctrl+4).
- Status: host constructs labels from StatusSpec; the controller updates their text.
- Lifecycle: optional initialize_controller(host), restore_operational_settings(), save_operational_settings(), on_workspace_shown(), operation_active(), begin_shutdown(), shutdown_ready(), finalize_shutdown(), finish_after_event_loop(), discard_failed_initialization(). Widget references have the declared stable names. Controller methods retain operation-specific result insertion, state transitions and specialized dialogs.
- Presentation preferences: workspace/layout_mode, sidebar_width, visibility in host settings. Review order/default keyed by engine ID. Inactive controllers cannot overwrite the shared layout. Engine-specific operational settings remain separate.

API 3 in 0.2.2 supports the original declarations without modification and adds reusable typed choices, bound action arguments, exclusive action groups, and Help entries. 0.2.3 and 0.2.4 extend these declarations additively; existing descriptors need no edits.
- For a choice field, `choices` may contain plain string labels or `(label, value)` pairs, including boolean values. `change_callback` is connected only after all workspace widgets exist.
- `workspace.set_choice_items(combo, choices, selected)` repopulates with signals blocked; `workspace.set_choice_value(combo, value)` selects by data. Controllers decide permissible values and enablement; the framework constructs all controls.
- `ActionSpec.arguments` provides bound semantic arguments to the controller callback rather than the Qt checked flag. `ActionGroupSpec(key, members)` declares exclusive checkable actions as (semantic value, action key) pairs and the host exposes a mapping at key. Menu declarations refer to action keys.
- Optional `WorkspaceSpec.help_entries` adds engine-specific Help operations. `SourceSpec.normalize_dialog=False` preserves deferred URL validation for engines that historically validate on start while retaining drag normalization in the primary source field.
- API 3 controller guard disregards Python-generated class metadata such as `__firstlineno__` and `__static_attributes__`, not actual framework methods. Both Python 3.12 and 3.13 headless regression cases are provided.
- Shared tables select whole rows for selection-driven preview callbacks.
- 0.2.3: SourceSpec.additional_actions adds named browse/import actions; status_key declares an optional source status label; change_callback is connected to user text edits (not programmatic text changes). For local files, declare file_suffixes (lowercase extensions), files_callback(paths) and optional files_available_callback(). The framework validates local-file drag/drop without reading source contents; the controller owns classification, import and validation. This is mutually exclusive with URL normalization. Drop is rejected during host shutdown or when the controller disallows it.
- ConfigurationSpec.destination_key identifies the controller's folder attribute; default remains download_folder.
- ReviewSpec.sorting_enabled defaults to True; False preserves a controller's deliberate insertion order for hierarchical/numeric groups. context_callback(tree, point) attaches an operation-specific context menu without a duplicate review widget builder.
- WorkspaceSpec.secondary_actions declares additional text-only operations in the shared PROGRESS row. The controller may call _sync_primary_toggle_button(running, idle_action="...") to bind an alternate declared action while idle; the default remains start_action. on_workspace_deactivated() can hide an engine-specific nonmodal dialog without overriding framework lifecycle.
- Sbooqydoo 0.2.0 requires these 0.2.3 host capabilities. No identity-specific branching or mandatory new declarations for earlier API 3 clients.
- 0.2.4: SourceSpec.selector_key/selector_label declare an optional editable provider/source-choice combo with case-insensitive contains completion, no insertion on typing and an optional selector_action. selector_activated(index) and selector_submit() are bound after construction; the controller owns choices, free typing and resulting URL. text_changed_callback receives both programmatic and user text changes after widgets exist.
- FieldSpec.suffix supplies an integer unit label. ConfigurationSpec.destination_edit_key names an editable path control (the host never resets its text during reflow). clear_action may be empty; auxiliary_heading and export_menu/export_label provide a relevant sidebar export section. Existing destination_key and log behavior remain defaults.
- WorkspaceSpec.review_heading_key/review_heading_text and review_search_key/review_search_placeholder/review_search_callback declare a common review header/search field above tabs. review_changed_callback receives tab changes; use review_pages[stable_key] rather than the raw table to identify the current page.
- ReviewSpec.extended_selection, flat_tree, alternating_rows, all_columns_focus, selection_callback and double_click_callback opt into generic result interactions. PreviewSpec.plain_text creates a read-only QPlainTextEdit (no remote rendering), with maximum_blocks and stretch_factors. The host gives this preview a usable floor, scrolling configuration on short windows without changing non-preview clients. Default preview remains QTextBrowser.
- ActionSpec.additional_shortcuts supplements the primary shortcut; all aliases are disabled/restored with workspace activation and shown in the common keyboard shortcut dialog. WorkspaceSpec.view_entries exposes declared actions in View; progress_text_visible is optional.
- Syndina 0.0.6 requires these 0.2.4 capabilities. Other engine packages are unchanged, and no engine identity is hard-coded into these widgets.

- 0.2.5: the API 2 independent-widget factory, public mixin export and shortcut remapping bridge are retired. API 3 descriptors and all four accepted engine packages remain unchanged. The metadata schema is still 2; only api_version 3 is supported. Do not relabel API 2 metadata to bypass rejection.

## Package contract

An engine is a trusted Python package directory (not a separate Pythoine application). The engine repository is the distribution source: GitHub Code → Download ZIP works without a separately published release asset. The installer accepts a flat engine ZIP, a single folder containing the engine files (including a GitHub repository/branch wrapper), or a single repository wrapper containing exactly one immediate package directory declaring engine.json. It reads the package name from validated metadata, normalizes the directory in private staging, then validates the complete manifest before installing. Outer repository files are not part of a nested package and are not installed. For a flat repository, all files in the engine payload must be covered by its manifest. Installed and manually extracted engine directories still use the canonical package name. Store metadata in engine.json and a complete engine/ENGINE_MANIFEST.sha256 (legacy flat: ENGINE_MANIFEST.sha256; paths relative to the repository root; exclude only the manifest itself). Each manifest line is 64 lowercase SHA-256 characters, two spaces, then a portable POSIX-relative file path. Include __init__.py, LICENSE, requirements.txt, artwork and documentation; no cached bytecode or symlinks. Keep engine source immutable during running sessions.

Examples of the schema:
```json
{
  "schema": 2,
  "id": "example",
  "name": "Example",
  "version": "0.0.1",
  "foundation_version": "0.0.1",
  "package": "example",
  "api_version": 3,
  "publisher_id": "brunonlinespace",
  "repository": "https://github.com/brunonlinespace/example",
  "logo": "engine/assets/logo.png",
  "documentation": "README.md",
  "entry_point": "entry:describe_workspace",
  "modules": ["workspace"],
  "dependencies": ["requests"],
  "optional_dependencies": [],
  "version_requirements": [["requests", "2.33", "3"]],
  "commands": {}
}
```

IDs use lowercase letters/digits/hyphens, beginning with a letter. Package directory is ID with hyphens replaced by underscores; entry declarations are module:function within that package. API 3 requires explicit metadata; obsolete API 2 packages are rejected before any package import. No engine IDs are registered in the host. Discovery validates manifest and metadata without executing the package. Only when activated or an engine command is explicitly called does the host import the package and entry point, under felina_fetcher.engines.<package>. Engine module checks do not import code. Use package-local relative imports and assets resolved from __file__.

## Workspace

The declared zero-argument callable (for example, describe_workspace()) must return a WorkspaceSpec whose engine_id matches engine.json. Its controller is a plain class, not a QWidget, and must not override framework presentation methods. The host alone constructs the main workspace, attaches menus/status and owns activation, geometry, review layout and shortcuts. Specialized dialogs and result data remain controller-owned. Controller lifecycle hooks must not start operations during construction. Use host.engine_config_directory for independent operational settings under distinctive ID paths. Do not modify the shared menu bar or another workspace.

A complete unrelated descriptor fixture and transactional ZIP-install integration test are included in qa/test_engine_contract.py and qa/test-api3-closure-qt.py. They demonstrate that a new package using existing descriptor capabilities and available dependencies can be added without host code changes. New native/runtime dependencies or unsupported UI capabilities may still require a framework release. Native PyQt6 and frozen-runtime qualification are separate from the compatibility probes.

## Commands and workers

Optional commands map flags to module:function entries accepting a list of arguments and returning an integer exit code. Commands are unique across discovered engines; collisions fail explicitly. felina_fetcher.engine_api.engine_identity(Path(__file__).parent) returns metadata projection for config/identity. worker_command(identity, flag) generates an argument vector that re-enters the host using the canonical launcher (source) or current executable (frozen), and pins the engine manifest fingerprint. It does not attempt to run the frozen executable as a Python interpreter. The process refuses a missing or changed selected engine. Existing Youlina uses this boundary; no generic independent Python environment manager is provided.

## Dependencies and trust

The shared host requirements contain actual dependencies of the initial engines; the host's runtime_support.py provides build-time collection anchors without importing heavy libraries on startup or --version. Required import names are probed; declared version ranges are informational where distribution metadata is absent or mismatched. A new pure Python engine can use the supported runtime without rebuilding the host; absent or native dependencies may require a host revision. Native-runtime support must be proven on target systems. There is no security sandbox for integrated engines, and the integrity manifest is not an authenticity signature.

## Discovery/installation

Both user and application-local directories are scanned deterministically on startup. User wins, and a corrupt preferred package blocks fallback. No automatic copying, catalogue, remote check, or live replacement. The ZIP installer snapshots and verifies before atomic publication, limits submitted and expanded archives to 128 MiB/4096 entries, rejects traversals, links, duplicate/case-colliding paths, encrypted archives and bytecode, and never overwrites. Close all instances before manual replacement. A stale .install-lock following a force-kill may need manual removal after confirming no installation is active. The separate Suite application-package size rules are unchanged.
