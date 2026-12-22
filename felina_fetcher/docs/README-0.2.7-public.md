<p align="center">
  <a href="https://github.com/brunonlinespace/felina-fetcher">
    <img src="felina_fetcher/assets/branding/felinafetcher-master.png" alt="Felina Fetcher" width="180">
  </a>
</p>

# Felina Fetcher

**Modular web harvesting workbench**

Felina Fetcher brings focused web harvesting engines together in a consistent desktop interface. Each engine retains its own purpose, processing logic and independently released payload; Felina provides the common workbench.

**Current release:** 0.2.7

Repository: <https://github.com/brunonlinespace/felina-fetcher>

### What is Felina Fetcher?

Rather than maintaining separate interfaces for every kind of web harvesting, Felina Fetcher supplies the shared workspace, configurable presentation, engine discovery, navigation, documentation and operational review. Engines perform the individual tasks.

The host can run with no engines, one engine or several. Download and install only the engines you need. New API 3 engines can be added without a new host release or an online engine catalogue, provided their runtime requirements are available.

> **One workbench. Focused engines. Independent releases.**

---

## Engines — definitive index

- **[Librina](https://github.com/brunonlinespace/librina)** — Digital-book repository search, public file acquisition, metadata and local library management.
- **[Qrawlina](https://github.com/brunonlinespace/qrawlina)** — Same-site website crawling and selective retrieval of linked files.
- **[Sbooqydoo](https://github.com/brunonlinespace/sbooqydoo)** — Bookmark inspection, link checking, duplicate detection and offline report review.
- **[Syndina](https://github.com/brunonlinespace/syndina)** — RSS, Atom and podcast retrieval, entry previews and selected enclosures.
- **[Youlina](https://github.com/brunonlinespace/youlina)** — Focused direct single-video YouTube video/audio downloads.

Each repository releases its own engine ZIP. Engines are not separate standalone applications and are not individually registered with Suite Pythoine.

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

Download the specifically released engine ZIP from the desired engine repository's Releases page. Select **Engines → Install Engine…** and restart the host. Alternatively, extract the single engine package folder into a supported engines location while all Felina instances are closed.

| Mode | Engine location |
|---|---|
| Linux user | `$XDG_DATA_HOME/brunonlinespace/felina-fetcher/engines/` (default `~/.local/share/brunonlinespace/felina-fetcher/engines/`) |
| Windows user | `%LOCALAPPDATA%\brunonlinespace\felina-fetcher\engines\` |
| Source portable | `felina_fetcher/engines/` |
| Frozen portable | `engines/` beside the executable or outer AppImage |

Use the Engines menu to open either supported location. User installations take precedence. To update a package, close all instances and replace its extracted directory rather than merging files. The host validates API 3 metadata and package integrity. Only install trusted engine code. GitHub's automatically generated source archives are not the engine installation ZIPs.

## Documentation

- [Technical and operational guide](felina_fetcher/docs/README.md)
- [Engine API 3 contract](felina_fetcher/docs/ENGINE_CONTRACT.md)
- [Technical specification](felina_fetcher/docs/TECHNICAL-SPECIFICATION.md)
- [Report an issue](https://github.com/brunonlinespace/felina-fetcher/issues)

Engine documentation and issue links are also available from within the running workbench. Engine package internals and provider behaviour are independently maintained.

## License

GNU General Public License v3 or later. See [LICENSE](LICENSE).

Developed by [Bruno Machado (brunonlinespace)](https://github.com/brunonlinespace).
