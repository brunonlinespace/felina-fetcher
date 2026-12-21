"""Lindo application shell; discovered engines only."""
from pathlib import Path
import html
import sys
from time import monotonic, sleep
from PyQt6.QtCore import QSettings, QSize, Qt, QUrl, QTimer
from PyQt6.QtGui import QIcon, QPixmap, QDesktopServices
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QStackedWidget, QToolButton, QButtonGroup, QDialog,
    QLabel, QDialogButtonBox, QMessageBox, QMenu, QPushButton, QTreeWidget, QTreeWidgetItem, QFileDialog)
from ..version import APP_NAME, APP_VERSION, DESKTOP_ID, ORGANISATION, TAGLINE, REPOSITORY
from ..core.diagnostics import DIAGNOSTICS, write_console
from ..core.engine_registry import EngineRegistry
from ..core.discovery import discover_specs
from ..core.diagnostics import redact
from ..core.paths import locations, user_engine_root, application_engine_root
from ..core.payload import install_engine

PACKAGE = Path(__file__).resolve().parents[1]
APP_ICON = PACKAGE / "assets/branding/felinafetcher-master.png"

class ActiveEngineStack(QStackedWidget):
    def sizeHint(self):
        current = self.currentWidget()
        return current.sizeHint() if current is not None else super().sizeHint()

    def minimumSizeHint(self):
        current = self.currentWidget()
        return current.minimumSizeHint() if current is not None else super().minimumSizeHint()

