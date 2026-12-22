# Felina Fetcher 0.2.7 — host navigation, Help and public identity

## Scope and parent

Predecessor: Felina Fetcher 0.2.6 source SHA-256 9209d91acc4c22c8172f9e071477d5072e182d44284790ca8b91676e1a3eea39.

Host-only release. API 3, schema 2, engine descriptor constructors and worker dispatch unchanged. All five engine archives remain identical: Librina 0.0.5, Qrawlina 0.4.1, Sbooqydoo 0.2.0, Syndina 0.0.6 and Youlina 0.3.4. No standalone engine generation, engine catalogue or engine migration. Network and processing untouched. Dependencies unchanged.

## Navigation

The existing selector buttons are re-laid out by the host's QBoxLayout without reconstructing any workspace. Top/right/left placement, label and logo visibility are saved under selector/position, selector/labels and selector/logos. The last visible representation cannot be hidden. Engine order is the discovery order (alphabetical); previous/next wraps and skips unavailable engines. Ctrl+Left/Up and Ctrl+Right/Down are reserved in the host window, including text fields; modal and modeless dialogs retain their own keyboard interactions. Existing Ctrl+1–4 configuration layout commands are unchanged. Sidebar width is included in the adaptive host minimum width, rather than counted as top selector height. Title bar always projects the actual active identity and host version; empty state shows host only and the original logo.

## Help and native menus

The stable native roots and projection machinery introduced by 0.2.6 remain intact. View and Help use reusable host-owned common source actions; only engine-specific declarative help items are contributed by workspaces. Every target is explicit, using current validated metadata. Engine documentation resolves the package-local file. Host and engine GitHub/Issues target the new namespace, without rewriting existing manifests. Shared modeless About and keyboard shortcut dialogs follow Nuxpad 2.4.0 sizing, label order, palette and table/search conventions. About derives identity, actual version, logo, repository and QSettings file from the host or engine; no new required metadata or hardcoded engine registry. The shortcut catalogue reflects the active native menu tree, including aliases and source-field Enter/Return where declared. A switch closes the old shortcut dialog so it cannot display stale active commands.

## Suite Pythoine

The host is the single managed Extension component, with exact ID felina-fetcher, canonical repository github.com/brunonlinespace/felina-fetcher, root main.py, root public README.md, LICENSE and one package directory. No file routing, open or create capabilities. Engines remain independent payloads with no Suite registration. Suite's own catalogue must recognize the current repository and ID; changing that separate project is outside this release. Public engine READMEs are delivered separately, without rewriting any sealed engine archives or runtime code.

## Qualification

See the release validation. Real native Qt6, KDE/global AppMenu, Windows frozen executable and actual Suite Dashboard install remain target-system qualification items. No live repository or download operations are needed for this host-only change.
