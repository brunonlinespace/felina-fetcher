"""Framework-owned workspace actions, presentation helpers and lifecycle boundary."""
import html
from PyQt6.QtCore import Qt, QEvent, QCoreApplication
from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import QMenu, QStatusBar, QMessageBox, QLabel, QWidget

class EngineAction(QAction):
    """Keep operational enablement separate from current workspace ownership.

    Workers may update the desired state while their workspace is inactive.
    A removed but still cached native menu action must not be triggerable.
    """
    def __init__(self, text, owner, *, checkable=False):
        super().__init__(text, owner)
        self._logical_shortcuts = []
        self._projected = False
        self._desired_enabled = True
        self._workspace_active = owner._engine_active
        self.setCheckable(checkable)
        self._apply_enabled()

    def set_projected(self):
        # Private controller actions remain functional for buttons and state.
        # Only their permanent native proxy registers keyboard shortcuts.
        if not self._projected:
            self._projected = True
            super().setShortcuts([])

    def setShortcut(self, shortcut):
        self.setShortcuts([shortcut] if not QKeySequence(shortcut).isEmpty() else [])

    def setShortcuts(self, shortcuts):
        self._logical_shortcuts = [QKeySequence(key) for key in shortcuts]
        if self._projected:
            self.changed.emit()
        else:
            super().setShortcuts(self._logical_shortcuts)

    def shortcuts(self):
        return list(self._logical_shortcuts)

    def shortcut(self):
        return self._logical_shortcuts[0] if self._logical_shortcuts else QKeySequence()

    def _apply_enabled(self):
        super().setEnabled(self._desired_enabled and self._workspace_active)

    def setEnabled(self, enabled):
        self._desired_enabled = bool(enabled)
        self._apply_enabled()

    def setDisabled(self, disabled):
        self.setEnabled(not disabled)

    def set_workspace_active(self, active):
        self._workspace_active = bool(active)
        self._apply_enabled()


class EngineWorkspaceMixin:
    def create_engine_menus(self):
        self._engine_active = False
        self._engine_shortcuts = {}
        self._engine_notifications = []
        self._notification_boxes = []
        self._engine_menus = []
        self._managed_actions = []

    def add_engine_menu(self, title):
        menu = QMenu(title, self)
        self._engine_menus.append(menu)
        return menu

    def create_engine_status(self):
        self.engine_status = QStatusBar(self)
        self.engine_status.setSizeGripEnabled(False)
        self.engine_status.hide()
        return self.engine_status

    def engine_menu_actions(self):
        return [menu.menuAction() for menu in self._engine_menus]

    def set_engine_active(self, active):
        if active == self._engine_active:
            return
        self._engine_active = active
        if active:
            for action in self._managed_actions:
                action.set_workspace_active(True)
            for action, keys in self._engine_shortcuts.items():
                action.setShortcuts(keys)
            self._engine_shortcuts.clear()
            self.host.statusBar().setVisible(self.show_status_action.isChecked())
            self.apply_engine_geometry()
            for box in self._notification_boxes:
                box.show()
            pending, self._engine_notifications = self._engine_notifications, []
            for severity, title, text in pending:
                self.engine_notification(severity, title, text)
        else:
            for menu in self._engine_menus:
                menu.hide()
                for child in menu.findChildren(QMenu):
                    child.hide()
            for action in self._managed_actions:
                action.set_workspace_active(False)
            for action in self.findChildren(QAction):
                keys = action.shortcuts()
                if keys:
                    self._engine_shortcuts[action] = keys
                    action.setShortcuts([])
            for box in self._notification_boxes:
                box.hide()
            if self.shortcuts_dialog is not None:
                self.shortcuts_dialog.hide()

    def set_engine_status_visibility(self, visible):
        if self._engine_active:
            self.host.statusBar().setVisible(visible)

    def engine_notification(self, severity, title, text):
        # Do not enter nested event loops while completion is being processed.
        if self.host.shutting_down:
            return
        if not self._engine_active:
            self._engine_notifications.append((severity, title, text))
            return
        box = QMessageBox(severity, title, text, QMessageBox.StandardButton.Ok, self)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.setWindowModality(Qt.WindowModality.NonModal)
        self._notification_boxes.append(box)
        box.finished.connect(lambda _result: self._notification_boxes.remove(box) if box in self._notification_boxes else None)
        box.show()

    def dismiss_engine_notifications(self):
        self._engine_notifications.clear()
        for box in tuple(self._notification_boxes):
            box.close()
        if self.shortcuts_dialog is not None:
            self.shortcuts_dialog.close()

    def wait_for_completion_signal(self, worker):
        # External event-loop exit only: wait then deliver this receiver's
        # queued progress/results, not arbitrary GUI events.
        if worker is not None:
            worker.wait()
            QCoreApplication.sendPostedEvents(self, QEvent.Type.MetaCall)

    def _new_engine_action(self, text: str, *, checkable=False) -> QAction:
        action = EngineAction(text, self, checkable=checkable)
        self._managed_actions.append(action)
        return action

    def _action(self, text: str, slot, shortcut: str | None = None, *, checkable=False) -> QAction:
        action = self._new_engine_action(text, checkable=checkable)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(slot)
        return action


    @staticmethod
    def _section_heading(text: str, parent: QWidget) -> QLabel:
        label = QLabel(f"<b>{html.escape(text)}</b>", parent)
        label.setObjectName("workflowSectionHeading")
        return label


    def stop_initialization_timers(self):
        # Construction must not launch operational workers. Stop any queued
        # widget timers before deleting a partially initialized workspace.
        from PyQt6.QtCore import QTimer
        for timer in self.findChildren(QTimer):
            timer.stop()

    def _set_progress_idle(self) -> None:
        self.busy_bar.setRange(0, 1)
        self.busy_bar.setValue(0)


    def _put_splitter_widgets(self, first: QWidget, second: QWidget) -> None:
        self.workspace_splitter.insertWidget(0, first)
        self.workspace_splitter.insertWidget(1, second)


    def _review_index(self, key: str) -> int:
        widget = self.review_pages.get(key)
        return self.log_tabs.indexOf(widget) if widget is not None else -1


    def _review_tab_moved(self, _from: int, _to: int) -> None:
        if getattr(self, "_restoring_settings", False):
            return
        order: list[str] = []
        for index in range(self.log_tabs.count()):
            widget = self.log_tabs.widget(index)
            for key, page in self.review_pages.items():
                if page is widget:
                    order.append(key)
                    break
        if len(order) == len(self.review_pages):
            self.review_tab_order = order
            self._save_settings()


    def _restore_review_tab_order(self) -> None:
        # Keep Qt's own tabMoved delivery intact: QTabWidget uses it to move
        # the underlying pages. Our handler ignores restoration only.
        for target_index, key in enumerate(tuple(self.review_tab_order)):
            current_index = self._review_index(key)
            if current_index >= 0 and current_index != target_index:
                self.log_tabs.tabBar().moveTab(current_index, target_index)