class LindoMainWindow(QMainWindow):
    def __init__(self, config_directory=None):
        super().__init__()
        self.application_name = APP_NAME
        self.application_version = APP_VERSION
        self.config_directory = Path(config_directory) if config_directory is not None else locations()['config']
        self.engine_config_directory = self.config_directory / 'engines'
        self.config_file = self.config_directory / 'felina-fetcher.conf'
        try:
            self.config_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        except OSError as exc:
            write_console(f'Host configuration unavailable: {exc}', error=True)
        self.settings = QSettings(str(self.config_file), QSettings.Format.IniFormat)
        self.setWindowTitle(self.application_name)
        self.setWindowIcon(QIcon(str(APP_ICON)))
        self.resize(1080, 720)
        geometry = self.settings.value('geometry')
        if geometry is not None:
            self.restoreGeometry(geometry)
        self.registry = EngineRegistry()
        self.discovery_issues = []
        specs = discover_specs(issues=self.discovery_issues)
        for spec in specs:
            self.registry.register(spec)
        for package, detail in self.discovery_issues:
            DIAGNOSTICS.stage(redact(f'ENGINE DISCOVERY {package}: {detail}'))
        self.registry.refresh()
        self.shutting_down = False
        self._shutdown_complete = False
        self._confirming_shutdown = False
        self._buttons = {}
        self._status_widget = None
        self._status_owner = None
        self._empty_workspace = None
        self._manager = None
        central = QWidget(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.engine_selector = QWidget(central)
        self.engine_selector.setObjectName('engineSelector')
        selection = QHBoxLayout(self.engine_selector)
        selection.setContentsMargins(6, 4, 6, 4)
        selection.setSpacing(6)
        self.engine_buttons = QButtonGroup(self)
        self.engine_buttons.setExclusive(True)
        self.engine_stack = ActiveEngineStack(central)
        self.engine_stack.setObjectName('engineStack')
        outer.addWidget(self.engine_selector)
        outer.addWidget(self.engine_stack, 1)
        self.setCentralWidget(central)
        self.statusBar()
        self._engine_menu = QMenu('&Engines', self)
        self._engine_menu.addAction('Engine Manager…', self.show_engine_manager)
        self._engine_menu.addAction('Refresh Availability', self.refresh_engines)
        self._engine_menu.addSeparator()
        self._engine_menu.addAction('Install Engine…', self.install_engine_dialog)
        self._engine_menu.addAction('Open User Engines Folder', lambda: self.open_engine_folder(user_engine_root()))
        self._engine_menu.addAction('Open Application Engines Folder', lambda: self.open_engine_folder(application_engine_root()))
        self._empty_file_menu = QMenu('&File', self)
        exit_action = self._empty_file_menu.addAction('Exit', self.close)
        self._empty_exit_action = exit_action
        exit_action.setShortcut('Ctrl+Q')
        self._empty_help_menu = QMenu('&Help', self)
        self._empty_documentation_action = self._empty_help_menu.addAction('Documentation', self.show_documentation)
        self._empty_documentation_action.setShortcut('F1')
        self._empty_help_menu.addAction(f'About {self.application_name}', self.show_about)
        # Keep the native menu bar and its top-level QMenu/QAction identities
        # for the lifetime of the host. Engine switches only change contents.
        self._host_file_menu = QMenu('&File', self)
        self._host_view_menu = QMenu('&View', self)
        self._host_operation_menu = QMenu('&Operation', self)
        self._host_help_menu = QMenu('&Help', self)
        self._permanent_menus = (self._host_file_menu, self._host_view_menu,
                                 self._host_operation_menu, self._engine_menu,
                                 self._host_help_menu)
        for menu in self._permanent_menus:
            if menu is not None:
                self.menuBar().addMenu(menu)
        for spec in self.registry.specs():
            button = QToolButton(self.engine_selector)
            button.setText(spec.name)
            button.setIcon(QIcon(str(spec.logo)))
            button.setIconSize(QSize(28, 28))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setCheckable(True)
            button.setToolTip(f'{spec.name} engine {spec.version}')
            self.engine_buttons.addButton(button)
            self._buttons[spec.id] = button
            selection.addWidget(button)
            button.clicked.connect(lambda checked=False, key=spec.id: self.activate_engine(key))
        selection.addStretch(1)
        self.engine_selector.setVisible(bool(self._buttons))
        self.active_engine_id = None
        self._show_empty_workspace()
        self._update_availability()
        self._select_initial_engine()
        self._activity_timer = QTimer(self)
        self._activity_timer.setInterval(250)
        self._activity_timer.timeout.connect(self._update_activity)
        self._activity_timer.start()
        self._shutdown_timer = QTimer(self)
        self._shutdown_timer.setInterval(25)
        self._shutdown_timer.timeout.connect(self._advance_shutdown)

    def engine_selector_height(self):
        return self.engine_selector.sizeHint().height()

    def construct_engine_workspace(self, workspace_type):
        # Constructors build widgets and restore settings, but do not start
        # operational workers. Engines may start auxiliary work on first show.
        # Clean up any partially initialized widget before returning to host.
        before = set(self.engine_stack.children())
        try:
            workspace = workspace_type(self)
            self._configure_layout_shortcuts(workspace)
            return workspace
        except Exception:
            for child in self.engine_stack.children():
                if child not in before and isinstance(child, QWidget):
                    try:
                        child.discard_failed_initialization()
                    except Exception as cleanup:
                        DIAGNOSTICS.record(type(cleanup), cleanup, cleanup.__traceback__, context='engine initialization cleanup')
                    child.hide()
                    child.deleteLater()
            raise

    @staticmethod
    def _configure_layout_shortcuts(workspace):
        # API 2 transitional bridge: infer semantic positions from action labels,
        # never from an engine ID or its internal integer ordering.
        from PyQt6.QtGui import QKeySequence
        actions = getattr(workspace, "layout_actions", {})
        found = {}
        for action in actions.values():
            label = action.text().casefold()
            for position in ("top", "right", "bottom", "left"):
                if label.endswith(position) or label.endswith(position + " sidebar"):
                    found[position] = action
        if len(found) != 4:
            return
        ordered = [found[k] for k in ("top", "right", "bottom", "left")]
        for index, action in enumerate(ordered, 1):
            action.setShortcut(QKeySequence(f"Ctrl+{index}"))
        for menu in workspace.findChildren(QMenu):
            existing = menu.actions()
            if not all(a in existing for a in ordered):
                continue
            # Reorder four existing layout actions and discard old separators
            # inside their contiguous group; preserve unrelated actions.
            first = min(existing.index(a) for a in ordered)
            last = max(existing.index(a) for a in ordered)
            group = existing[first:last+1]
            if not all(a in ordered or a.isSeparator() for a in group):
                continue
            anchor = existing[last+1] if last+1 < len(existing) else None
            for action in group:
                menu.removeAction(action)
            for action in ordered:
                menu.insertAction(anchor, action) if anchor is not None else menu.addAction(action)
            break

    def _show_empty_workspace(self):
        self._detach_status()
        self.active_engine_id = None
        self.setMinimumSize(440, 300)
        if self._empty_workspace is None:
            page = QWidget(self.engine_stack)
            layout = QVBoxLayout(page)
            layout.addStretch(1)
            heading = QLabel('No engine active', page)
            heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(heading)
            message = QLabel('Install an engine or open Engine Manager to inspect availability. Restart after adding or removing engines.', page)
            message.setWordWrap(True)
            message.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(message)
            self._empty_detail = message
            button = QPushButton('Install Engine…', page)
            button.clicked.connect(self.install_engine_dialog)
            layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
            manager_button = QPushButton('Engine Manager…', page)
            manager_button.clicked.connect(self.show_engine_manager)
            layout.addWidget(manager_button, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addStretch(1)
            self._empty_workspace = page
            self.engine_stack.addWidget(page)
        self.engine_stack.setCurrentWidget(self._empty_workspace)
        self._replace_menus([self._empty_file_menu.menuAction(), self._empty_help_menu.menuAction()])
        self.statusBar().show()
        self.statusBar().showMessage('No engine active')
        self._sync_selection()

    def _replace_menus(self, actions):
        # Never detach, replace, clear or hide the native QMenuBar. In
        # particular, a desktop AppMenu must not see an empty root menu tree.
        empty = self._empty_file_menu.menuAction() in actions
        self._empty_file_menu.setEnabled(empty)
        self._empty_help_menu.setEnabled(empty)
        self._empty_exit_action.setShortcut("Ctrl+Q" if empty else "")
        self._empty_documentation_action.setShortcut("F1" if empty else "")
        sources = {action.text(): action.menu() for action in actions}
        operation = next((menu for name, menu in sources.items()
                          if name not in ('&File', '&View', '&Help')), None)
        for target, source in ((self._host_file_menu, sources.get('&File')),
                               (self._host_view_menu, sources.get('&View')),
                               (self._host_operation_menu, operation),
                               (self._host_help_menu, sources.get('&Help'))):
            # Actions and nested submenus retain their engine owner. Remove
            # only associations with the host menu, never delete actions.
            desired = tuple(source.actions()) if source is not None else ()
            # Insert the new contribution before removing obsolete actions.
            # Never empty a live File/View/operation/Help menu in the middle
            # of a switch: native exporters may observe each action event.
            if target.isVisible():
                target.hide()
            for index, action in enumerate(desired):
                current = target.actions()
                if index < len(current) and current[index] is action:
                    continue
                if index < len(current):
                    target.insertAction(current[index], action)
                else:
                    target.addAction(action)
            for action in tuple(target.actions()):
                if action not in desired:
                    target.removeAction(action)
            if source is not None:
                target.setTitle(source.title())
            target.menuAction().setVisible(source is not None)
            target.setEnabled(source is not None)

    def _sync_selection(self):
        self.engine_buttons.setExclusive(False)
        for key, button in self._buttons.items():
            button.setChecked(key == self.active_engine_id)
        self.engine_buttons.setExclusive(True)

    def _select_initial_engine(self):
        initial = self.settings.value('active_engine', '')
        candidates = [initial] + [spec.id for spec in self.registry.specs() if spec.id != initial]
        for key in candidates:
            if key in self._buttons and self.registry.availability(key).selectable and self.activate_engine(key):
                return

    def _detach_workspace(self, workspace):
        if workspace is not None:
            workspace.set_engine_active(False)
        self._detach_status()

    def _detach_status(self):
        if self._status_widget is not None:
            widget, owner = self._status_widget, self._status_owner
            self.statusBar().removeWidget(widget)
            widget.hide()
            widget.setParent(owner)
            self._status_widget = None
            self._status_owner = None

    def _attach_workspace(self, engine_id, workspace):
        self.statusBar().clearMessage()
        if self.engine_stack.indexOf(workspace) < 0:
            self.engine_stack.addWidget(workspace)
        self._replace_menus(workspace.engine_menu_actions())
        self._status_widget = workspace.engine_status
        self._status_owner = workspace
        self.statusBar().addWidget(self._status_widget, 1)
        self._status_widget.show()
        self.active_engine_id = engine_id
        self.engine_stack.setCurrentWidget(workspace)
        workspace.set_engine_active(True)
        # Remove the empty page from stack when not used; keep it reusable.
        if self._empty_workspace is not None:
            self.engine_stack.removeWidget(self._empty_workspace)
            self._empty_workspace.deleteLater()
            self._empty_workspace = None
        self.engine_stack.updateGeometry()
        self._sync_selection()

    def activate_engine(self, engine_id):
        if self.shutting_down or self._confirming_shutdown or engine_id not in self._buttons:
            self._sync_selection()
            return False
        if self.active_engine_id == engine_id:
            self._sync_selection()
            return True
        if not self.registry.availability(engine_id).selectable:
            self._sync_selection()
            return False
        previous_id = self.active_engine_id
        previous = self.active_workspace
        try:
            workspace = self.registry.workspace(engine_id, self)
        except Exception as exc:
            DIAGNOSTICS.record(type(exc), exc, exc.__traceback__, context=f'loading engine {engine_id}')
            self._update_availability()
            self._sync_selection()
            self.statusBar().showMessage(f'{engine_id} could not load. See Engine Manager.', 8000)
            return False
        try:
            self._detach_workspace(previous)
            self._attach_workspace(engine_id, workspace)
        except Exception as exc:
            self.registry.fail(engine_id, f'{type(exc).__name__}: {exc}')
            DIAGNOSTICS.record(type(exc), exc, exc.__traceback__, context=f'activating engine {engine_id}')
            # Retain failed constructed workspaces in the registry for orderly
            # cleanup. Restore the last contribution, without destroying workers.
            try:
                # A failure can occur before the target owns the status bar.
                # Detach the actual owner, not the intended activation target.
                self._detach_status()
                workspace.set_engine_active(False)
                if previous is not None:
                    self._attach_workspace(previous_id, previous)
                else:
                    self._show_empty_workspace()
            except Exception as rollback:
                DIAGNOSTICS.record(type(rollback), rollback, rollback.__traceback__, context='engine activation rollback')
                if previous_id is not None:
                    self.registry.fail(previous_id, f'Activation rollback failed: {rollback}')
                for candidate in (previous, workspace):
                    if candidate is not None:
                        try:
                            candidate.set_engine_active(False)
                        except Exception as cleanup:
                            DIAGNOSTICS.record(type(cleanup), cleanup, cleanup.__traceback__, context='engine rollback cleanup')
                self._show_empty_workspace()
            self._update_availability()
            return False
        self.settings.setValue('active_engine', engine_id)
        self._update_availability()
        return True

    @property
    def active_workspace(self):
        return self.registry.existing_workspace(self.active_engine_id)

    def _update_availability(self):
        for spec in self.registry.specs():
            state = self.registry.availability(spec.id)
            button = self._buttons[spec.id]
            button.setEnabled(state.selectable and not self.shutting_down)
            button.setToolTip(f'{spec.name} {spec.version} — {state.state}\n{redact(state.detail)}')
        self._update_activity()
        if self._manager is not None:
            self._populate_engine_manager()

    def refresh_engines(self):
        if self.shutting_down or self._confirming_shutdown:
            return
        self.registry.refresh()
        self._update_availability()
        if self.active_engine_id is None:
            self._select_initial_engine()

    def install_engine_dialog(self):
        if self.shutting_down:
            return
        filename, _ = QFileDialog.getOpenFileName(self, 'Install Engine', '', 'Engine ZIP (*.zip)')
        if not filename:
            return
        answer = QMessageBox.question(self, APP_NAME,
            'Engines contain executable Python code. Only install an engine you trust. Install this ZIP in the user engines folder?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            installed = install_engine(filename, user_engine_root(), other_stores=(application_engine_root(),))
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, redact(f'Engine not installed: {exc}'))
            return
        QMessageBox.information(self, APP_NAME, f'Installed {installed.name}. Restart Felina Fetcher to discover it.')

    def open_engine_folder(self, folder):
        if self.shutting_down:
            return
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
                raise OSError('The system could not open this directory.')
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, redact(f'{folder}: {exc}'))

    def show_engine_manager(self):
        if self.shutting_down:
            return
        if self._manager is None:
            dialog = QDialog(self)
            dialog.setWindowTitle('Engine Manager')
            dialog.resize(720, 320)
            layout = QVBoxLayout(dialog)
            label = QLabel('Discovered local engines. Restart Felina Fetcher after adding or removing packages. Refresh checks availability of discovered engines only.', dialog)
            label.setWordWrap(True)
            layout.addWidget(label)
            self._manager_tree = QTreeWidget(dialog)
            self._manager_tree.setHeaderLabels(['Engine', 'Version', 'State', 'Details'])
            self._manager_tree.setRootIsDecorated(False)
            self._manager_tree.setWordWrap(True)
            layout.addWidget(self._manager_tree)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)
            refresh = buttons.addButton('Refresh Availability', QDialogButtonBox.ButtonRole.ActionRole)
            refresh.clicked.connect(self.refresh_engines)
            buttons.rejected.connect(dialog.hide)
            layout.addWidget(buttons)
            self._manager = dialog
        self._populate_engine_manager()
        self._manager.show()
        self._manager.raise_()

    def _populate_engine_manager(self):
        self._manager_tree.clear()
        for spec in self.registry.specs():
            state = self.registry.availability(spec.id)
            detail = redact(state.detail)
            item = QTreeWidgetItem([spec.name, spec.version, state.state, detail])
            item.setIcon(0, QIcon(str(spec.logo)))
            item.setToolTip(3, detail + '\nProcessing foundation: ' + spec.foundation_version + '\nEngine package: ' + str(spec.source_directory))
            self._manager_tree.addTopLevelItem(item)
        for package, detail in self.discovery_issues:
            self._manager_tree.addTopLevelItem(QTreeWidgetItem([package, '', 'Discovery rejected', redact(detail)]))
        for column in range(3):
            self._manager_tree.resizeColumnToContents(column)

    def _update_activity(self):
        for spec in self.registry.specs():
            workspace = self.registry.existing_workspace(spec.id)
            active = workspace is not None and workspace.operation_active()
            button = self._buttons[spec.id]
            label = spec.name + (' •' if active else '')
            if button.text() != label:
                button.setText(label)

    def closeEvent(self, event):
        if self._shutdown_complete:
            super().closeEvent(event)
            return
        event.ignore()
        if self.shutting_down or self._confirming_shutdown:
            return
        active = [spec.name for spec in self.registry.specs()
                  if (w := self.registry.existing_workspace(spec.id)) is not None and w.operation_active()]
        if active:
            self._confirming_shutdown = True
            try:
                answer = QMessageBox.question(self, self.application_name,
                    'Stop active operations and exit?\n\n' + ', '.join(active),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
            finally:
                self._confirming_shutdown = False
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._begin_shutdown()
        if self._complete_if_ready():
            event.accept()
            super().closeEvent(event)
        else:
            self._shutdown_timer.start()

    def _begin_shutdown(self):
        if self.shutting_down:
            return
        self.shutting_down = True
        self._activity_timer.stop()
        if self._manager is not None:
            self._manager.hide()
        self.engine_selector.setEnabled(False)
        self.engine_stack.setEnabled(False)
        self.menuBar().setEnabled(False)
        for workspace in self.registry.workspaces():
            workspace.begin_shutdown()

    def _complete_if_ready(self):
        if not all(w.shutdown_ready() for w in self.registry.workspaces()):
            return False
        self._shutdown_timer.stop()
        for workspace in self.registry.workspaces():
            workspace.finalize_shutdown()
        self.settings.setValue('geometry', self.saveGeometry())
        if self.active_engine_id is not None:
            self.settings.setValue('active_engine', self.active_engine_id)
        self.settings.sync()
        try:
            self.config_file.chmod(0o600)
        except OSError:
            pass
        self._shutdown_complete = True
        return True

    def _advance_shutdown(self):
        if self._complete_if_ready():
            self.close()

    def finish_workers(self, app):
        # Only for external event-loop termination. Engine-specific fallback
        # owns waiting and queued completion delivery; host sees no internals.
        if self._shutdown_complete:
            return
        self._begin_shutdown()
        for workspace in self.registry.workspaces():
            workspace.finish_after_event_loop()
        self._complete_if_ready()

    def show_documentation(self):
        spec = self._active_spec()
        readme = spec.documentation if spec and spec.documentation else PACKAGE / 'docs/README.md'
        if readme.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(readme)))
        else:
            QMessageBox.information(self, self.application_name, 'Documentation was not found.')

    def _active_spec(self):
        return next((spec for spec in self.registry.specs() if spec.id == self.active_engine_id), None)

    def open_github_repository(self):
        spec = self._active_spec()
        QDesktopServices.openUrl(QUrl(spec.repository if spec and spec.repository else REPOSITORY))

    def report_an_issue(self):
        spec = self._active_spec()
        QDesktopServices.openUrl(QUrl((spec.repository if spec and spec.repository else REPOSITORY) + '/issues/new'))

    def show_about(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('About Felina Fetcher')
        dialog.setWindowIcon(self.windowIcon())
        dialog.setMinimumWidth(390)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 22, 24, 18)
        logo = QLabel(dialog)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(str(APP_ICON))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(112, 112, Qt.AspectRatioMode.KeepAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation))
            layout.addWidget(logo)
        for content in (f'<h2>{APP_NAME}</h2>', f'Version {APP_VERSION}', f'<b>{TAGLINE}</b>', 'Discovered engines: <b>' + ' · '.join(html.escape(f'{spec.name} {spec.version} ({self.registry.availability(spec.id).state})') for spec in self.registry.specs()) + '</b>', f'<a href="{REPOSITORY}">Felina Fetcher repository</a>', 'Bruno Machado (<a href="https://github.com/brunonlinespace">brunonlinespace</a>)', 'GNU GPL v3 or later', f'Configuration: {html.escape(str(self.config_directory))}'):
            label = QLabel(content, dialog)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            label.setOpenExternalLinks(True)
            layout.addWidget(label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, parent=dialog)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()


