"""Common Help presentation, following the Nuxpad 2.4.0 dialogs."""
import html
import re
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap, QPalette, QColor, QKeySequence
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem, QAbstractItemView, QDialogButtonBox)


def about_dialog(parent, name, version, icon, tagline, description, repository, config_file):
    dialog = QDialog(parent)
    dialog.setWindowTitle(f'About — {name}')
    dialog.setWindowIcon(QIcon(str(icon)))
    dialog.setModal(False)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    dialog.setMinimumSize(640, 480)
    dialog.resize(640, 480)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(24, 22, 24, 18)
    layout.setSpacing(10)
    logo = QLabel(dialog)
    logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pixmap = QPixmap(str(icon))
    if not pixmap.isNull():
        logo.setPixmap(pixmap.scaled(112, 112, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(logo)
    for value, rich in ((f'<h2>{html.escape(name)}</h2>', True),
                        (f'Version {version}', False),
                        (f'<b>{html.escape(tagline)}</b>', True),
                        (description, False)):
        label = QLabel(value, dialog)
        label.setTextFormat(Qt.TextFormat.RichText if rich else Qt.TextFormat.PlainText)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)
        layout.addWidget(label)
    details = QLabel(dialog)
    details.setTextFormat(Qt.TextFormat.RichText)
    details.setWordWrap(True)
    details.setAlignment(Qt.AlignmentFlag.AlignCenter)
    details.setOpenExternalLinks(True)
    details.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
    palette = QPalette(details.palette())
    link = '#9cdcfe' if palette.color(QPalette.ColorRole.Window).lightness() < 128 else '#0b64a0'
    palette.setColor(QPalette.ColorRole.Link, QColor(link))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor(link))
    details.setPalette(palette)
    url = html.escape(repository, quote=True)
    details.setText(
        f'<a style="color:{link};" href="{url}">{url}</a><br>'
        'Built with Python and PyQt6.<br>'
        f'<b>Configuration:</b> {html.escape(str(config_file))}<br><br>'
        f'Copyright © 2026 Bruno Machado (<a style="color:{link};" '
        'href="https://github.com/brunonlinespace/">brunonlinespace</a>)<br>'
        'Licensed under the GNU General Public License v3 or later.')
    layout.addWidget(details)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, parent=dialog)
    buttons.accepted.connect(dialog.close)
    layout.addWidget(buttons)
    return dialog


def shortcut_tokens(value):
    aliases = {'control': 'ctrl', 'ctl': 'ctrl'}
    return frozenset(aliases.get(token, token) for token in re.findall(r'[a-z0-9]+|[^\w\s+]', value.casefold()))


def shortcut_query_matches(query, tokens):
    query_tokens = shortcut_tokens(query)
    return bool(query_tokens) and query_tokens <= tokens


def shortcut_catalog(parent):
    def collect(menu):
        for action in menu.actions():
            if not action.isVisible() or action.isSeparator():
                continue
            if action.menu():
                yield from collect(action.menu())
            else:
                keys = tuple(seq.toString(QKeySequence.SequenceFormat.NativeText)
                             for seq in action.shortcuts() if not seq.isEmpty())
                if keys:
                    yield action.text().replace('&', '').replace('…', '').strip(), keys
    catalog = {}
    for action in parent.menuBar().actions():
        if action.isVisible() and action.menu():
            catalog[action.text().replace('&', '')] = list(collect(action.menu()))
    workspace = parent.active_workspace
    if workspace is not None and workspace.spec.source.on_submit:
        catalog.setdefault('Source', []).append(('Source field — start', ('Enter', 'Return')))
    return catalog


def shortcuts_dialog(parent):
    dialog = QDialog(parent)
    dialog.setObjectName('keyboardShortcutsDialog')
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    dialog.setWindowTitle(f'Keyboard Shortcuts — {parent.application_name}')
    dialog.setWindowIcon(parent.windowIcon())
    dialog.setModal(False)
    dialog.resize(700, 560)
    outer = QVBoxLayout(dialog)
    filter_row = QHBoxLayout()
    search = dialog.search = QLineEdit(dialog)
    search.setPlaceholderText('Search commands or shortcuts')
    search.setClearButtonEnabled(True)
    search.setAccessibleName('Search keyboard shortcuts')
    catalog = shortcut_catalog(parent)
    category = QComboBox(dialog)
    category.setObjectName('keyboardShortcutsMenu')
    category.setAccessibleName('Shortcut menu')
    category.addItems(['All', *catalog])
    filter_row.addWidget(search, 1)
    filter_row.addWidget(QLabel('Menu:', dialog))
    filter_row.addWidget(category)
    outer.addLayout(filter_row)
    rows, seen = [], set()
    for menu, entries in catalog.items():
        for label, keys in entries:
            shortcut = ' / '.join(keys)
            if not label or (label, shortcut) in seen:
                continue
            seen.add((label, shortcut))
            rows.append((menu, label, shortcut, tuple(shortcut_tokens(key) for key in keys)))
    rows.sort(key=lambda row: row[1].casefold())
    table = dialog.table = QTableWidget(len(rows), 2, dialog)
    table.setAlternatingRowColors(True)
    table.setHorizontalHeaderLabels(['Command', 'Shortcut'])
    table.horizontalHeader().setStretchLastSection(True)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    for index, (_, label, shortcut, _) in enumerate(rows):
        table.setItem(index, 0, QTableWidgetItem(label))
        table.setItem(index, 1, QTableWidgetItem(shortcut))
    table.resizeColumnsToContents()
    outer.addWidget(table, 1)
    no_matches = QLabel('No matching shortcuts.', dialog)
    no_matches.setAlignment(Qt.AlignmentFlag.AlignCenter)
    outer.addWidget(no_matches)

    def apply_filter():
        query = search.text().strip().casefold()
        selected = category.currentText()
        any_visible = False
        for index, (menu, label, _, tokens) in enumerate(rows):
            visible = (selected == 'All' or selected == menu) and (
                not query or query in label.casefold() or
                any(shortcut_query_matches(query, token_set) for token_set in tokens))
            table.setRowHidden(index, not visible)
            any_visible |= visible
        table.setVisible(any_visible)
        no_matches.setVisible(not any_visible)

    search.textChanged.connect(apply_filter)
    category.currentTextChanged.connect(apply_filter)
    apply_filter()
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, parent=dialog)
    buttons.accepted.connect(dialog.close)
    outer.addWidget(buttons)
    return dialog
