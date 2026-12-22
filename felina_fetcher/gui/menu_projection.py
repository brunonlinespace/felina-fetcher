"""Permanent host-owned native menu actions, bound to the active controller."""
from collections import Counter
from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import QMenu
from ..core.engine_contract import EngineAction

class MenuProjection:
    def __init__(self, menu):
        self.menu = menu
        self.nodes = {}
        self.bindings = []
        self.groups = {}

    def disconnect(self):
        for signal, slot in self.bindings:
            signal.disconnect(slot)
        self.bindings.clear()

    def unbind(self):
        self.disconnect()
        for action, child in self.nodes.values():
            if child:
                child.unbind()
            action.setEnabled(False)
            action.setShortcuts([])
            action.setVisible(False)

    def project(self, source, *, entries=None):
        self.disconnect()
        if source is None:
            self.unbind()
            return
        occurrence = Counter()
        desired = []
        source_groups = {}
        for entry in (source.actions() if entries is None else entries):
            kind = 'separator' if entry.isSeparator() else 'menu' if entry.menu() else 'action'
            label = '' if entry.isSeparator() else entry.property("felinaMenuKey") or entry.text()
            if not entry.isSeparator() and entry.property("felinaMenuKey") is None:
                entry.setProperty("felinaMenuKey", label)
            base = (kind, label)
            occurrence[base] += 1
            key = (*base, occurrence[base])
            if key not in self.nodes:
                if kind == 'menu':
                    menu = QMenu(label, self.menu)
                    action, child = menu.menuAction(), MenuProjection(menu)
                else:
                    action, child = QAction(label, self.menu), None
                    action.setSeparator(kind == 'separator')
                self.menu.addAction(action)
                self.nodes[key] = action, child
            action, child = self.nodes[key]
            desired.append(action)
            group = entry.actionGroup()
            if group is not None and group.isExclusive():
                index = source_groups.setdefault(group, len(source_groups))
                if index not in self.groups:
                    self.groups[index] = QActionGroup(self.menu)
                    self.groups[index].setExclusive(True)
                self.groups[index].addAction(action)
            elif action.actionGroup() is not None:
                action.actionGroup().removeAction(action)
            if child:
                child.project(entry.menu())
            elif kind == 'action':
                if isinstance(entry, EngineAction):
                    entry.set_projected()
                def forward(_checked=False, original=entry):
                    if original.isEnabled() and original.isVisible():
                        original.trigger()
                action.triggered.connect(forward)
                self.bindings.append((action.triggered, forward))
            def sync(original=entry, proxy=action):
                proxy.setText(original.text())
                proxy.setIcon(original.icon())
                proxy.setCheckable(original.isCheckable())
                proxy.setChecked(original.isChecked())
                proxy.setEnabled(original.isEnabled())
                proxy.setVisible(original.isVisible())
                proxy.setShortcuts(original.shortcuts())
                proxy.setMenuRole(original.menuRole())
                proxy.setToolTip(original.toolTip())
            entry.changed.connect(sync)
            self.bindings.append((entry.changed, sync))
            sync()
        for action, child in self.nodes.values():
            if action not in desired:
                if child:
                    child.unbind()
                action.setEnabled(False)
                action.setShortcuts([])
                action.setVisible(False)
        # Same persistent objects; preserve the active contribution's ordering.
        for index, action in enumerate(desired):
            current = [a for a in self.menu.actions() if a in desired]
            if current[index] is not action:
                self.menu.insertAction(current[index], action)