def _run_host_smoke_test(app):
    """Exercise the actual installed subset; no live network operations."""
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(prefix='felina-host-smoke-') as directory:
        DIAGNOSTICS.stage('QT constructing main window')
        window = LindoMainWindow(directory)
        window.show()
        app.processEvents()
        ok = window.windowTitle() == APP_NAME and window._engine_menu.menuAction() in window.menuBar().actions()
        for spec in window.registry.specs():
            state = window.registry.availability(spec.id)
            write_console(f'{spec.name}: {state.state}')
            if state.selectable:
                activated = window.activate_engine(spec.id)
                ok = activated and ok
                if activated:
                    write_console(f'{spec.name}: Loaded')
                app.processEvents()
            elif state.state == 'Load failed':
                ok = False
        window.show_engine_manager()
        ok = window._manager_tree.topLevelItemCount() == (len(window.registry.specs()) + len(window.discovery_issues)) and ok and not window.discovery_issues
        window.close()
        deadline = monotonic() + 15
        while window.isVisible() and monotonic() < deadline:
            app.processEvents(); sleep(.005)
        ok = not window.isVisible() and ok
        window.finish_workers(app)
        write_console('Host subset smoke test passed.' if ok else 'Host subset smoke test failed.', error=not ok)
        return 0 if ok else 2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if '--version' in args:
        write_console(f'{APP_NAME} {APP_VERSION}'); return 0
    flags = {'--felina-host-smoke-test'}
    smoke = bool(flags.intersection(args))
    DIAGNOSTICS.stage('QT constructing QApplication')
    app = QApplication([sys.argv[0], *[a for a in args if a not in flags]])
    DIAGNOSTICS.stage("QT QApplication constructed")
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORGANISATION)
    app.setDesktopFileName(DESKTOP_ID)
    app.setWindowIcon(QIcon(str(APP_ICON)))
    if smoke:
        DIAGNOSTICS.stage("SMOKE TEST starting")
        result = _run_host_smoke_test(app)
        DIAGNOSTICS.stage(f"SMOKE TEST completed code={result}")
        return result
    DIAGNOSTICS.stage('QT constructing main window')
    window = LindoMainWindow()
    window.show()
    DIAGNOSTICS.stage('RUNTIME entering event loop')
    try:
        return app.exec()
    finally:
        window.finish_workers(app)
