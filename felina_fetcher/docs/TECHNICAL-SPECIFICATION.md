# Felina Fetcher 0.3.0 — engine management and repository standardisation

## 0.3.0 scope

Engine Manager is the single graphical package management surface. It rescans physical stores without changing the live registry, installs validated repository ZIPs into either store, schedules registered packages for uninstall after workspace finalization, and removes newly added packages immediately. Removal verifies exact selected manifest again, renames within the store, and deletes only that validated package. Close other instances before removal; cross-instance work is not automatically stopped. Rejected packages require manual inspection. The new physical layout has four public root files and engine/; legacy flat API 3 packages remain loadable. No descriptor schema, networking, processing or Suite component identity changes.

Exact parent Felina Fetcher 0.2.8 source SHA-256 1fc667c22fda3e0cfbd9e71c4990326213bba8fdbd57bb58b32546709ed857d6.

The installer no longer equates an archive wrapper's directory name with an engine's installed Python package name. It locates a single declaration in one of the supported archive layouts, validates the descriptor without requiring its temporary folder name to match, stages the payload under the declared canonical name, and applies the original complete package validation before transactional installation. API 3, schema 2, publisher/repository checks, dependency contracts, manifest coverage/hashes, path safety, size limits, no-overwrite rules and lazy discovery are unchanged. No engine-specific registry, no engine source changes, no requirement for a GitHub release asset, no network download or install automation.

Flat repositories must keep ENGINE_MANIFEST.sha256 synchronized with the files they publish. For nested payloads, repository-only files outside the package are not installed. Manually installed package directories retain the canonical name, as before. Original engine READMEs may still contain obsolete release-archive instructions; GitHub source ZIP support is provided by host 0.2.9.

## Previous release specification (historical)

# Felina Fetcher 0.2.8 — Help grouping, empty workspace identity and engine public documentation

## Exact release scope

Parent Felina Fetcher 0.2.7 source SHA-256 6b34850498f49e5bce9b5d4abd340d6c611d4aa831f30f1049cf6dbd09836743. The host-only source remains host-only. Engine releases: Qrawlina 0.4.2, Youlina 0.3.5, Sbooqydoo 0.2.1, Syndina 0.0.7, Librina 0.0.6. Engine API 3 and schema 2 remain unchanged. Source packaging is independent, no standalone engine launcher, no catalogue or preference migration.

## Presentation

The native menu roots and MenuProjection machinery are unchanged. The host constructs permanent Help source actions in order: Keyboard Shortcuts; separator; four Felina actions; separator; four selected engine actions; separator and engine-specific contributions when present. Empty groups are excluded, not left visible as redundant separators. View leads with Engine Selector followed by a separator and the existing engine View contribution. The engine-free screen displays original artwork, name, version, tagline and state: No engines installed or No engine active (discovered/rejected packages exist).

Historically, management shortcuts Ctrl+Shift+E and Ctrl+Shift+I were assigned to permanent host Engine Manager and Install Engine actions. In 0.3.0 only Ctrl+Shift+E remains. Sbooqydoo changes only its Extract / Export Results ActionSpec shortcut to Ctrl+Alt+E; original callback remains unchanged. Ctrl+E exports logs where declared and Ctrl+I imports saved Sbooqydoo reports. Existing navigation, configuration and operation shortcuts are unchanged.

## Documentation and source layout

Each public README is physically integrated as the engine package's root README.md. Qrawlina, Youlina and Sbooqydoo use the full user-supplied standalone READMEs as source, adapting only obsolete standalone context and adding current host commands. Syndina and Librina retain operational guidance and use the same structure. Prior root README bytes are stored under docs/README-version-internal.md. Existing archived documents and original assets are untouched. Repo identity metadata is now github.com/brunonlinespace/<engine-id>. Historical links and request headers in unmodified files are deliberately preserved; no network identity is rewritten. Each engine ZIP retains a single package directory and a complete SHA-256 integrity manifest.

## Suite Pythoine and limits

Felina Fetcher is the sole managed Extension (portable main.py, no routing/open/create role). The Suite catalogue must recognize the exact host metadata; no change to Suite itself is included. The API declarations, shared workspace renderer, network code, operational controllers, runtime dependencies and artwork remain unchanged apart from the one explicit presentation shortcut and release metadata. Native PyQt6, desktop global menu export, Windows frozen builds, live provider behaviour and actual Suite Dashboard installation are separate qualification items.
