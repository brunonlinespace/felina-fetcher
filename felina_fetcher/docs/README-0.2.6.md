# Felina Fetcher

**Current release: 0.2.6**

Modular web harvesting workbench. One application, independently installed engines.

## Run from source

Use Python 3.12 or newer with the declared runtime dependencies (a virtual environment is recommended).

```sh
python -m pip install -r felina_fetcher/requirements.txt
python main.py
```

`python -S main.py --version` is dependency-free. The workbench starts even without engines.

## Engines

Download a compatible engine release ZIP and select **Engines → Install Engine…**. Restart Felina Fetcher. Alternatively close every instance and manually extract the engine package directory into either of the engine locations:

| Environment | Folder |
|---|---|
| Linux user | `$XDG_DATA_HOME/brunonlinespace/felina-fetcher/engines/` (default `~/.local/share/brunonlinespace/felina-fetcher/engines/`) |
| Windows user | `%LOCALAPPDATA%\brunonlinespace\felina-fetcher\engines\` |
| Python source | `felina_fetcher/engines/` |
| Frozen EXE / AppImage | `engines/` beside the actual executable or outer AppImage |

The Engines menu opens both locations. User packages take precedence. A damaged preferred package is diagnosed rather than silently falling back. The installer never overwrites an existing engine: to replace it, close **all** instances, back up the existing package, and replace the directory manually. No online catalogue, automatic downloads or preference migration. Only install trusted code; an engine executes with the application's privileges.

**API 3 is now the sole supported engine contract.** Qrawlina 0.4.1, Youlina 0.3.4, Sbooqydoo 0.2.0 and Syndina 0.0.6 remain unchanged and share the same framework-owned main GUI. Upgrade the host only; no engine reinstallation or preference migration is necessary for these versions. Earlier API 2 engines are rejected during discovery and installation, with an actionable diagnostic in Engine Manager. Close all instances and replace an obsolete engine directory with a compatible API 3 release; do not edit engine.json to bypass the check. A rejected user package still blocks fallback to a portable copy.

**Librina 0.0.3** is the fifth independently installable engine. Search nine digital book repositories, select native formats or save metadata, inspect previews, download selected results, and maintain a local SQLite library. Optional Calibre export requires a local Calibre installation. No engine-specific packaging rebuild is needed to add Librina to this source host; the native build includes collection anchors for SQLite and XML.

The host now owns permanent File, View, operation and Help menu actions, including shared submenus. Switching engines rebinds callbacks and presentation state rather than moving private actions between native menus. This corrects the ownership defect behind duplicate AppMenu entries; desktop-specific global menu export still requires target-system verification.

Operational settings remain independent; layout, sidebar width and visibility are host-owned, with per-engine review order/default. View → Layout: **Ctrl+1 Top, Ctrl+2 Right Sidebar, Ctrl+3 Bottom, Ctrl+4 Left Sidebar**. On short windows, configuration scrolls to retain room for the feed preview; use a sidebar or hide Configuration for more review space. Existing engine processing modules and shared workspace geometry have not been modified. Native PyQt6 and frozen-binary qualification remain pending; see validation.

Each engine has independent operational settings within Felina's user configuration folder. Separate running instances can operate on separate jobs; do not direct independent jobs into the same output files or edit engine package directories while a host or its worker is running.

Youlina also needs external native tools for reliable extraction and merging. Its Runtime dialog explains missing Deno (or supported Node.js), FFmpeg and FFprobe. These executables are not included in this source; see the Youlina engine's runtime guide. Python dependency metadata is advisory where a frozen runtime cannot expose distribution versions.

## Build and extend

The single Pythoine component is Felina Fetcher; the Lindo API is documented in `felina_fetcher/docs/ENGINE_CONTRACT.md`. No standalone engine applications are produced. Native builds require the shared dependency set and generic packaging mechanisms; source acceptance is not native-binary qualification. No individual engine is embedded in the host.

`python main.py --felina-host-smoke-test` tests startup and available local workspaces without live network jobs.

## Links

- [Felina Fetcher](https://github.com/pythoine/felina-fetcher)
- [Issues](https://github.com/pythoine/felina-fetcher/issues)
- [Suite Pythoine](https://github.com/pythoine/suite-pythoine)
- [Publisher](https://github.com/brunonlinespace)

GNU General Public License v3 or later. See LICENSE.
