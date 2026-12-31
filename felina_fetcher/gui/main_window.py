"""Lindo application shell; discovered engines only."""
from pathlib import Path
import sys
from time import monotonic, sleep
from PyQt6.QtCore import QSettings, QSize, Qt, QUrl, QTimer, QEvent
from PyQt6.QtGui import QIcon, QPixmap, QDesktopServices, QActionGroup, QKeySequence
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QBoxLayout, QSizePolicy, QStackedWidget, QToolButton, QButtonGroup, QDialog,
    QLabel, QDialogButtonBox, QMessageBox, QMenu, QPushButton, QTreeWidget, QTreeWidgetItem, QFileDialog, QComboBox, QHBoxLayout)
from ..version import APP_NAME, APP_VERSION, DESKTOP_ID, ORGANISATION, TAGLINE, REPOSITORY
from ..core.diagnostics import DIAGNOSTICS, write_console
from ..core.engine_registry import EngineRegistry
from ..core.discovery import discover_specs
from ..core.diagnostics import redact
from ..core.paths import locations, user_engine_root, application_engine_root
from ..core.payload import install_engine, uninstall_engine
from .menu_projection import MenuProjection
from .help_dialogs import about_dialog, shortcuts_dialog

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
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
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
        self._manager_inventory = {}
        self._pending_removals = {}
        self._about_dialogs = {}
        self._shortcuts_dialog = None
        self._selector_position = self.settings.value('selector/position', 'top')
        if self._selector_position not in ('top', 'right', 'left'):
            self._selector_position = 'top'
        self._selector_labels = self.settings.value('selector/labels', True, type=bool)
        self._selector_logos = self.settings.value('selector/logos', True, type=bool)
        if not self._selector_labels and not self._selector_logos:
            self._selector_labels = True
        central = QWidget(self)
        outer = self._outer = QBoxLayout(QBoxLayout.Direction.TopToBottom, central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.engine_selector = QWidget(central)
        self.engine_selector.setObjectName('engineSelector')
        selection = self._selection = QBoxLayout(QBoxLayout.Direction.LeftToRight, self.engine_selector)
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
        self._engine_manager_action = self._engine_menu.addAction('Engine Manager…', self.show_engine_manager)
        self._engine_manager_action.setShortcut('Ctrl+Shift+E')
        self._engine_menu.addAction('Refresh Availability', self.refresh_engines)
        self._engine_menu.addSeparator()
        self._previous_action = self._engine_menu.addAction('Previous Engine', lambda: self.cycle_engine(-1))
        self._previous_action.setShortcuts([QKeySequence('Ctrl+Left'), QKeySequence('Ctrl+Up')])
        self._next_action = self._engine_menu.addAction('Next Engine', lambda: self.cycle_engine(1))
        self._next_action.setShortcuts([QKeySequence('Ctrl+Right'), QKeySequence('Ctrl+Down')])
        self._engine_menu.addSeparator()
        self._engine_menu.addAction('Open User Engines Folder', lambda: self.open_engine_folder(user_engine_root()))
        self._engine_menu.addAction('Open Application Engines Folder', lambda: self.open_engine_folder(application_engine_root()))
        self._empty_file_menu = QMenu('&File', self)
        exit_action = self._empty_file_menu.addAction('Exit', self.close)
        self._empty_exit_action = exit_action
        exit_action.setShortcut('Ctrl+Q')
        self._build_selector_menu()
        self._build_help_source()
        # Keep the native menu bar and its top-level QMenu/QAction identities
        # for the lifetime of the host. Engine switches only change contents.
        self._host_file_menu = QMenu('&File', self)
        self._host_view_menu = QMenu('&View', self)
        self._host_operation_menu = QMenu('&Operation', self)
        self._host_help_menu = QMenu('&Help', self)
        self._permanent_menus = (self._host_file_menu, self._host_view_menu,
                                 self._host_operation_menu, self._engine_menu,
                                 self._host_help_menu)
        self._menu_projections = {menu: MenuProjection(menu) for menu in self._permanent_menus if menu is not self._engine_menu}
        for menu in self._permanent_menus:
            if menu is not None:
                self.menuBar().addMenu(menu)
        for spec in self.registry.specs():
            button = QToolButton(self.engine_selector)
            button.setText(spec.name)
            button.setAccessibleName(spec.name)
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
        self._apply_selector()
        QApplication.instance().installEventFilter(self)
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
        return self.engine_selector.sizeHint().height() if self._buttons and self._selector_position == 'top' else 0

    def engine_selector_width(self):
        return self.engine_selector.sizeHint().width() if self._buttons and self._selector_position != 'top' else 0

    def _build_selector_menu(self):
        self._selector_source = QMenu('Engine Selector', self)
        self._selector_group = QActionGroup(self)
        self._selector_group.setExclusive(True)
        self._selector_positions = {}
        for key, name in (('top', 'Top'), ('right', 'Right Sidebar'), ('left', 'Left Sidebar')):
            action = self._selector_source.addAction(name)
            action.setCheckable(True)
            self._selector_group.addAction(action)
            action.setChecked(key == self._selector_position)
            action.triggered.connect(lambda _checked=False, pos=key: self.set_selector_position(pos))
            self._selector_positions[key] = action
        self._selector_source.addSeparator()
        self._labels_action = self._selector_source.addAction('Show Labels')
        self._logos_action = self._selector_source.addAction('Show Logos')
        for action, value, field in ((self._labels_action, self._selector_labels, 'labels'),
                                     (self._logos_action, self._selector_logos, 'logos')):
            action.setCheckable(True)
            action.setChecked(value)
            action.triggered.connect(lambda checked, name=field: self._set_selector_display(name, checked))
        self._view_source = QMenu('&View', self)
        self._view_separator = self._view_source.addSeparator()
        self._view_source.addMenu(self._selector_source)

    def set_selector_position(self, position):
        if position not in self._selector_positions:
            raise ValueError('Invalid engine selector placement')
        self._selector_position = position
        self._selector_positions[position].setChecked(True)
        self._apply_selector()

    def _set_selector_display(self, field, checked):
        old = getattr(self, '_selector_' + field)
        setattr(self, '_selector_' + field, bool(checked))
        if not self._selector_labels and not self._selector_logos:
            setattr(self, '_selector_' + field, old)
        self._apply_selector()

    def _apply_selector(self):
        side = self._selector_position != 'top'
        self._outer.setDirection(QBoxLayout.Direction.LeftToRight if side else QBoxLayout.Direction.TopToBottom)
        self._outer.removeWidget(self.engine_selector)
        self._outer.insertWidget(1 if self._selector_position == 'right' else 0, self.engine_selector)
        self._selection.setDirection(QBoxLayout.Direction.TopToBottom if side else QBoxLayout.Direction.LeftToRight)
        self.engine_selector.setSizePolicy(QSizePolicy.Policy.Fixed if side else QSizePolicy.Policy.Expanding,
                                           QSizePolicy.Policy.Expanding if side else QSizePolicy.Policy.Fixed)
        style = (Qt.ToolButtonStyle.ToolButtonTextBesideIcon if self._selector_labels and self._selector_logos
                 else Qt.ToolButtonStyle.ToolButtonTextOnly if self._selector_labels else Qt.ToolButtonStyle.ToolButtonIconOnly)
        for key, button in self._buttons.items():
            button.setToolButtonStyle(style)
            button.setSizePolicy(QSizePolicy.Policy.Expanding if side else QSizePolicy.Policy.Fixed,
                                 QSizePolicy.Policy.Fixed)
        self._labels_action.setChecked(self._selector_labels)
        self._logos_action.setChecked(self._selector_logos)
        self._labels_action.setEnabled(self._selector_logos)
        self._logos_action.setEnabled(self._selector_labels)
        self._selection.invalidate()
        self._selection.activate()
        self._outer.invalidate()
        self.settings.setValue('selector/position', self._selector_position)
        self.settings.setValue('selector/labels', self._selector_labels)
        self.settings.setValue('selector/logos', self._selector_logos)
        if self.active_workspace is not None:
            self.active_workspace.apply_engine_geometry()

    def cycle_engine(self, direction):
        if self.shutting_down or self._confirming_shutdown:
            return
        keys = [spec.id for spec in self.registry.specs()]
        if not keys:
            return
        index = keys.index(self.active_engine_id) if self.active_engine_id in keys else (-1 if direction > 0 else 0)
        for offset in range(1, len(keys)+1):
            key = keys[(index + offset*direction) % len(keys)]
            if self.registry.availability(key).selectable and self.activate_engine(key):
                return

    def eventFilter(self, watched, event):
        # Ctrl+arrows belong to host navigation even when a source/search
        # text field would otherwise claim them as word/cursor movement.
        if (event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress)
                and isinstance(watched, QWidget) and watched.window() is self
                and not self.shutting_down and not self._confirming_shutdown
                and event.modifiers() == Qt.KeyboardModifier.ControlModifier
                and event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down)):
            if not (self._previous_action.isEnabled() if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Up)
                    else self._next_action.isEnabled()):
                return super().eventFilter(watched, event)
            event.accept()
            if event.type() == QEvent.Type.KeyPress:
                self.cycle_engine(-1 if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Up) else 1)
            return True
        return super().eventFilter(watched, event)

    def _build_help_source(self):
        source = self._help_source = QMenu('&Help', self)
        self._shortcut_help = source.addAction('Keyboard Shortcuts', self.show_keyboard_shortcuts)
        self._shortcut_help.setShortcut('Ctrl+Shift+/')
        source.addSeparator()
        self._felina_doc = source.addAction('Felina Fetcher Documentation', lambda: self.show_documentation())
        source.addAction('Felina Fetcher GitHub Repository', lambda: self.open_github_repository())
        source.addAction('Felina Fetcher — Report an Issue', lambda: self.report_an_issue())
        source.addAction('About Felina Fetcher', lambda: self.show_about())
        self._engine_separator = source.addSeparator()
        self._engine_doc = source.addAction('Engine Documentation', lambda: self.show_documentation(self._active_spec()))
        self._engine_repo = source.addAction('Engine GitHub Repository', lambda: self.open_github_repository(self._active_spec()))
        self._engine_issue = source.addAction('Engine — Report an Issue', lambda: self.report_an_issue(self._active_spec()))
        self._engine_about = source.addAction('About Engine', lambda: self.show_about(self._active_spec()))
        self._special_help_separator = source.addSeparator()

    def _help_actions(self, source):
        spec = self._active_spec()
        name = spec.name if spec else 'Engine'
        for action, label in ((self._engine_doc, f'{name} Documentation'),
                              (self._engine_repo, f'{name} GitHub Repository'),
                              (self._engine_issue, f'{name} — Report an Issue'),
                              (self._engine_about, f'About {name}')):
            action.setText(label)
            action.setVisible(spec is not None)
            action.setEnabled(spec is not None)
        self._felina_doc.setShortcut('Shift+F1' if spec else 'F1')
        self._engine_doc.setShortcut('F1' if spec else '')
        special = list(source.actions()) if spec is not None and source is not None else []
        # Omit the complete empty groups, not merely their actions. Keep
        # source/proxy objects alive and reuse them when switching engines.
        actions = [action for action in self._help_source.actions()
                   if action is not self._special_help_separator]
        if spec is None:
            actions = actions[:actions.index(self._engine_separator)]
        if special:
            actions += [self._special_help_separator, *special]
        return actions

    def construct_engine_workspace(self, workspace_type):
        # Constructors build widgets and restore settings, but do not start
        # operational workers. Engines may start auxiliary work on first show.
        # Clean up any partially initialized widget before returning to host.
        before = set(self.engine_stack.children())
        try:
            workspace = workspace_type(self)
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

    def _show_empty_workspace(self):
        self._detach_status()
        self.active_engine_id = None
        self.setWindowTitle(f'{APP_NAME} {APP_VERSION}')
        self.setMinimumSize(440, 300)
        if self._empty_workspace is None:
            page = QWidget(self.engine_stack)
            layout = QVBoxLayout(page)
            layout.addStretch(1)
            logo = QLabel(page)
            logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            logo.setPixmap(QPixmap(str(APP_ICON)).scaled(160, 160, Qt.AspectRatioMode.KeepAspectRatio,
                                                        Qt.TransformationMode.SmoothTransformation))
            layout.addWidget(logo)
            name = QLabel(APP_NAME, page)
            name.setObjectName('emptyApplicationName')
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            font = name.font()
            font.setBold(True)
            font.setPointSizeF(max(18.0, font.pointSizeF() * 1.5))
            name.setFont(font)
            layout.addWidget(name)
            version = QLabel(f'Version {APP_VERSION}', page)
            version.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(version)
            tagline = QLabel(TAGLINE, page)
            tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(tagline)
            layout.addSpacing(12)
            self._empty_heading = QLabel(page)
            self._empty_heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self._empty_heading)
            message = QLabel('Open Engine Manager to install or uninstall engines. Restart after package changes.', page)
            message.setWordWrap(True)
            message.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(message)
            self._empty_detail = message
            manager_button = QPushButton('Engine Manager…', page)
            manager_button.clicked.connect(self.show_engine_manager)
            layout.addWidget(manager_button, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addStretch(1)
            self._empty_workspace = page
            self.engine_stack.addWidget(page)
        has_engines = bool(self.registry.specs() or self.discovery_issues)
        empty_status = 'No engine active' if has_engines else 'No engines installed'
        self._empty_heading.setText(empty_status)
        self._empty_detail.setText(
            'Open Engine Manager to inspect engine availability or install another engine. Restart after adding or removing engines.'
            if has_engines else
            'Open Engine Manager to install or uninstall engines. Restart after package changes.')
        self.engine_stack.setCurrentWidget(self._empty_workspace)
        self._replace_menus([self._empty_file_menu.menuAction()])
        self.statusBar().show()
        self.statusBar().showMessage(empty_status)
        self._sync_selection()

    def _replace_menus(self, actions):
        # Never detach, replace, clear or hide the native QMenuBar. In
        # particular, a desktop AppMenu must not see an empty root menu tree.
        empty = self._empty_file_menu.menuAction() in actions
        self._empty_file_menu.setEnabled(empty)
        self._empty_exit_action.setShortcut("Ctrl+Q" if empty else "")
        sources = {action.text(): action.menu() for action in actions}
        operation = next((menu for name, menu in sources.items()
                          if name not in ('&File', '&View', '&Help')), None)
        for target, source in ((self._host_file_menu, sources.get('&File')),
                               (self._host_view_menu, sources.get('&View')),
                               (self._host_operation_menu, operation),
                               (self._host_help_menu, sources.get('&Help'))):
            if target.isVisible():
                target.hide()
            if target is self._host_view_menu:
                entries = ([] if source is None else [self._view_separator, *source.actions()])
                self._menu_projections[target].project(self._view_source, entries=[self._selector_source.menuAction(), *entries])
                present = True
            elif target is self._host_help_menu:
                self._menu_projections[target].project(self._help_source, entries=self._help_actions(source))
                present = True
            else:
                self._menu_projections[target].project(source)
                present = source is not None
            if source is not None:
                target.setTitle(source.title())
            target.menuAction().setVisible(present)
            target.setEnabled(present)
        if self._shortcuts_dialog is not None:
            self._shortcuts_dialog.close()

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
        self.active_engine_id = engine_id
        spec = self._active_spec()
        self.setWindowTitle(f'{spec.name} {spec.version} — {APP_NAME} {APP_VERSION}')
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
        can_cycle = sum(self.registry.availability(spec.id).selectable for spec in self.registry.specs()) > 1
        self._previous_action.setEnabled(can_cycle)
        self._next_action.setEnabled(can_cycle)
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

    def _management_stores(self):
        # Preserve the same priority and physical-store deduplication as discovery.
        stores = {}
        for p in (user_engine_root(), application_engine_root()):
            stores.setdefault(p.resolve(), p.absolute())
        return tuple(stores.values())

    def install_engine_dialog(self):
        if self.shutting_down or self._confirming_shutdown:
            return
        parent = self._manager or self
        destination = (Path(self._manager_destination.currentData())
                       if self._manager is not None else user_engine_root())
        filename, _ = QFileDialog.getOpenFileName(parent, 'Install Engine', '', 'Engine ZIP (*.zip)')
        if not filename:
            return
        answer = QMessageBox.question(parent, APP_NAME,
            'Engines contain executable Python code. Only install an engine you trust.\n\n'
            f'Install this ZIP in {destination}?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            installed = install_engine(filename, destination,
                other_stores=tuple(p for p in self._management_stores() if p.resolve() != destination.resolve()))
        except Exception as exc:
            QMessageBox.warning(parent, APP_NAME, redact(f'Engine not installed: {exc}'))
            return
        if self._manager is not None:
            self._populate_engine_manager(select=installed.resolve())
        QMessageBox.information(parent, APP_NAME, f'Installed {installed.name}. Restart Felina Fetcher to use it.')

    def _manager_selected_path(self):
        item = self._manager_tree.currentItem()
        value = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        return Path(value) if value else None

    def _manager_busy(self, spec):
        workspace = self.registry.existing_workspace(spec.id)
        return workspace is not None and workspace.operation_active()

    def _update_manager_selection(self):
        if self._manager is None:
            return
        path = self._manager_selected_path()
        spec = self._manager_inventory.get(path)
        pending = path in self._pending_removals
        button = self._manager_uninstall
        button.setText('Cancel Uninstall' if pending else 'Uninstall…')
        busy = spec is not None and self._manager_busy(spec)
        button.setEnabled(not self.shutting_down and not self._confirming_shutdown
                          and (pending or (spec is not None and not busy)))
        button.setToolTip('Cancel scheduled removal' if pending else
                          'Stop the selected engine’s active operation first.' if busy else
                          'Select an intact engine package to uninstall. Rejected packages must be inspected manually.'
                          if spec is None else 'Remove the selected engine package, not its data or preferences.')

    def uninstall_engine_dialog(self):
        if self.shutting_down or self._confirming_shutdown or self._manager is None:
            return
        path = self._manager_selected_path()
        if path in self._pending_removals:
            del self._pending_removals[path]
            self._populate_engine_manager(select=path)
            return
        spec = self._manager_inventory.get(path)
        if spec is None or self._manager_busy(spec):
            return
        # Anything registered at startup stays on disk until the last local
        # controller has finalized; worker dispatch may re-open those files.
        registered = any(s.source_directory == path for s in self.registry.specs())
        timing = ('The package will be removed when this Felina Fetcher session exits safely.'
                  if registered else 'The package will be removed now.')
        answer = QMessageBox.question(self._manager, APP_NAME,
            f'Uninstall {spec.name} {spec.version}?\n\n{path}\n\n{timing}\n'
            'Close all other Felina Fetcher instances before proceeding. '
            'Downloaded content and preferences outside the engine package are kept.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes or self._manager_busy(spec):
            return
        if registered:
            self._pending_removals[path] = spec.fingerprint
        else:
            try:
                uninstall_engine(path, stores=self._management_stores(), fingerprint=spec.fingerprint)
            except Exception as exc:
                QMessageBox.warning(self._manager, APP_NAME, redact(f'Engine not uninstalled: {exc}'))
        self._populate_engine_manager(select=path)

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
            dialog.resize(840, 360)
            layout = QVBoxLayout(dialog)
            label = QLabel('Install, uninstall and inspect local engines. Restart after package changes. '
                           'Packages used by this session are removed on exit.', dialog)
            label.setWordWrap(True)
            layout.addWidget(label)
            self._manager_tree = QTreeWidget(dialog)
            self._manager_tree.setHeaderLabels(['Engine', 'Version', 'State', 'Location', 'Details'])
            self._manager_tree.setRootIsDecorated(False)
            self._manager_tree.setWordWrap(True)
            layout.addWidget(self._manager_tree)
            store_row = QHBoxLayout()
            store_row.addWidget(QLabel('Install to:', dialog))
            self._manager_destination = QComboBox(dialog)
            stores = self._management_stores()
            for index, store in enumerate(stores):
                self._manager_destination.addItem('User engines' if index == 0 else 'Application engines (portable)', str(store))
                self._manager_destination.setItemData(index, str(store), Qt.ItemDataRole.ToolTipRole)
            store_row.addWidget(self._manager_destination)
            store_row.addStretch(1)
            layout.addLayout(store_row)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)
            self._manager_install = buttons.addButton('Install…', QDialogButtonBox.ButtonRole.ActionRole)
            self._manager_uninstall = buttons.addButton('Uninstall…', QDialogButtonBox.ButtonRole.ActionRole)
            refresh = buttons.addButton('Refresh', QDialogButtonBox.ButtonRole.ActionRole)
            self._manager_install.clicked.connect(self.install_engine_dialog)
            self._manager_uninstall.clicked.connect(self.uninstall_engine_dialog)
            refresh.clicked.connect(self.refresh_engines)
            buttons.rejected.connect(dialog.hide)
            layout.addWidget(buttons)
            self._manager = dialog
            self._manager_tree.currentItemChanged.connect(lambda *_: self._update_manager_selection())
        self._populate_engine_manager()
        self._manager.show()
        self._manager.raise_()

    def _populate_engine_manager(self, select=None):
        if self._manager is None:
            return
        select = select or self._manager_selected_path()
        self._manager_inventory = {}
        tree = self._manager_tree
        tree.clear()
        registered = {s.source_directory: s for s in self.registry.specs()}
        claimed = set()
        for index, store in enumerate(self._management_stores()):
            issues = []
            specs = discover_specs(stores=(store,), issues=issues)
            location = 'User' if index == 0 else 'Application'
            for spec in specs:
                path = spec.source_directory
                self._manager_inventory[path] = spec
                prior = registered.get(path)
                if path in self._pending_removals:
                    state, detail = 'Uninstall on exit', 'Scheduled for removal after all workspaces finalize.'
                elif spec.source_package.casefold() in claimed:
                    state, detail = 'Shadowed', 'A higher-priority user package takes precedence.'
                elif prior is not None and prior.fingerprint == spec.fingerprint:
                    availability = self.registry.availability(prior.id)
                    state, detail = availability.state, redact(availability.detail)
                else:
                    state, detail = 'Restart required', 'Package installed or changed; restart to use it.'
                item = QTreeWidgetItem([spec.name, spec.version, state, location, detail])
                item.setIcon(0, QIcon(str(spec.logo)))
                item.setData(0, Qt.ItemDataRole.UserRole, str(path))
                item.setToolTip(4, detail + '\nProcessing foundation: ' + spec.foundation_version + '\nEngine package: ' + str(path))
                item.setToolTip(3, str(path))
                tree.addTopLevelItem(item)
                if path == select:
                    tree.setCurrentItem(item)
            for package, detail in issues:
                # Invalid preferred directory masks an identically named local package.
                tree.addTopLevelItem(QTreeWidgetItem([package, '', 'Discovery rejected', location, redact(detail)]))
            try:
                claimed.update(p.name.casefold() for p in store.iterdir()
                               if not p.name.startswith('.') and p.name != '__pycache__'
                               and (p.is_dir() or p.is_symlink()))
            except OSError:
                pass
        for column in range(4):
            tree.resizeColumnToContents(column)
        self._update_manager_selection()

    def _update_activity(self):
        for spec in self.registry.specs():
            workspace = self.registry.existing_workspace(spec.id)
            active = workspace is not None and workspace.operation_active()
            button = self._buttons[spec.id]
            label = spec.name + (' •' if active else '')
            if button.text() != label:
                button.setText(label)
        if self._manager is not None:
            self._update_manager_selection()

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
        QApplication.instance().removeEventFilter(self)
        if self._shortcuts_dialog is not None:
            self._shortcuts_dialog.close()
        for dialog in tuple(self._about_dialogs.values()):
            dialog.close()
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
        # No removal while a local worker/controller is still alive.
        failures = []
        for path, fingerprint in tuple(self._pending_removals.items()):
            try:
                uninstall_engine(path, stores=self._management_stores(), fingerprint=fingerprint)
            except Exception as exc:
                failures.append(f'{path}: {exc}')
        self._pending_removals.clear()
        if failures:
            detail = redact('Could not complete engine removal. Inspect the package and retry in Engine Manager.\n\n' + '\n'.join(failures))
            DIAGNOSTICS.stage(detail)
            QMessageBox.warning(self, APP_NAME, detail)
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

    def show_documentation(self, spec=None):
        readme = spec.documentation if spec and spec.documentation else PACKAGE / 'docs/README.md'
        if readme.is_file() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(readme))):
            return
        QMessageBox.information(self, APP_NAME, f'Could not open documentation: {readme}')

    def _active_spec(self):
        return next((spec for spec in self.registry.specs() if spec.id == self.active_engine_id), None)

    def open_github_repository(self, spec=None):
        QDesktopServices.openUrl(QUrl(spec.repository if spec else REPOSITORY))

    def report_an_issue(self, spec=None):
        QDesktopServices.openUrl(QUrl((spec.repository if spec else REPOSITORY) + '/issues'))

    def show_about(self, spec=None):
        key = spec.id if spec else 'felina-fetcher'
        existing = self._about_dialogs.get(key)
        if existing is not None:
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return existing
        if spec:
            name, version, icon, repository = spec.name, spec.version, spec.logo, spec.repository
            tagline = 'Felina Fetcher engine'
            description = 'An independently installed engine for the Felina Fetcher modular web harvesting workbench.'
            workspace = self.registry.existing_workspace(spec.id)
            settings = getattr(workspace, 'settings', None)
            config_file = settings.fileName() if isinstance(settings, QSettings) else getattr(workspace, 'config_file', 'Not declared by engine')
        else:
            name, version, icon, repository = APP_NAME, APP_VERSION, APP_ICON, REPOSITORY
            tagline = TAGLINE
            description = 'A desktop workbench for independently installed web harvesting engines. Compatible with Suite Pythoine as a single Extension.'
            config_file = self.config_file
        dialog = about_dialog(self, name, version, icon, tagline, description, repository, config_file)
        self._about_dialogs[key] = dialog
        dialog.finished.connect(lambda _result: self._about_dialogs.pop(key, None))
        dialog.show()
        return dialog

    def show_keyboard_shortcuts(self):
        if self._shortcuts_dialog is not None:
            self._shortcuts_dialog.show()
            self._shortcuts_dialog.raise_()
            self._shortcuts_dialog.activateWindow()
            return self._shortcuts_dialog
        dialog = shortcuts_dialog(self)
        self._shortcuts_dialog = dialog
        dialog.finished.connect(lambda _result: setattr(self, '_shortcuts_dialog', None))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        dialog.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        return dialog


def _run_host_smoke_test(app):
    """Exercise the actual installed subset; no live network operations."""
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(prefix='felina-host-smoke-') as directory:
        DIAGNOSTICS.stage('QT constructing main window')
        window = LindoMainWindow(directory)
        window.show()
        app.processEvents()
        ok = window.windowTitle().endswith(f'{APP_NAME} {APP_VERSION}') and window._engine_menu.menuAction() in window.menuBar().actions()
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
        ok = window._manager_tree.topLevelItemCount() >= (len(window.registry.specs()) + len(window.discovery_issues)) and ok and not window.discovery_issues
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
