# Felina Fetcher 0.2.4 — Syndina convergence

## Release composition

- Felina Fetcher 0.2.3 parent: SHA-256 3ed11bf480958009f24ac62319de210028199257406640630715474a4e86c34f.
- Syndina 0.0.5 parent: SHA-256 04b4f451900f1352ed32795c96efa02b1e95966e9d48edc0ee54ef59a6a46c02 → 0.0.6, API 3, foundation 0.0.1.
- Retain Qrawlina 0.4.1, Youlina 0.3.4 and Sbooqydoo 0.2.0 exactly. The host carries no engine payloads. No network, dependency, branding, packaging, update, catalogue or preference migration changes.

## One framework-owned GUI

UniversalWorkspace constructs the main widget hierarchy, all shared menus, layout, sidebar, tabs, common status and progress. Syndina declares fields, actions, review pages and callbacks through a plain SyndinaController rather than its independent QWidget. Specialized provider-management dialog and all processing remain engine-owned. Optional generic descriptor fields support selection, editable destination, shared review filter/heading, text preview, keyboard aliases, contextual secondary operations and auxiliary export. Existing descriptor defaults remain unchanged; no engine-name conditional is added.

- SOURCE: 44 supplied providers plus personal catalogue, editable case-insensitive contains search, Manage Providers, custom URL. Selection never initiates a fetch; URL validation is deferred to the explicit action.
- CONFIGURATION: limit 0–10,000 (default 100); timeout 1–120 s (default 15); editable download folder and common Choose/Open actions. Sidebar FEED EXPORT menu provides XML, JSON and CSV; same actions remain in File → Export Feed. No meaningless Clear Logs control.
- REVIEW: feed title and entry count, global search, movable Entries, Enclosures, Downloads, Errors and Activity tabs; host-managed default/order. Tree rows retain original payloads, sorting, multi-selection, flat rows and alternating colors. Selection details use a resizable, read-only plain-text preview (20,000 block limit, 3:1 nominal stretch). Filtering clears hidden selections; download URLs deduplicate. Double-click opens entry or containing folder, never executes an enclosure. In Top/Bottom on short windows, the host scrolls configuration instead of allowing the preview to disappear or overlap progress. Sidebar and full-height layouts expand normally.
- PROGRESS: common text-only Fetch Feed/Stop action and Download Selected secondary action. Stop is cooperative for either task; progress and status/counts continue to update from original worker signals. F5 Fetch, Shift+F5/Esc Stop, Ctrl+F Filter; Ctrl+1 Top, Ctrl+2 Right Sidebar, Ctrl+3 Bottom, Ctrl+4 Left Sidebar.
- Settings: preserve engine operational keys feed_url, limit, timeout, folder and syndina-feeds.json; host settings own all presentation. No preference migration.

## Engine protection

feed_engine.py, enclosure_downloader.py, provider_catalogue.py, provider_store.py, cli.py, provider artwork and dependencies are byte-identical to Syndina 0.0.5. Worker and ProviderDialog source preserved exactly. Changes to controller methods are limited to integration: host-owned widget identities, common action state, review showing and presentation versus operational settings. Existing worker start, stop, progress, errors, result population, query filtering, original export writers, provider transactions, and explicit headless --syndina-fetch command remain in place. No new background work or network behavior is introduced.

## Acceptance and sequence

Install host 0.2.4 and Syndina 0.0.6, retaining other three current payloads. See validation for actual QA and gaps. All four current engines now use the shared presentation; 0.2.5 is reserved for separate approved legacy GUI removal/closure, followed by Librina as a framework-native engine. Native PyQt6 and frozen binaries still require target-platform verification.
