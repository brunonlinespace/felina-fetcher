"""Framework-owned API 3 presentation, derived from the Qrawlina reference geometry."""
from __future__ import annotations
from pathlib import Path
import html
import re
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QIntValidator, QKeySequence
from PyQt6.QtWidgets import (QWidget, QFrame, QBoxLayout, QVBoxLayout, QHBoxLayout,
    QScrollArea, QLabel, QLineEdit, QComboBox, QCompleter, QCheckBox, QSpinBox,
    QToolButton, QSplitter, QTabWidget, QTreeWidget, QTableWidget,
    QAbstractItemView, QPlainTextEdit, QTextBrowser, QProgressBar, QSizePolicy,
    QStyle, QDialog, QDialogButtonBox, QMessageBox)
from ..core.engine_contract import EngineWorkspaceMixin
from ..core.workspace_spec import (MenuSpec, LAYOUTS, validate_workspace, validate_controller_members, choice_pairs)
SIDEBAR_MIN_WIDTH = 320
SIDEBAR_REVIEW_MIN_WIDTH = 420

class SourceLinkEdit(QLineEdit):
    """Website URL entry that accepts HTTP(S) links dragged from a browser."""

    linkDropped = pyqtSignal(str)

    def __init__(self, parent, normalize):
        super().__init__(parent)
        self.normalize = normalize

    def _website_link_from_mime(self, mime_data) -> str | None:
        candidates: list[str] = []
        if mime_data.hasUrls():
            candidates.extend(url.toString().strip() for url in mime_data.urls())
        if mime_data.hasText():
            text = mime_data.text().strip()
            if text:
                candidates.append(text)
                candidates.extend(
                    match.rstrip(".,;:)]}>'\"")
                    for match in re.findall(r"https?://\S+", text)
                )
        for candidate in candidates:
            try:
                return self.normalize(candidate)
            except (TypeError, ValueError):
                continue
        return None

    def dragEnterEvent(self, event) -> None:
        if self._website_link_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if self._website_link_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        url = self._website_link_from_mime(event.mimeData())
        if not url:
            event.ignore()
            return
        self.setText(url)
        self.setFocus()
        self.linkDropped.emit(url)
        event.acceptProposedAction()


