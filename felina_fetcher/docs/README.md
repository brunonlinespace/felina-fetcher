# Felina Fetcher

**Current release: 0.3.0**

Modular web harvesting workbench. One application, independently installed engines.

## Run from source

Use Python 3.12 or newer with the declared runtime dependencies (a virtual environment is recommended).

```sh
python -m pip install -r felina_fetcher/requirements.txt
python main.py
```

`python -S main.py --version` is dependency-free. The workbench starts even without engines.

## Engines

Download an API 3 engine directly from its GitHub repository using **Code → Download ZIP** (a separately published engine ZIP is optional) and select **Engines → Engine Manager… → Install…**. Restart Felina Fetcher. Alternatively close every instance and manually extract the engine package directory into either of the engine locations:

| Environment | Folder |
|---|---|
| Linux user | `$XDG_DATA_HOME/brunonlinespace/felina-fetcher/engines/` (default `~/.local/share/brunonlinespace/felina-fetcher/engines/`) |
| Windows user | `%LOCALAPPDATA%\brunonlinespace\felina-fetcher\engines\` |
| Python source | `felina_fetcher/engines/` |
| Frozen EXE / AppImage | `engines/` beside the actual executable or outer AppImage |

The Engines menu opens both locations. User packages take precedence. A damaged preferred package is diagnosed rather than silently falling back. The installer never overwrites an existing engine: to replace it, close **all** instances, back up the existing package, and replace the directory manually. No online catalogue, automatic downloads or preference migration. Only install trusted code; an engine executes with the application's privileges.

**API 3 remains the sole supported engine contract. Schema 2 is unchanged.** At this release the existing engine versions are Qrawlina 0.4.3, Youlina 0.3.6, Sbooqydoo 0.2.2, Syndina 0.0.8 and Libralina 0.0.8; this list is documentation only, not a host registry. Each includes its comprehensive public README as the package's documentation file, with previous documentation retained internally. The processing modules and dependencies were preserved. Sbooqydoo's Extract / Export Results shortcut is now Ctrl+Alt+E to reserve Ctrl+Shift+E for host Engine Manager. Installation and removal are in Engine Manager (Ctrl+Shift+E); Ctrl+Shift+I is no longer assigned to installation. No API 2 or preference migration work is included.

Libralina searches nine digital book repositories and provides native file acquisition, metadata and local SQLite library management. Optional Calibre export requires a locally available Calibre installation. Existing provider behaviour and limitations are unchanged.

The host now owns permanent File, View, operation and Help menu actions, including shared submenus. Switching engines rebinds callbacks and presentation state rather than moving private actions between native menus. This corrects the ownership defect behind duplicate AppMenu entries; desktop-specific global menu export still requires target-system verification.

Operational settings remain independent; layout, sidebar width and visibility are host-owned, with per-engine review order/default. View → Layout: **Ctrl+1 Top, Ctrl+2 Right Sidebar, Ctrl+3 Bottom, Ctrl+4 Left Sidebar**. On short windows, configuration scrolls to retain room for the feed preview; use a sidebar or hide Configuration for more review space. Existing engine processing modules and shared workspace geometry have not been modified. Native PyQt6 and frozen-binary qualification remain pending; see validation.

Each engine has independent operational settings within Felina's user configuration folder. Separate running instances can operate on separate jobs; do not direct independent jobs into the same output files or edit engine package directories while a host or its worker is running.

Youlina also needs external native tools for reliable extraction and merging. Its Runtime dialog explains missing Deno (or supported Node.js), FFmpeg and FFprobe. These executables are not included in this source; see the Youlina engine's runtime guide. Python dependency metadata is advisory where a frozen runtime cannot expose distribution versions.

## Engine selector and Help

**View → Engine Selector** places the selector at the top, left or right. Show Labels and Show Logos are independent; at least one must remain visible. The selection presentation is shared across engines and saved in the host configuration. Ctrl+Left or Ctrl+Up selects the previous available engine; Ctrl+Right or Ctrl+Down selects the next one, wrapping around. These keys are reserved for navigation within the main window, including text fields. The configuration layout shortcuts remain Ctrl+1–4. The title bar shows the selected engine and version, followed by Felina Fetcher and its version.

Help begins with Keyboard Shortcuts, then the Felina Fetcher group (documentation, repository, issues, About), then the identical active engine group, then separated engine-specific commands. F1 opens the active engine documentation (Felina when empty), Shift+F1 opens Felina documentation when an engine is active, and Ctrl+Shift+/ opens the shared filtered keyboard-shortcut dialog. Engine-specific Help operations are retained. The official Felina logo, application name, version and tagline are displayed when no engine is active. The message distinguishes no installed engines from installed but unavailable engines.

The public GitHub namespace is `brunonlinespace`; the host derives current engine links from the validated engine identity. The five new engine metadata files use the canonical namespace, and their public READMEs are physically integrated in the archives. Existing archive releases and original internal documents remain unchanged. The original technical README is retained as `README-0.2.6.md`.

## Build and extend

Felina Fetcher is compatible with [Suite Pythoine](https://github.com/pythoine/suite/) as a single managed **Extension**, just like the LinSpectacles Hub. Install the host source ZIP through the Suite Dashboard once the Suite catalogue recognizes the exact host identity/repository; then install engines within Felina. Engines are not Suite components, and adding one requires no changes to the Suite. The root `suite-pythoine-component.json` declares the portable `main.py` entry point and no routing/open/create role. The single Pythoine component is Felina Fetcher; the Lindo API is documented in `felina_fetcher/docs/ENGINE_CONTRACT.md`. No standalone engine applications are produced. Native builds require the shared dependency set and generic packaging mechanisms; source acceptance is not native-binary qualification. No individual engine is embedded in the host.

`python main.py --felina-host-smoke-test` tests startup and available local workspaces without live network jobs.

## Links

- [Felina Fetcher](https://github.com/brunonlinespace/felina-fetcher)
- [Issues](https://github.com/brunonlinespace/felina-fetcher/issues)
- [Suite Pythoine](https://github.com/pythoine/suite)
- [Publisher](https://github.com/brunonlinespace)

GNU General Public License v3 or later. See LICENSE.

## Engine Repository Standardisation (0.3.0)

The root contains entry.py, engine.json, README.md, LICENSE and engine/. The manifest is engine/ENGINE_MANIFEST.sha256 and uses paths relative to the repository root. Older flat API 3 packages remain supported. Engine Manager scans both stores, supports installation to either, and schedules removal of startup-discovered packages on exit. Close other running instances before removal. Only validated package directories are removed; preferences and harvested content outside them are untouched.
