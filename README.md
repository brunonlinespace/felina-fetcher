<p align="center">
  <a href="https://github.com/brunonlinespace/felina-fetcher">
    <img src="felina_fetcher/assets/branding/felinafetcher-master.png" alt="Felina Fetcher" width="180">
  </a>
</p>

# Felina Fetcher

**Modular web harvesting workbench**

Felina Fetcher brings focused web harvesting engines together in a consistent desktop interface. Each engine retains its own purpose, processing logic and independently released payload; Felina provides the common workbench.

**Current release:** 0.3.0

Repository: <https://github.com/brunonlinespace/felina-fetcher>

### What is Felina Fetcher?

Rather than maintaining separate interfaces for every kind of web harvesting, Felina Fetcher supplies the shared workspace, configurable presentation, engine discovery, navigation, documentation and operational review. Engines perform the individual tasks.

The host can run with no engines, one engine or several. Download and install only the engines you need. New API 3 engines can be added without a new host release or an online engine catalogue, provided their runtime requirements are available.

> **One workbench. Focused engines. Independent releases.**

---

## Engines — definitive index

- **[Libralina](https://github.com/brunonlinespace/libralina)** (0.0.8) — Digital-book repository search, public file acquisition, metadata and local library management.
- **[Qrawlina](https://github.com/brunonlinespace/qrawlina)** (0.4.3) — Same-site website crawling and selective retrieval of linked files.
- **[Sbooqydoo](https://github.com/brunonlinespace/sbooqydoo)** (0.2.2) — Bookmark inspection, link checking, duplicate detection and offline report review.
- **[Syndina](https://github.com/brunonlinespace/syndina)** (0.0.8) — RSS, Atom and podcast retrieval, entry previews and selected enclosures.
- **[Youlina](https://github.com/brunonlinespace/youlina)** (0.3.6) — Focused direct single-video YouTube video/audio downloads.

Each engine can be installed directly from its repository using GitHub Code → Download ZIP; separately published ZIPs are optional. Engines are not separate standalone applications and are not individually registered with Suite Pythoine.

## Highlights

- Shared SOURCE, CONFIGURATION, REVIEW and PROGRESS workflow.
- Engine selectors across the top or in a left/right sidebar, with independent labels and logos.
- Ctrl+Left/Up and Ctrl+Right/Down cycle through available engines.
- Four Configuration layouts (Ctrl+1–4), movable review tabs and independent visibility controls.
- Consistent Help, About and searchable Keyboard Shortcuts dialogs for the workbench and active engine.
- Metadata-first discovery, lazy loading and separately maintained API 3 engine packages.
- User-installed engine storage and distribution-local portable engine folders.
- An engine-free startup screen and Engine Manager; no automatic online catalogue or engine installation.
- Compatible with **[Suite Pythoine](https://github.com/pythoine/suite/)** as a single Extension component.

---

## Interface and workflow

Felina Fetcher has a common set of top-level menus, plus the active engine's operation menu:

**File · View · [Engine operation] · Engines · Help**

SOURCE remains at the top of the active workspace, PROGRESS below the main review, and the middle contains independently configurable CONFIGURATION and REVIEW panels. The title bar identifies the selected engine and version, followed by Felina Fetcher and its version. If no engine is installed, the original Felina artwork, application name, version and tagline identify the empty workbench; installed but unavailable packages instead prompt inspection in Engine Manager.

### File

Open and choose the current engine's destination, plus other file operations declared by the active engine. Exit closes the workbench after handling active work.

### View

**Engine Selector** is the first item. Choose Top, Right Sidebar or Left Sidebar; labels and logos are independently toggleable but cannot both be hidden. Engine selectors cycle in discovery order and skip unavailable engines. The existing workspace remains loaded when switching; the host does not rebuild the engine controller.

After a separator, View provides Configuration, Review and Status Bar visibility, Default Review selection, Configuration layout and any engine-specific View commands.

### Configuration and Review

Four Configuration placements are available: Top, Right Sidebar, Bottom and Left Sidebar. Sidebars are resizable, and the selected layout and shared visibility settings are retained. Review tabs can be reordered by dragging; each engine has its own review order and default tab.

Engine processing, search results, feed preview content, report handling, acquisition options and exports remain the responsibility of the selected engine. A switch is a presentation change, not an instruction to start/stop a job.

### Engines

- **Engine Manager…** — install or uninstall engines, refresh the inventory, inspect versions, locations, availability, dependency diagnostics and rejected packages.
- **Refresh Availability** — recheck currently discovered packages; restart for newly added packages.
- **Previous Engine** / **Next Engine** — cycle through available engines, wrapping around.
- Open User Engines Folder / Open Application Engines Folder.

### Help

Help contains the shared searchable keyboard shortcuts dialog first, then a separated Felina Fetcher group (documentation, repository, issues, About), followed by a matching selected-engine group. Unique Help commands such as Youlina Runtime or Sbooqydoo HTTP / Errno Code Guide appear last. With no active engine, engine-only groups are omitted.

### Drag and drop

Qrawlina and Youlina accept supported website/video URLs dropped onto SOURCE or their active workspaces. Sbooqydoo accepts HTML/HTM/CSV bookmark exports and saved reports in its active workspace; reports import offline. Syndina uses feed URL/provider selection and Libralina uses search terms; neither declares dedicated validated URL/file-drop handling. See the individual engine READMEs for exact semantics.

Drag-and-drop engine installation is not a Felina workspace feature. Use **Engine Manager… → Install…** or manually extract an engine into its directory. Dragging a **host source ZIP** onto the Suite Pythoine Dashboard is a separate Suite feature.

## Useful keyboard shortcuts

| Command | Shortcut |
| --- | --- |
| Engine Manager… | Ctrl+Shift+E |
| Previous Engine | Ctrl+Left / Ctrl+Up |
| Next Engine | Ctrl+Right / Ctrl+Down |
| Configuration | Ctrl+Alt+C |
| Review | Ctrl+Alt+R |
| Status Bar | Ctrl+Alt+S |
| Configuration — Top | Ctrl+1 |
| Configuration — Right Sidebar | Ctrl+2 |
| Configuration — Bottom | Ctrl+3 |
| Configuration — Left Sidebar | Ctrl+4 |
| Active engine documentation | F1 |
| Felina documentation | Shift+F1 (F1 when no engine is active) |
| Keyboard Shortcuts | Ctrl+Shift+/ |
| Exit | Ctrl+Q |

Ctrl+Arrow navigation is reserved in the host main window, including editable text fields. The searchable shortcut table reflects the active menu tree and engine-specific commands; consult the engine README for operational shortcuts.

## Setting up Felina Fetcher

### Running from source

Use Python 3.12 or newer, PyQt6 and the declared shared dependencies. From the extracted source root (preferably within a virtual environment):

```bash
python -m pip install -r felina_fetcher/requirements.txt
python main.py
```

The application starts even without engines. See individual engines for their runtime requirements.

### As a managed Suite Pythoine component

Like [LinSpectacles Hub](https://github.com/linspectacles/linspectacles-hub), Felina Fetcher can run directly or as a managed **[Suite Pythoine](https://github.com/pythoine/suite/)** component. Its source contains the required portable integration descriptor and identifies the host as an **Extension**, with no file-routing or new-file role.

With a Suite version/catalogue that recognizes Felina Fetcher's current component identity, drag and drop the **Felina Fetcher source ZIP** onto the Suite Dashboard. The Suite installs and launches the workbench; it is entirely agnostic to the engines installed within it. Install and manage all engines inside Felina, not through the Suite.

### Installing engines

Open the desired engine's GitHub repository and select **Code → Download ZIP**. A separately published engine ZIP is also accepted. Select **Engines → Engine Manager… → Install…**, choose the user or application engine store, and restart the host. Alternatively, extract the single engine package folder into a supported engines location while all Felina instances are closed.

| Mode | Engine location |
|---|---|
| Linux user | `$XDG_DATA_HOME/brunonlinespace/felina-fetcher/engines/` (default `~/.local/share/brunonlinespace/felina-fetcher/engines/`) |
| Windows user | `%LOCALAPPDATA%\brunonlinespace\felina-fetcher\engines\` |
| Source portable | `felina_fetcher/engines/` |
| Frozen portable | `engines/` beside the executable or outer AppImage |

Use the Engines menu to open either supported location. User installations take precedence. To update a package, close other instances, select the installed package in Engine Manager and choose Uninstall…; exit if removal is scheduled, then install the replacement ZIP. Never merge versions. The host validates API 3 metadata and package integrity. Only install trusted engine code. Felina 0.3.0 accepts GitHub's automatically generated source ZIPs and installs each engine under the canonical package name declared in engine.json. Each engine must contain a valid integrity manifest; repository wrappers are not part of the installed payload. New repositories have entry.py, engine.json, README.md and LICENSE at root; engine/ contains all internals and the root-relative integrity manifest. Earlier flat API 3 packages remain readable. Uninstall is blocked during active operations; packages registered at startup remain on disk until shutdown has completed. Close other Felina instances before confirming removal. Only intact validated packages can be automatically removed; inspect rejected directories manually.

## Configuration and diagnostics

The host maintains its own preferences and separate engine operational settings. On Linux the default directory is:

```text
~/.config/brunonlinespace/felina-fetcher/
```

XDG_CONFIG_HOME is respected. On Windows the configuration root is under %APPDATA%\brunonlinespace\felina-fetcher. The host stores felina-fetcher.conf and individual engine settings under engines/. Each About dialog shows its actual configuration path.

The Engine Manager distinguishes rejected packages and missing dependencies from a workspace that has loaded successfully. Use the active engine's Errors and Activity tabs and specialised runtime diagnostics for operational issues. No dependencies are installed automatically. For Youlina's EJS and native tooling requirements, consult its Runtime dialog and README.

## Validation

From the extracted host source root:

```bash
sha256sum --check felina_fetcher/SOURCE_MANIFEST.sha256
python3 -S main.py --version
python main.py --felina-host-smoke-test
```

The host smoke test checks local startup and discovered workspaces, not live downloads. The structure is designed for a single Suite Pythoine Extension; actual Suite catalogue recognition, native Qt6 and frozen-target testing are separate qualification items. Each engine release carries its own integrity manifest.

## Documentation

- [Technical and operational guide](felina_fetcher/docs/README.md)
- [Engine API 3 contract](felina_fetcher/docs/ENGINE_CONTRACT.md)
- [Technical specification](felina_fetcher/docs/TECHNICAL-SPECIFICATION.md)
- [Report an issue](https://github.com/brunonlinespace/felina-fetcher/issues)

Engine documentation and issue links are also available from within the running workbench. Engine package internals and provider behaviour are independently maintained.

## License

GNU General Public License v3 or later. See [LICENSE](LICENSE).

Developed by [Bruno Machado (brunonlinespace)](https://github.com/brunonlinespace).