class UniversalWorkspace(QWidget, EngineWorkspaceMixin):
    """One authoritative widget hierarchy for all API 3 engines."""
    def __init__(self, host, spec):
        super().__init__(host.engine_stack)
        self.host = host
        self.spec = spec
        self.layout_mode = 1
        self.sidebar_width = 320
        self.default_tab_key = spec.default_review or spec.review[0].key
        self.review_tab_order = [p.key for p in spec.review]
        self._restoring_settings = True
        self._initial_layout_finalized = False
        self._configuration_scrollbar_reserve = 0
        self.shortcuts_dialog = None
        self.download_folder = ""
        self._primary_controls = []
        self.initialize_controller(host)
        self._build_ui()
        self._connect_configuration_fields()
        self._restore_presentation_settings()
        self.restore_operational_settings()
        self._restoring_settings = False
        self.setAcceptDrops(bool(spec.source.normalize or spec.source.file_suffixes))
        QTimer.singleShot(0, self.apply_engine_geometry)

    def _callback(self, name):
        callback = getattr(self, name)
        if not callable(callback):
            raise TypeError(f"Invalid workspace callback: {name}")
        return callback

    def _register_actions(self):
        for spec in self.spec.actions:
            if hasattr(self, spec.key):
                raise ValueError(f"Action conflicts with workspace attribute: {spec.key}")
            callback = self._callback(spec.callback)
            if spec.arguments:
                callback = self._bound_action_callback(callback, spec.arguments)
            setattr(self, spec.key, self._action(spec.label, callback,
                                                  spec.shortcut or None, checkable=spec.checkable))
            if spec.additional_shortcuts:
                getattr(self, spec.key).setShortcuts([QKeySequence(key) for key in
                    (spec.shortcut, *spec.additional_shortcuts) if key])
        for spec in self.spec.action_groups:
            if hasattr(self, spec.key):
                raise ValueError(f"Action group conflicts with workspace attribute: {spec.key}")
            group = QActionGroup(self)
            group.setExclusive(True)
            actions = {}
            for value, key in spec.members:
                action = getattr(self, key)
                group.addAction(action)
                actions[value] = action
            setattr(self, spec.key, actions)

    @staticmethod
    def _bound_action_callback(callback, arguments):
        return lambda _checked=False: callback(*arguments)

    def _fill_menu(self, menu, spec):
        for entry in spec.entries:
            if entry is None:
                menu.addSeparator()
            elif isinstance(entry, MenuSpec):
                nested = menu.addMenu(entry.label)
                if entry.key:
                    setattr(self, entry.key, nested)
                self._fill_menu(nested, entry)
            else:
                menu.addAction(getattr(self, entry))

    def _make_file_menu(self):
        self.file_menu = self.add_engine_menu(self.spec.file_menu.label)
        self._fill_menu(self.file_menu, self.spec.file_menu)
        self.exit_action = self._action("Exit", self.host.close, "Ctrl+Q")
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.exit_action)

    def _make_operation_menu(self):
        self.operation_menu = self.add_engine_menu(self.spec.operation_menu.label)
        self._fill_menu(self.operation_menu, self.spec.operation_menu)

    def _build_ui(self) -> None:
        central = self
        central.setObjectName("universalWorkspace")
        self.main_layout = QVBoxLayout(central)
        self.main_layout.setContentsMargins(6, 6, 6, 6)
        self.main_layout.setSpacing(6)

        self.create_engine_menus()
        self._register_actions()
        self._make_file_menu()
        self._make_view_menu()
        self._make_operation_menu()
        self._make_help_menu()

        self._build_workflow_panel()
        self._build_log_panel()
        self._build_status_bar()

        # SOURCE and PROGRESS are permanent full-width zones. Only the middle
        # Configuration/Review workspace changes with View -> Layout.
        self.main_layout.addWidget(self.source_section, 0, Qt.AlignmentFlag.AlignTop)

        self.workspace_splitter = QSplitter(Qt.Orientation.Vertical, central)
        self.workspace_splitter.setObjectName("configurationReviewSplitter")
        self.workspace_splitter.setChildrenCollapsible(False)
        self.workspace_splitter.splitterMoved.connect(self._sidebar_splitter_moved)

        self.configuration_slot = QWidget(central)
        self.configuration_slot.setObjectName("configurationSlot")
        self.configuration_slot_layout = QVBoxLayout(self.configuration_slot)
        self.configuration_slot_layout.setContentsMargins(0, 0, 0, 0)
        self.configuration_slot_layout.setSpacing(0)
        self.configuration_slot_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.configuration_scroll = QScrollArea(self.configuration_slot)
        self.configuration_scroll.setObjectName("configurationScrollArea")
        self.configuration_scroll.setWidgetResizable(True)
        self.configuration_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.configuration_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.configuration_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.configuration_scroll.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.configuration_scroll.setWidget(self.configuration_panel)
        self.configuration_scroll.verticalScrollBar().rangeChanged.connect(
            self._configuration_scroll_range_changed
        )
        self.configuration_slot_layout.addWidget(self.configuration_scroll)

        self.workspace_splitter.addWidget(self.configuration_slot)
        self.workspace_splitter.addWidget(self.review_panel)
        self.main_layout.addWidget(self.workspace_splitter, 1)
        self.main_layout.addWidget(self.action_section, 0, Qt.AlignmentFlag.AlignBottom)


    def _build_workflow_panel(self) -> None:
        # SOURCE -----------------------------------------------------------------
        self.source_section = QFrame(self)
        self.source_section.setObjectName("workspaceSourceSection")
        self.source_section.setFrameShape(QFrame.Shape.StyledPanel)
        self.source_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        source_layout = QVBoxLayout(self.source_section)
        source_layout.setContentsMargins(8, 6, 8, 8)
        source_layout.setSpacing(4)
        source_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        source_layout.addWidget(self._section_heading("SOURCE", self.source_section))

        source_hint = QLabel(self.spec.source.label, self.source_section)
        source_hint.setObjectName("workflowFieldLabel")
        source = self.spec.source
        if source.selector_key:
            selector_row = QHBoxLayout()
            selector_row.addWidget(QLabel(source.selector_label, self.source_section))
            selector = QComboBox(self.source_section)
            selector.setEditable(True)
            selector.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            selector.setMinimumContentsLength(25)
            selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            selector.setAccessibleName(source.selector_label)
            completer = QCompleter(selector.model(), selector)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            selector.setCompleter(completer)
            setattr(self, source.selector_key, selector)
            self._primary_controls.append(selector)
            selector_row.addWidget(selector, 1)
            if source.selector_action:
                button = QToolButton(self.source_section)
                button.setDefaultAction(getattr(self, source.selector_action))
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
                self._primary_controls.append(button)
                selector_row.addWidget(button)
            source_layout.addLayout(selector_row)
        inline_source_label = bool(source.selector_key and not source.status_key)
        if source.status_key:
            hint_row = QHBoxLayout()
            hint_row.addWidget(source_hint, 1)
            source_status = QLabel("", self.source_section)
            source_status.setObjectName("sourceTypeLabel")
            hint_row.addWidget(source_status)
            setattr(self, source.status_key, source_status)
            source_layout.addLayout(hint_row)
        elif not inline_source_label:
            source_layout.addWidget(source_hint)
        edit = self._create_source_edit(self.source_section)
        edit.setObjectName(source.object_name)
        if source.on_submit:
            edit.returnPressed.connect(self._callback(source.on_submit))
        if source.on_drop and isinstance(edit, SourceLinkEdit):
            edit.linkDropped.connect(self._callback(source.on_drop))
        if source.change_callback:
            edit.textEdited.connect(self._callback(source.change_callback))
        if source.file_suffixes:
            edit.setAcceptDrops(False)
        edit.setToolTip(source.tooltip)
        edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        setattr(self, source.key, edit)
        self.source_input = edit
        self._primary_controls.append(edit)
        source_actions = tuple(filter(None, (source.browse_action, *source.additional_actions)))
        if source_actions or inline_source_label:
            source_row = QHBoxLayout()
            source_row.setContentsMargins(0, 0, 0, 0)
            if inline_source_label:
                source_row.addWidget(source_hint)
            source_row.addWidget(edit, 1)
            for key in source_actions:
                browse = QToolButton(self.source_section)
                browse.setDefaultAction(getattr(self, key))
                browse.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
                self._primary_controls.append(browse)
                source_row.addWidget(browse)
            source_layout.addLayout(source_row)
        else:
            source_layout.addWidget(edit)

        # CONFIGURATION ----------------------------------------------------------
        self.configuration_panel = QFrame(self)
        self.configuration_panel.setObjectName("workspaceConfigurationPanel")
        self.configuration_panel.setFrameShape(QFrame.Shape.StyledPanel)
        self.configuration_layout = QVBoxLayout(self.configuration_panel)
        self.configuration_layout.setContentsMargins(8, 6, 8, 8)
        self.configuration_layout.setSpacing(6)
        self.configuration_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.configuration_heading = self._section_heading("CONFIGURATION", self.configuration_panel)
        self.configuration_layout.addWidget(self.configuration_heading)

        self.configuration_sections_host = QWidget(self.configuration_panel)
        self.configuration_sections_layout = QBoxLayout(
            QBoxLayout.Direction.TopToBottom, self.configuration_sections_host
        )
        self.configuration_sections_layout.setContentsMargins(0, 0, 0, 0)
        self.configuration_sections_layout.setSpacing(8)
        self.configuration_sections_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.configuration_sections_host.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum
        )
        self.configuration_layout.addWidget(self.configuration_sections_host)
        self.configuration_layout.addStretch(1)

        # CRAWL options ----------------------------------------------------------
        self.output_section = QFrame(self.configuration_sections_host)
        self.output_section.setObjectName("configurationOptionsSection")
        self.output_section.setFrameShape(QFrame.Shape.NoFrame)
        self.output_layout = QVBoxLayout(self.output_section)
        self.output_layout.setContentsMargins(0, 0, 0, 0)
        self.output_layout.setSpacing(4)
        self.output_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.output_heading = self._section_heading(self.spec.configuration.heading, self.output_section)
        self.output_layout.addWidget(self.output_heading)

        self.output_controls_host = QWidget(self.output_section)
        self.output_controls_layout = QBoxLayout(
            QBoxLayout.Direction.LeftToRight, self.output_controls_host
        )
        self.output_controls_layout.setContentsMargins(0, 0, 0, 0)
        self.output_controls_layout.setSpacing(6)
        self.output_controls_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.output_layout.addWidget(self.output_controls_host)
        self.output_field_hosts: list[QWidget] = []

        def output_field(label_text: str) -> tuple[QWidget, QVBoxLayout]:
            host = QWidget(self.output_controls_host)
            host.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
            layout = QVBoxLayout(host)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(2)
            layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            field_label = QLabel(label_text, host)
            field_label.setObjectName("workflowFieldLabel")
            layout.addWidget(field_label)
            self.output_controls_layout.addWidget(host)
            self.output_field_hosts.append(host)
            return host, layout

        for field in self.spec.configuration.fields:
            field_host, field_layout = output_field(field.label)
            widget = self._make_field(field, field_host)
            setattr(self, field.key, widget)
            field_layout.addWidget(widget)
            self._primary_controls.append(widget)

        # SAVING -----------------------------------------------------------------
        self.destination_section = QFrame(self.configuration_sections_host)
        self.destination_section.setObjectName("configurationSavingSection")
        self.destination_section.setFrameShape(QFrame.Shape.NoFrame)
        self.destination_layout = QVBoxLayout(self.destination_section)
        self.destination_layout.setContentsMargins(0, 0, 0, 0)
        self.destination_layout.setSpacing(4)
        self.destination_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.destination_heading = self._section_heading("SAVING", self.destination_section)
        self.destination_layout.addWidget(self.destination_heading)

        self.destination_field_row = QWidget(self.destination_section)
        self.destination_field_row_layout = QHBoxLayout(self.destination_field_row)
        self.destination_field_row_layout.setContentsMargins(0, 0, 0, 0)
        self.destination_field_row_layout.setSpacing(4)
        self.destination_field_row_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.destination_field_label = QLabel(self.spec.configuration.destination_label, self.destination_field_row)
        self.destination_field_label.setObjectName("workflowFieldLabel")
        self.destination_field_row_layout.addWidget(self.destination_field_label)
        if self.spec.configuration.destination_edit_key:
            self.folder_display = QLineEdit(self.destination_field_row)
            self.folder_display.setPlaceholderText(self.spec.configuration.destination_label)
            self.folder_display.setAccessibleName(self.spec.configuration.destination_label)
            setattr(self, self.spec.configuration.destination_edit_key, self.folder_display)
            self._primary_controls.append(self.folder_display)
        else:
            self.folder_display = QLabel(self.destination_field_row)
            self.folder_display.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.folder_display.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.folder_display.setObjectName("downloadFolderDisplay")
        self.destination_field_row_layout.addWidget(self.folder_display, 1)
        if self.spec.configuration.destination_edit_key:
            self.destination_edit_row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
            self.destination_edit_row.setContentsMargins(0, 0, 0, 0)
            self.destination_edit_row.setSpacing(4)
            self.destination_edit_row.addWidget(self.destination_field_row, 1)
            self.destination_layout.addLayout(self.destination_edit_row)
        else:
            self.destination_layout.addWidget(self.destination_field_row)

        self.destination_buttons_host = QWidget(self.destination_section)
        self.destination_buttons_layout = QBoxLayout(
            QBoxLayout.Direction.LeftToRight, self.destination_buttons_host
        )
        self.destination_buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.destination_buttons_layout.setSpacing(4)
        self.destination_buttons_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        if self.spec.configuration.destination_edit_key:
            self.destination_edit_row.addWidget(self.destination_buttons_host)
        else:
            self.destination_layout.addWidget(self.destination_buttons_host)
        self.open_folder_button = QToolButton(self.destination_buttons_host)
        self.open_folder_button.setDefaultAction(getattr(self, self.spec.configuration.folder_actions[0]))
        self.open_folder_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.destination_buttons_layout.addWidget(self.open_folder_button)
        self.choose_folder_button = QToolButton(self.destination_buttons_host)
        self.choose_folder_button.setDefaultAction(getattr(self, self.spec.configuration.folder_actions[1]))
        self.choose_folder_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.destination_buttons_layout.addWidget(self.choose_folder_button)

        # LOGS sidebar convenience ----------------------------------------------
        self.logs_section = QFrame(self.configuration_sections_host)
        self.logs_section.setObjectName("configurationLogsSection")
        self.logs_section.setFrameShape(QFrame.Shape.StyledPanel)
        self.logs_layout = QVBoxLayout(self.logs_section)
        self.logs_layout.setContentsMargins(8, 6, 8, 8)
        self.logs_layout.setSpacing(4)
        self.logs_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.logs_heading = self._section_heading(self.spec.configuration.auxiliary_heading, self.logs_section)
        self.logs_layout.addWidget(self.logs_heading)
        self.logs_buttons_host = QWidget(self.logs_section)
        self.logs_buttons_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, self.logs_buttons_host)
        self.logs_buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.logs_buttons_layout.setSpacing(4)
        self.logs_buttons_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.logs_layout.addWidget(self.logs_buttons_host)
        self.clear_log_button = None
        if self.spec.configuration.clear_action:
            self.clear_log_button = QToolButton(self.logs_buttons_host)
            self.clear_log_button.setDefaultAction(getattr(self, self.spec.configuration.clear_action))
            self.clear_log_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            self.logs_buttons_layout.addWidget(self.clear_log_button)
        self.export_log_button = QToolButton(self.logs_buttons_host)
        self.export_log_button.setText(self.spec.configuration.export_label)
        self.export_log_button.setMenu(getattr(self, self.spec.configuration.export_menu))
        self.export_log_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.export_log_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.logs_buttons_layout.addWidget(self.export_log_button)

        self.configuration_sections_layout.addWidget(self.output_section)
        self.configuration_sections_layout.addWidget(self.destination_section)
        self.configuration_sections_layout.addWidget(self.logs_section)
        self._sync_folder_display()

        # PROGRESS ---------------------------------------------------------------
        self.action_section = QFrame(self)
        self.action_section.setObjectName("workspaceActionStrip")
        self.action_section.setFrameShape(QFrame.Shape.StyledPanel)
        self.action_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        action_layout = QVBoxLayout(self.action_section)
        action_layout.setContentsMargins(8, 6, 8, 6)
        action_layout.setSpacing(4)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.progress_heading = self._section_heading("PROGRESS", self.action_section)
        action_layout.addWidget(self.progress_heading)
        self.progress_controls_host = QWidget(self.action_section)
        self.progress_controls_layout = QHBoxLayout(self.progress_controls_host)
        self.progress_controls_layout.setContentsMargins(0, 0, 0, 0)
        self.progress_controls_layout.setSpacing(8)
        self.progress_controls_layout.setAlignment(Qt.AlignmentFlag.AlignBottom)
        action_layout.addWidget(self.progress_controls_host)
        self.busy_bar = QProgressBar(self.progress_controls_host)
        self.busy_bar.setObjectName("workspaceProgressBar")
        self.busy_bar.setTextVisible(self.spec.progress_text_visible)
        self.busy_bar.setRange(0, 1)
        self.busy_bar.setValue(0)
        self.busy_bar.setMaximumHeight(18)
        self.busy_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.progress_controls_layout.addWidget(self.busy_bar, 1)
        for key in self.spec.secondary_actions:
            button = QToolButton(self.progress_controls_host)
            button.setDefaultAction(getattr(self, key))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            self._primary_controls.append(button)
            self.progress_controls_layout.addWidget(button)
        self.primary_toggle_button = QToolButton(self.progress_controls_host)
        self.primary_toggle_button.setObjectName("workspaceStartStopButton")
        self.primary_toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.primary_toggle_button.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        self.primary_toggle_button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.primary_toggle_button.setMinimumWidth(135)
        self.primary_toggle_button.setPopupMode(QToolButton.ToolButtonPopupMode.DelayedPopup)
        self.primary_toggle_button.setMenu(None)
        self.primary_toggle_button.setStyleSheet(
            "QToolButton#workspaceStartStopButton::menu-indicator { image: none; width: 0px; }"
        )
        self.progress_controls_layout.addWidget(self.primary_toggle_button)
        self._sync_primary_toggle_button(False)
        self._normalise_primary_control_sizes()



    def _create_source_edit(self, parent):
        source = self.spec.source
        edit = SourceLinkEdit(parent, self._callback(source.normalize)) if source.normalize else QLineEdit(parent)
        edit.setPlaceholderText(source.placeholder)
        edit.setClearButtonEnabled(True)
        return edit

    def _make_field(self, field, parent):
        if field.kind in ("choice", "integer_choice"):
            widget = QComboBox(parent)
            if field.kind == "integer_choice":
                widget.addItems([str(v) for v in field.choices])
            else:
                self.set_choice_items(widget, field.choices)
            if field.kind == "integer_choice":
                widget.setEditable(True)
                widget.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                entry = widget.lineEdit()
                entry.setValidator(QIntValidator(field.minimum, field.maximum, widget))
                entry.setAlignment(Qt.AlignmentFlag.AlignCenter)
                entry.setMaxLength(max(len(str(field.minimum)), len(str(field.maximum))))
            widget.setMinimumWidth(110)
        elif field.kind == "integer":
            widget = QSpinBox(parent)
            widget.setRange(field.minimum, field.maximum)
            widget.setSuffix(field.suffix)
        elif field.kind == "check":
            widget = QCheckBox(parent)
        elif field.kind == "text":
            widget = QLineEdit(parent)
        elif field.kind == "action":
            widget = QToolButton(parent)
            widget.setDefaultAction(getattr(self, field.action))
            widget.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        else:
            raise ValueError(f"Unsupported field: {field.kind}")
        widget.setObjectName(field.object_name or field.key)
        widget.setAccessibleName(field.label)
        widget.setToolTip(field.tooltip)
        return widget

    @staticmethod
    def set_choice_value(widget, value):
        index = widget.findData(value)
        if index >= 0:
            widget.setCurrentIndex(index)

    @staticmethod
    def set_choice_items(widget, choices, selected=None):
        """Replace dynamic choices as one operation, without transient notifications."""
        pairs = tuple(choice_pairs(choices))
        blocked = widget.blockSignals(True)
        try:
            widget.clear()
            for label, value in pairs:
                widget.addItem(label, value)
            if selected is not None:
                index = widget.findData(selected)
                if index >= 0:
                    widget.setCurrentIndex(index)
        finally:
            widget.blockSignals(blocked)

    def _connect_configuration_fields(self):
        # No controller callbacks before all fields, menus and review pages exist.
        source = self.spec.source
        if source.text_changed_callback:
            self.source_input.textChanged.connect(self._callback(source.text_changed_callback))
        if source.selector_key:
            selector = getattr(self, source.selector_key)
            if source.selector_activated:
                selector.activated.connect(self._callback(source.selector_activated))
            if source.selector_submit:
                selector.lineEdit().returnPressed.connect(self._callback(source.selector_submit))
        if self.spec.review_search_callback:
            getattr(self, self.spec.review_search_key).textChanged.connect(
                self._callback(self.spec.review_search_callback))
        if self.spec.review_changed_callback:
            self.log_tabs.currentChanged.connect(self._callback(self.spec.review_changed_callback))
        for page in self.spec.review:
            if page.selection_callback:
                getattr(self, page.widget_key).itemSelectionChanged.connect(self._callback(page.selection_callback))
        for field in self.spec.configuration.fields:
            if not field.change_callback:
                continue
            widget = getattr(self, field.key)
            signal = {"choice": "currentIndexChanged", "integer_choice": "currentTextChanged",
                      "integer": "valueChanged", "check": "toggled", "text": "textChanged"}.get(field.kind)
            if signal is None:
                raise ValueError(f"No change signal for {field.kind}")
            getattr(widget, signal).connect(self._callback(field.change_callback))

    def _build_log_panel(self) -> None:
        self.review_panel = QFrame(self)
        self.review_panel.setObjectName("workspaceReviewPanel")
        self.review_panel.setFrameShape(QFrame.Shape.StyledPanel)
        review_layout = QVBoxLayout(self.review_panel)
        review_layout.setContentsMargins(8, 8, 8, 8)
        review_layout.setSpacing(6)
        self.review_heading = self._section_heading("REVIEW", self.review_panel)
        review_layout.addWidget(self.review_heading)

        review_header_row = QHBoxLayout() if self.spec.review_heading_key and self.spec.review_search_key else None
        if self.spec.review_heading_key:
            heading = QLabel(self.spec.review_heading_text, self.review_panel)
            heading.setTextFormat(Qt.TextFormat.PlainText)
            heading.setWordWrap(True)
            heading.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            setattr(self, self.spec.review_heading_key, heading)
            if review_header_row is not None:
                review_header_row.addWidget(heading, 1)
            else:
                review_layout.addWidget(heading)
        if self.spec.review_search_key:
            search = QLineEdit(self.review_panel)
            search.setObjectName(self.spec.review_search_key)
            search.setPlaceholderText(self.spec.review_search_placeholder)
            search.setClearButtonEnabled(True)
            setattr(self, self.spec.review_search_key, search)
            if review_header_row is not None:
                review_header_row.addWidget(search, 1)
                review_layout.addLayout(review_header_row)
            else:
                review_layout.addWidget(search)
        self.log_tabs = QTabWidget(self.review_panel)
        self.log_tabs.setObjectName("workspaceReviewTabs")
        self.log_tabs.setMovable(True)
        self.log_tabs.tabBar().tabMoved.connect(self._review_tab_moved)
        review_layout.addWidget(self.log_tabs, 1)

        self.review_pages = {}
        for page in self.spec.review:
            if page.kind == "log":
                widget = QPlainTextEdit(self.log_tabs)
                widget.setReadOnly(True)
                widget.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
                widget.setPlaceholderText(page.placeholder)
                widget.document().setMaximumBlockCount(5000)
                if self.spec.source.file_suffixes:
                    widget.setAcceptDrops(False)
                setattr(self, page.widget_key, widget)
            else:
                widget = QWidget(self.log_tabs)
                page_layout = QVBoxLayout(widget)
                page_layout.setContentsMargins(0, 0, 0, 0)
                page_layout.setSpacing(4)
                if page.search_key:
                    search = QLineEdit(widget)
                    search.setObjectName(page.search_object_name or page.search_key)
                    search.setPlaceholderText(page.search_placeholder)
                    search.setClearButtonEnabled(True)
                    if self.spec.source.file_suffixes:
                        search.setAcceptDrops(False)
                    if page.search_callback:
                        search.textChanged.connect(self._callback(page.search_callback))
                    setattr(self, page.search_key, search)
                    page_layout.addWidget(search)
                results = QTreeWidget(widget) if page.kind == "tree" else QTableWidget(widget)
                results.setObjectName(page.object_name or page.widget_key)
                results.setColumnCount(len(page.columns))
                if page.kind == "tree":
                    results.setHeaderLabels(list(page.columns))
                    results.setUniformRowHeights(True)
                    results.setRootIsDecorated(not page.flat_tree)
                    results.setAllColumnsShowFocus(page.all_columns_focus)
                else:
                    results.setHorizontalHeaderLabels(list(page.columns))
                    results.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
                results.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
                results.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection if
                    page.extended_selection else QAbstractItemView.SelectionMode.SingleSelection)
                results.setAlternatingRowColors(page.alternating_rows)
                if page.double_click_callback:
                    results.itemDoubleClicked.connect(self._callback(page.double_click_callback))
                results.setSortingEnabled(page.sorting_enabled)
                if self.spec.source.file_suffixes:
                    results.setAcceptDrops(False)
                if page.context_callback:
                    results.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                    callback = self._callback(page.context_callback)
                    results.customContextMenuRequested.connect(
                        lambda point, tree=results, handler=callback: handler(tree, point))
                if page.sorting_enabled and page.columns:
                    results.sortItems(0, Qt.SortOrder.AscendingOrder)
                for i, width in enumerate(page.widths):
                    results.setColumnWidth(i, width)
                setattr(self, page.widget_key, results)
                if page.preview:
                    split = QSplitter(Qt.Orientation.Vertical, widget)
                    split.setChildrenCollapsible(False)
                    split.addWidget(results)
                    if page.preview.plain_text:
                        preview = QPlainTextEdit(split)
                        preview.setReadOnly(True)
                        preview.document().setMaximumBlockCount(page.preview.maximum_blocks)
                        preview.setMinimumHeight(46)
                        results.setMinimumHeight(60)
                    else:
                        preview = QTextBrowser(split)
                        preview.setOpenExternalLinks(page.preview.external_links)
                    preview.setPlaceholderText(page.preview.placeholder)
                    split.addWidget(preview)
                    split.setStretchFactor(0, page.preview.stretch_factors[0])
                    split.setStretchFactor(1, page.preview.stretch_factors[1])
                    setattr(self, page.preview.key, preview)
                    if page.preview.selection_callback:
                        results.itemSelectionChanged.connect(self._callback(page.preview.selection_callback))
                    page_layout.addWidget(split, 1)
                else:
                    page_layout.addWidget(results, 1)
            self.review_pages[page.key] = widget
            self.log_tabs.addTab(widget, page.label)

    def _build_status_bar(self):
        status = self.create_engine_status()
        self.status_message = QLabel("Ready", status)
        status.addWidget(self.status_message, 1)
        for field in self.spec.status:
            label = QLabel(field.text, status)
            setattr(self, field.key, label)
            status.addPermanentWidget(label)

    def _make_view_menu(self) -> None:
        self.view_menu = self.add_engine_menu("&View")
        self.show_configuration_action = self._action(
            "Configuration", self.toggle_configuration, "Ctrl+Alt+C", checkable=True
        )
        self.show_configuration_action.setChecked(True)
        self.show_review_action = self._action("Review", self.toggle_review, "Ctrl+Alt+R", checkable=True)
        self.show_review_action.setChecked(True)
        self.show_status_action = self._action("Status Bar", self.toggle_status_bar, "Ctrl+Alt+S", checkable=True)
        self.show_status_action.setChecked(True)
        self.view_menu.addAction(self.show_configuration_action)
        self.view_menu.addAction(self.show_review_action)
        self.view_menu.addAction(self.show_status_action)
        self.view_menu.addSeparator()

        default_menu = self.view_menu.addMenu("Default Review")
        self.default_tab_action_group = QActionGroup(self)
        self.default_tab_action_group.setExclusive(True)
        self.default_tab_actions: dict[str, QAction] = {}
        for page in self.spec.review:
            key, label = page.key, page.label
            action = self._new_engine_action(label, checkable=True)
            action.triggered.connect(lambda _checked=False, selected=key: self.set_default_tab(selected))
            self.default_tab_action_group.addAction(action)
            default_menu.addAction(action)
            self.default_tab_actions[key] = action
        self.default_tab_actions[self.default_tab_key].setChecked(True)

        layout_menu = self.view_menu.addMenu("Layout")
        self.layout_action_group = QActionGroup(self)
        self.layout_action_group.setExclusive(True)
        self.layout_actions: dict[int, QAction] = {}
        for mode, label, shortcut in LAYOUTS:
            action = self._new_engine_action(f"Configuration — {label}", checkable=True)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(lambda _checked=False, selected=mode: self.set_layout_mode(selected))
            self.layout_action_group.addAction(action)
            layout_menu.addAction(action)
            self.layout_actions[mode] = action
        self.layout_actions[1].setChecked(True)
        if self.spec.view_entries:
            self.view_menu.addSeparator()
            for key in self.spec.view_entries:
                self.view_menu.addAction(getattr(self, key))


    def _make_help_menu(self) -> None:
        self.help_menu = self.add_engine_menu("&Help")
        self.documentation_action = self._action("Documentation", self.host.show_documentation, "F1")
        self.shortcuts_action = self._action("Keyboard Shortcuts", self.show_keyboard_shortcuts, "Ctrl+Shift+/")
        self.github_action = self._action("GitHub Repository", self.host.open_github_repository)
        self.issue_action = self._action("Report an Issue", self.host.report_an_issue)
        self.about_action = self._action(f"About {self.host.application_name}", self.host.show_about)
        self.about_action.setMenuRole(QAction.MenuRole.AboutRole)
        self.help_menu.addAction(self.documentation_action)
        self.help_menu.addSeparator()
        self.help_menu.addAction(self.shortcuts_action)
        self.help_menu.addSeparator()
        self.help_menu.addAction(self.github_action)
        self.help_menu.addAction(self.issue_action)
        self.help_menu.addSeparator()
        if self.spec.help_entries:
            self._fill_menu(self.help_menu, MenuSpec("", self.spec.help_entries))
        self.help_menu.addAction(self.about_action)


    def dragEnterEvent(self, event) -> None:
        if self._drag_source(event):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)


    def dragMoveEvent(self, event) -> None:
        if self._drag_source(event):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)


    def dropEvent(self, event) -> None:
        url = self._drag_source(event)
        if not url:
            super().dropEvent(event)
            return
        if self.spec.source.file_suffixes:
            self._callback(self.spec.source.files_callback)(url)
        else:
            self.source_input.setText(url)
            self.source_input.setFocus()
            self._callback(self.spec.source.on_drop)(url) if self.spec.source.on_drop else None
        event.acceptProposedAction()


    def show_source_dialog(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(self._dialog_title("Source"))
        dialog.setWindowIcon(self.windowIcon())
        dialog.setMinimumWidth(520)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(8)
        label = QLabel(self.spec.source.label, dialog)
        label.setObjectName("workflowFieldLabel")
        layout.addWidget(label)
        if self.spec.source.normalize_dialog:
            source_edit = self._create_source_edit(dialog)
        else:
            source_edit = QLineEdit(dialog)
            source_edit.setPlaceholderText(self.spec.source.placeholder)
            source_edit.setClearButtonEnabled(True)
        source_edit.setText(self.source_input.text())
        source_edit.selectAll()
        layout.addWidget(source_edit)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog,
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        source_edit.returnPressed.connect(dialog.accept)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            text = source_edit.text().strip()
            try:
                text = self._callback(self.spec.source.normalize)(text) if text and self.spec.source.normalize and self.spec.source.normalize_dialog else text
            except ValueError as exc:
                QMessageBox.warning(self, self._dialog_title("Source"), str(exc))
                return
            self.source_input.setText(text)
            self.source_input.setFocus()
            self._save_settings()


    def _drag_source(self, event):
        source = self.spec.source
        if source.file_suffixes:
            if self.host.shutting_down or (source.files_available_callback and
                                           not self._callback(source.files_available_callback)()):
                return None
            urls = event.mimeData().urls()
            if not urls or not all(url.isLocalFile() for url in urls):
                return None
            paths = tuple(Path(url.toLocalFile()) for url in urls)
            return paths if all(path.suffix.lower() in source.file_suffixes for path in paths) else None
        return self.source_input._website_link_from_mime(event.mimeData()) if isinstance(self.source_input, SourceLinkEdit) else None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.on_workspace_shown()
        if self._initial_layout_finalized:
            return
        self._initial_layout_finalized = True
        QTimer.singleShot(0, self._finalize_initial_layout_geometry)


    def _finalize_initial_layout_geometry(self) -> None:
        if not self.isVisible():
            return
        for widget in (
            self.source_section,
            self.configuration_panel,
            self.configuration_slot,
            self.review_panel,
            self.action_section,
            self.workspace_splitter,
        ):
            widget.ensurePolished()
            widget.updateGeometry()
        for layout in (
            self.main_layout,
            self.configuration_layout,
            self.configuration_sections_layout,
            self.output_layout,
            self.output_controls_layout,
            self.destination_layout,
            self.destination_field_row_layout,
            self.destination_buttons_layout,
        ):
            layout.invalidate()
            layout.activate()
        self.apply_layout_mode()
        self.updateGeometry()
        self.layout().activate()
        self._update_adaptive_window_constraints(compact=not self.show_review_action.isChecked())


    def _normalise_primary_control_sizes(self):
        controls = [*self._primary_controls, self.open_folder_button, self.choose_folder_button,
                    self.clear_log_button, self.export_log_button, self.primary_toggle_button]
        controls = [widget for widget in controls if widget is not None]
        control_height = max(30, *(widget.sizeHint().height() for widget in controls))
        for control in controls:
            control.setMinimumHeight(control_height)
            control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _configuration_natural_height(self) -> int:
        self.configuration_panel.ensurePolished()
        for layout in (
            self.configuration_layout,
            self.configuration_sections_layout,
            self.output_layout,
            self.output_controls_layout,
            self.destination_layout,
            self.destination_field_row_layout,
            self.destination_buttons_layout,
        ):
            layout.invalidate()
            layout.activate()
        return max(
            1,
            self.configuration_panel.minimumSizeHint().height(),
            self.configuration_panel.sizeHint().height(),
        )


    def apply_engine_geometry(self):
        self._update_adaptive_window_constraints(compact=not self.show_review_action.isChecked())


    def _update_adaptive_window_constraints(self, *, compact: bool = False) -> None:
        if not self._engine_active:
            return
        if not hasattr(self, "source_section"):
            return
        configuration_visible = self.show_configuration_action.isChecked()
        review_visible = self.show_review_action.isChecked()
        sidebar = self.layout_mode in (3, 4)
        if configuration_visible and not sidebar:
            self.configuration_layout.activate()
            natural_width = self.configuration_panel.minimumSizeHint().width() + 36
            minimum_width = max(700, min(1080, natural_width))
        elif configuration_visible and sidebar and review_visible:
            minimum_width = 660
        else:
            minimum_width = 560

        if self.spec.source.additional_actions or self.spec.secondary_actions:
            minimum_width = max(minimum_width, self.source_section.minimumSizeHint().width() + 12,
                                self.action_section.minimumSizeHint().width() + 12)
        menu_h = self.host.menuBar().sizeHint().height()
        source_h = max(1, self.source_section.sizeHint().height())
        action_h = max(1, self.action_section.sizeHint().height())
        status_h = self.host.statusBar().sizeHint().height() if not self.host.statusBar().isHidden() else 0
        selector_h = self.host.engine_selector_height()
        chrome_h = menu_h + selector_h + source_h + action_h + status_h + 34
        config_h = self._configuration_natural_height() if configuration_visible else 0
        middle_min = target_middle = 0
        review_minimum = self._review_minimum_height()
        if sidebar:
            if configuration_visible or review_visible:
                middle_min = max(190, review_minimum) if review_visible else 190
                target_middle = 360 if review_visible else min(460, max(280, config_h))
        else:
            review_min = review_minimum if review_visible else 0
            splitter_gap = self.workspace_splitter.handleWidth() if configuration_visible and review_visible else 0
            config_min = min(config_h, 42) if review_visible and self._has_plain_preview() else config_h
            middle_min = config_min + review_min + splitter_gap
            target_middle = (
                config_h + max(280, review_min) + splitter_gap if review_visible else config_h
            )
        minimum_h = chrome_h + middle_min
        target_h = chrome_h + target_middle
        central_min_h = self.minimumSizeHint().height()
        minimum_h = max(minimum_h, menu_h + selector_h + status_h + central_min_h)
        target_h = max(target_h, minimum_h)
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            minimum_width = min(minimum_width, max(480, available.width() - 40))
            available_h = max(260, available.height() - 40)
            minimum_h = min(minimum_h, available_h)
            target_h = min(max(minimum_h, target_h), available_h)
        self.host.setMinimumSize(int(minimum_width), int(max(220, minimum_h)))
        if self.host.isMaximized() or self.host.isFullScreen():
            QTimer.singleShot(0, self._apply_workspace_splitter_sizes)
            return
        current = self.host.size()
        target_width = max(current.width(), self.host.minimumWidth())
        if compact:
            self.host.resize(target_width, int(max(self.host.minimumHeight(), target_h)))
        elif current.height() < self.host.minimumHeight():
            self.host.resize(target_width, self.host.minimumHeight())
        QTimer.singleShot(0, self._apply_workspace_splitter_sizes)


    def set_layout_mode(self, mode: int) -> None:
        if mode not in (1, 2, 3, 4):
            mode = 1
        self.layout_mode = mode
        action = self.layout_actions.get(mode)
        if action is not None and not action.isChecked():
            action.setChecked(True)
        self.apply_layout_mode()
        self._save_settings()
        QTimer.singleShot(0, self.apply_engine_geometry)


    def toggle_configuration(self, *_args) -> None:
        self.apply_layout_mode()
        self._save_settings()
        QTimer.singleShot(0, self.apply_engine_geometry)


    def toggle_review(self, *_args) -> None:
        self.apply_layout_mode()
        self._save_settings()
        QTimer.singleShot(0, self.apply_engine_geometry)


    def toggle_status_bar(self, *_args) -> None:
        self.set_engine_status_visibility(self.show_status_action.isChecked())
        self._save_settings()
        QTimer.singleShot(0, self.apply_engine_geometry)


    def _configuration_scroll_range_changed(self, minimum: int, maximum: int) -> None:
        self._sync_configuration_scrollbar_reserve(maximum > minimum)


    def _sync_configuration_scrollbar_reserve(self, scrollbar_needed: bool | None = None) -> None:
        sidebar = self.layout_mode in (3, 4)
        bar = self.configuration_scroll.verticalScrollBar()
        if scrollbar_needed is None:
            scrollbar_needed = bar.maximum() > bar.minimum()
        reserve = 0
        if (sidebar or self._has_plain_preview()) and self.configuration_scroll.isVisible() and scrollbar_needed:
            style_extent = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
            reserve = max(0, style_extent, bar.sizeHint().width()) + 6
        if reserve == self._configuration_scrollbar_reserve:
            return
        self._configuration_scrollbar_reserve = reserve
        self.configuration_layout.setContentsMargins(8, 6, 8 + reserve, 8)
        self.configuration_layout.invalidate()
        self.configuration_panel.updateGeometry()


    def _set_configuration_container(self, sidebar: bool) -> None:
        if self._has_plain_preview():
            self.configuration_slot_layout.setAlignment(Qt.AlignmentFlag(0))
        if sidebar or self._has_plain_preview():
            if self.configuration_scroll.widget() is not self.configuration_panel:
                self.configuration_slot_layout.removeWidget(self.configuration_panel)
                self.configuration_scroll.setWidget(self.configuration_panel)
            self.configuration_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            self.configuration_scroll.show()
            QTimer.singleShot(0, self._sync_configuration_scrollbar_reserve)
            self.configuration_slot.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            self.configuration_scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored if not sidebar else QSizePolicy.Policy.Expanding)
            self.configuration_slot.setMinimumHeight(0)
            self.configuration_slot.setMaximumHeight(16777215)
        else:
            if self.configuration_scroll.widget() is self.configuration_panel:
                panel = self.configuration_scroll.takeWidget()
                if panel is not None:
                    self.configuration_slot_layout.addWidget(panel)
            self.configuration_scroll.hide()
            self._sync_configuration_scrollbar_reserve(False)
            self.configuration_panel.show()
            self.configuration_slot.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)


    def _set_configuration_reflow(self, sidebar: bool) -> None:
        self.configuration_sections_layout.setDirection(QBoxLayout.Direction.TopToBottom)
        self.output_controls_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if sidebar else QBoxLayout.Direction.LeftToRight
        )
        self.destination_buttons_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if sidebar else QBoxLayout.Direction.LeftToRight
        )
        self.logs_buttons_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if sidebar else QBoxLayout.Direction.LeftToRight
        )
        self.configuration_heading.setVisible(not sidebar)
        self.output_heading.setVisible(sidebar)
        self.destination_heading.setVisible(sidebar)
        editable_destination = bool(self.spec.configuration.destination_edit_key)
        self.destination_field_label.setVisible(not sidebar or editable_destination)
        if editable_destination:
            self.destination_edit_row.setDirection(
                QBoxLayout.Direction.TopToBottom if sidebar else QBoxLayout.Direction.LeftToRight)
        self.destination_field_row_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if sidebar and editable_destination else QBoxLayout.Direction.LeftToRight)
        self.logs_section.setVisible(sidebar)
        self.folder_display.setMinimumWidth(0)
        self.folder_display.setMaximumHeight(16777215)
        if not editable_destination:
            self.folder_display.setWordWrap(sidebar)
            self.folder_display.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            self.folder_display.setSizePolicy(
                QSizePolicy.Policy.Expanding if sidebar else QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Preferred,
            )
        self.destination_field_row.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._sync_folder_display()
        if sidebar:
            self.output_section.setFrameShape(QFrame.Shape.StyledPanel)
            self.destination_section.setFrameShape(QFrame.Shape.StyledPanel)
            self.logs_section.setFrameShape(QFrame.Shape.StyledPanel)
            self.output_layout.setContentsMargins(8, 6, 8, 8)
            self.destination_layout.setContentsMargins(8, 6, 8, 8)
            self.logs_layout.setContentsMargins(8, 6, 8, 8)
            self.configuration_panel.setMinimumWidth(0)
            self.configuration_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            sidebar_min = self._sidebar_minimum_width()
            self.configuration_slot.setMinimumWidth(sidebar_min)
            self.configuration_slot.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            self.configuration_scroll.setMinimumWidth(sidebar_min)
            self.configuration_scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            self.review_panel.setMinimumWidth(360)
            self.output_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
            self.destination_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self.logs_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        else:
            self.output_section.setFrameShape(QFrame.Shape.NoFrame)
            self.destination_section.setFrameShape(QFrame.Shape.NoFrame)
            self.output_layout.setContentsMargins(0, 0, 0, 0)
            self.destination_layout.setContentsMargins(0, 0, 0, 0)
            self.configuration_panel.setMinimumWidth(0)
            self.configuration_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            self.configuration_slot.setMinimumWidth(0)
            self.configuration_slot.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
            self.review_panel.setMinimumWidth(0)
            self.output_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
            self.destination_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        for index in range(len(self.output_field_hosts)):
            self.output_controls_layout.setStretch(index, 0 if sidebar else 1)
        for layout in (
            self.configuration_layout,
            self.configuration_sections_layout,
            self.output_controls_layout,
            self.destination_buttons_layout,
            self.logs_buttons_layout,
        ):
            layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.configuration_panel.setMinimumHeight(0)
        self.configuration_layout.activate()
        self.configuration_panel.setMinimumHeight(max(1, self.configuration_layout.sizeHint().height()))
        if sidebar:
            QTimer.singleShot(0, self._sync_configuration_scrollbar_reserve)


    def _has_plain_preview(self) -> bool:
        return any(p.preview and p.preview.plain_text for p in self.spec.review)

    def _review_minimum_height(self) -> int:
        # Plain-text split previews have an explicit usable floor; retain the
        # historical compact minimum for existing review declarations.
        if self._has_plain_preview():
            return max(170, self.review_panel.minimumSizeHint().height())
        return 170

    def apply_layout_mode(self) -> None:
        sidebar = self.layout_mode in (3, 4)
        self._set_configuration_container(sidebar)
        self._set_configuration_reflow(sidebar)
        if sidebar:
            self.workspace_splitter.setOrientation(Qt.Orientation.Horizontal)
            self.workspace_splitter.setHandleWidth(6)
            if self.layout_mode == 3:
                self._put_splitter_widgets(self.configuration_slot, self.review_panel)
            else:
                self._put_splitter_widgets(self.review_panel, self.configuration_slot)
        else:
            self.workspace_splitter.setOrientation(Qt.Orientation.Vertical)
            self.workspace_splitter.setHandleWidth(0)
            if self.layout_mode == 1:
                self._put_splitter_widgets(self.configuration_slot, self.review_panel)
            else:
                self._put_splitter_widgets(self.review_panel, self.configuration_slot)

        configuration_visible = self.show_configuration_action.isChecked()
        review_visible = self.show_review_action.isChecked()
        workspace_visible = configuration_visible or review_visible
        self.configuration_slot.setVisible(configuration_visible)
        self.review_panel.setVisible(review_visible)
        self.workspace_splitter.setVisible(workspace_visible)
        if sidebar:
            workspace_min_height = max(190, self._review_minimum_height()) if review_visible else (190 if workspace_visible else 0)
        else:
            config_height = self._configuration_natural_height() if configuration_visible else 0
            review_height = self._review_minimum_height() if review_visible else 0
            config_min = min(config_height, 42) if review_visible and self._has_plain_preview() else config_height
            workspace_min_height = config_min + review_height
        self.workspace_splitter.setMinimumHeight(workspace_min_height)
        self.main_layout.setStretchFactor(self.workspace_splitter, 1 if workspace_visible else 0)
        if configuration_visible and not sidebar:
            config_height = self._configuration_natural_height()
            self.configuration_slot.setMinimumHeight(min(config_height, 42) if review_visible and self._has_plain_preview() else config_height)
            self.configuration_slot.setMaximumHeight(config_height)
        else:
            self.configuration_slot.setMinimumHeight(0)
            self.configuration_slot.setMaximumHeight(16777215)
        self.review_panel.setMinimumHeight(self._review_minimum_height() if review_visible and (not sidebar or self._has_plain_preview()) else 0)
        self.review_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        for index in range(self.workspace_splitter.count()):
            self.workspace_splitter.setStretchFactor(index, 0)
        config_index = self.workspace_splitter.indexOf(self.configuration_slot)
        review_index = self.workspace_splitter.indexOf(self.review_panel)
        if review_visible and review_index >= 0:
            self.workspace_splitter.setStretchFactor(review_index, 1)
        elif configuration_visible and config_index >= 0:
            self.workspace_splitter.setStretchFactor(config_index, 1)
        QTimer.singleShot(0, self.apply_engine_geometry)
        QTimer.singleShot(0, self._apply_workspace_splitter_sizes)


    def _apply_workspace_splitter_sizes(self) -> None:
        configuration_visible = self.show_configuration_action.isChecked()
        review_visible = self.show_review_action.isChecked()
        if not self.workspace_splitter.isVisible():
            return
        if self.layout_mode in (3, 4):
            if configuration_visible and review_visible:
                self._apply_sidebar_width()
            return
        if not (configuration_visible and review_visible):
            return
        configuration_height = self._configuration_natural_height()
        total = max(0, self.workspace_splitter.height())
        review_minimum = self._review_minimum_height()
        if self._has_plain_preview():
            self.configuration_panel.setMinimumHeight(configuration_height)
            configuration_height = min(configuration_height, max(42, total - review_minimum))
        review_height = max(review_minimum, total - configuration_height)
        self.workspace_splitter.setSizes(
            [configuration_height, review_height]
            if self.layout_mode == 1
            else [review_height, configuration_height]
        )


    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "workspace_splitter") and self._has_plain_preview():
            QTimer.singleShot(0, self._apply_workspace_splitter_sizes)

    def _sidebar_minimum_width(self) -> int:
        """Return a usable sidebar floor based on the declared controls."""
        controls = [
            *self.output_field_hosts,
            self.open_folder_button,
            self.choose_folder_button,
            self.clear_log_button,
            self.export_log_button,
        ]
        widest = SIDEBAR_MIN_WIDTH
        for control in controls:
            if control is None:
                continue
            try:
                widest = max(widest, int(control.minimumSizeHint().width()) + 40)
            except RuntimeError:
                pass
        return max(SIDEBAR_MIN_WIDTH, min(widest, 380))


    def _apply_sidebar_width(self) -> None:
        if (
            self.layout_mode not in (3, 4)
            or not self.configuration_slot.isVisible()
            or not self.review_panel.isVisible()
        ):
            return
        sidebar_min = self._sidebar_minimum_width()
        total = max(self.workspace_splitter.width(), self.sidebar_width + SIDEBAR_REVIEW_MIN_WIDTH)
        sidebar = max(sidebar_min, min(int(self.sidebar_width), max(sidebar_min, total - SIDEBAR_REVIEW_MIN_WIDTH)))
        review = max(SIDEBAR_REVIEW_MIN_WIDTH, total - sidebar)
        self.workspace_splitter.setSizes(
            [sidebar, review] if self.layout_mode == 3 else [review, sidebar]
        )


    def _sidebar_splitter_moved(self, _pos: int, _index: int) -> None:
        if (
            self.layout_mode not in (3, 4)
            or not self.configuration_slot.isVisible()
            or not self.review_panel.isVisible()
        ):
            return
        sizes = self.workspace_splitter.sizes()
        if len(sizes) < 2:
            return
        sidebar = sizes[0] if self.layout_mode == 3 else sizes[1]
        if sidebar >= self._sidebar_minimum_width():
            self.sidebar_width = sidebar
            self._save_settings()


    def set_default_tab(self, key: str) -> None:
        if key not in self.review_pages:
            key = self.spec.default_review or self.spec.review[0].key
        self.default_tab_key = key
        action = self.default_tab_actions.get(key)
        if action is not None:
            action.setChecked(True)
        index = self._review_index(key)
        if index >= 0:
            self.log_tabs.setCurrentIndex(index)
        self._save_settings()


    def _sync_primary_toggle_button(self, running: bool, idle_action: str = "") -> None:
        key = self.spec.stop_action if running else (idle_action or self.spec.start_action)
        action = getattr(self, key)
        self.primary_toggle_button.setDefaultAction(action)
        self.primary_toggle_button.setMenu(None)
        self.primary_toggle_button.setPopupMode(QToolButton.ToolButtonPopupMode.DelayedPopup)
        self.primary_toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.primary_toggle_button.setAccessibleName(action.text())
        action_spec = next(a for a in self.spec.actions if a.key == key)
        shortcuts = " / ".join(filter(None, (action_spec.shortcut, *action_spec.additional_shortcuts)))
        self.primary_toggle_button.setToolTip(f"{action.text()} ({shortcuts})" if shortcuts else action.text())


    def _sync_folder_display(self) -> None:
        if not hasattr(self, "folder_display"):
            return
        if self.spec.configuration.destination_edit_key:
            return  # Never replace user-edited text during presentation reflow.
        path_text = str(Path(getattr(self, self.spec.configuration.destination_key)).expanduser())
        sidebar = self.layout_mode in (3, 4)
        self.folder_display.setText(f"{self.spec.configuration.destination_label} {path_text}" if sidebar else path_text)
        self.folder_display.setToolTip(path_text)
        self.folder_display.setWordWrap(sidebar)



    @staticmethod
    def _as_bool(value, default=False):
        return value if isinstance(value, bool) else default if value is None else str(value).strip().lower() in {"1", "true", "yes", "on"}

    def _restore_shared_layout(self):
        settings = self.host.settings
        try:
            self.layout_mode = max(1, min(int(settings.value("workspace/layout_mode", 1)), 4))
            self.sidebar_width = max(320, int(settings.value("workspace/sidebar_width", 320)))
        except (TypeError, ValueError):
            self.layout_mode, self.sidebar_width = 1, 320
        for key, action in (("show_configuration", self.show_configuration_action),
                            ("show_review", self.show_review_action), ("show_status", self.show_status_action)):
            action.setChecked(self._as_bool(settings.value("workspace/" + key, True), True))
        self.layout_actions[self.layout_mode].setChecked(True)
        self.set_engine_status_visibility(self.show_status_action.isChecked())
        self.apply_layout_mode()

    def _restore_presentation_settings(self):
        self._restore_shared_layout()
        settings = self.host.settings
        prefix = f"workspace/review/{self.spec.engine_id}/"
        keys = [p.key for p in self.spec.review]
        candidate = str(settings.value(prefix+"order", ",".join(keys))).split(",")
        if len(candidate) == len(keys) and set(candidate) == set(keys):
            self.review_tab_order = candidate
        self._restore_review_tab_order()
        default = str(settings.value(prefix+"default", self.default_tab_key))
        self.set_default_tab(default)

    def _save_settings(self):
        if self._restoring_settings:
            return
        settings = self.host.settings
        prefix = f"workspace/review/{self.spec.engine_id}/"
        settings.setValue(prefix+"order", ",".join(self.review_tab_order))
        settings.setValue(prefix+"default", self.default_tab_key)
        # Inactive operational callbacks must not overwrite newer host layout.
        if self._engine_active:
            settings.setValue("workspace/layout_mode", self.layout_mode)
            settings.setValue("workspace/sidebar_width", self.sidebar_width)
            settings.setValue("workspace/show_configuration", self.show_configuration_action.isChecked())
            settings.setValue("workspace/show_review", self.show_review_action.isChecked())
            settings.setValue("workspace/show_status", self.show_status_action.isChecked())
        settings.sync()
        self.save_operational_settings()

    def set_engine_active(self, active):
        if active and not self._engine_active:
            self._restore_shared_layout()
        super().set_engine_active(active)
        if not active:
            self.on_workspace_deactivated()

    def show_keyboard_shortcuts(self):
        if self.shortcuts_dialog is not None:
            self.shortcuts_dialog.show()
            self.shortcuts_dialog.raise_()
            self.shortcuts_dialog.activateWindow()
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(self._dialog_title("Keyboard Shortcuts"))
        dialog.setWindowIcon(self.windowIcon())
        dialog.setModal(False)
        dialog.setMinimumWidth(500)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        title = QLabel("<h3>Keyboard Shortcuts</h3>", dialog)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        rows = []
        for action in self._managed_actions:
            key = " / ".join(seq.toString(QKeySequence.SequenceFormat.NativeText) for seq in action.shortcuts())
            if key:
                rows.append(f"<tr><td>{html.escape(action.text())}</td><td align='right'>{html.escape(key)}</td></tr>")
        if self.spec.source.on_submit:
            rows.append("<tr><td>Source field — start</td><td align='right'>Enter / Return</td></tr>")
        label = QLabel("<table cellspacing='4' cellpadding='2' width='100%'>" + "".join(rows) + "</table>", dialog)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, parent=dialog)
        buttons.accepted.connect(dialog.close)
        layout.addWidget(buttons)
        dialog.finished.connect(lambda _result: setattr(self, "shortcuts_dialog", None))
        self.shortcuts_dialog = dialog
        dialog.show()


class ControllerDefaults:
    """Optional controller lifecycle hooks for engines without workers/settings."""
    def initialize_controller(self, host): pass
    def restore_operational_settings(self): pass
    def save_operational_settings(self): pass
    def on_workspace_shown(self): pass
    def on_workspace_deactivated(self): pass
    def operation_active(self): return False
    def begin_shutdown(self):
        self.dismiss_engine_notifications()
        self._save_settings()
    def shutdown_ready(self): return True
    def finalize_shutdown(self): pass
    def finish_after_event_loop(self): pass
    def discard_failed_initialization(self): self.stop_initialization_timers()
    def _dialog_title(self, text): return text


def create_bound_workspace(host, spec, engine_id):
    validate_workspace(spec, engine_id)
    if issubclass(spec.controller, QWidget):
        raise TypeError("API 3 controllers cannot be QWidget subclasses")
    validate_controller_members(spec.controller, (UniversalWorkspace, EngineWorkspaceMixin),
                                ignored_classes=(ControllerDefaults,))
    bound = type("BoundWorkspace", (UniversalWorkspace, spec.controller, ControllerDefaults), {})
    return host.construct_engine_workspace(lambda owner: bound(owner, spec))
