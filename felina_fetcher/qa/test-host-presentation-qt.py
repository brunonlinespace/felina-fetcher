"""Host-only navigation, identity and Help regression, run with API 3 packages."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QDesktopServices
    from PyQt6.QtWidgets import QApplication, QLabel, QLineEdit, QComboBox
    from PyQt6.QtTest import QTest
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, 'PyQt6 unavailable')
class Presentation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / 'config'
        self.env = patch.dict(os.environ, HOME=self.tmp.name, XDG_DATA_HOME=self.tmp.name,
                              USERPROFILE=self.tmp.name, XDG_CONFIG_HOME=self.tmp.name)
        self.env.start()
        self.addCleanup(self.env.stop)

    def create(self, empty=False):
        from felina_fetcher.gui.main_window import LindoMainWindow
        if empty:
            with patch('felina_fetcher.gui.main_window.discover_specs', return_value=()):
                host = LindoMainWindow(self.config)
        else:
            host = LindoMainWindow(self.config)
        self.addCleanup(self.close, host)
        host.show()
        host.activateWindow()
        self.app.processEvents()
        return host

    def close(self, host):
        host.finish_workers(self.app)
        host.close()
        self.app.processEvents()

    def labels(self, menu):
        return [a.text() for a in menu.actions() if a.isVisible() and not a.isSeparator()]

    def action(self, menu, label):
        return next(a for a in menu.actions() if a.isVisible() and a.text() == label)

    def test_empty_host(self):
        h = self.create(empty=True)
        self.assertEqual(h.windowTitle(), 'Felina Fetcher 0.2.7')
        self.assertTrue(h.engine_selector.isHidden())
        self.assertTrue(any(label.pixmap() is not None and not label.pixmap().isNull()
                            for label in h._empty_workspace.findChildren(QLabel)))
        self.assertEqual(self.labels(h._host_help_menu), ['Felina Fetcher Documentation', 'Keyboard Shortcuts',
                         'Felina Fetcher GitHub Repository', 'Felina Fetcher Report an Issue', 'About Felina Fetcher'])
        self.assertEqual(self.action(h._host_help_menu, 'Felina Fetcher Documentation').shortcut().toString(), 'F1')
        self.assertIn('Engine Selector', self.labels(h._host_view_menu))
        self.assertFalse(h._next_action.isEnabled())
        with patch.object(QDesktopServices, 'openUrl', return_value=True) as opened:
            self.action(h._host_help_menu, 'Felina Fetcher GitHub Repository').trigger()
            self.assertEqual(opened.call_args.args[0].toString(), 'https://github.com/brunonlinespace/felina-fetcher')
        dlg = h.show_about()
        self.assertEqual(dlg.windowTitle(), 'About — Felina Fetcher')
        self.assertEqual((dlg.width(), dlg.height()), (640,480))
        self.assertTrue(any(str(h.config_file) in item.text() for item in dlg.findChildren(QLabel)))
        self.assertIs(h.show_about(), dlg)
        dlg.close()
        self.assertFalse(h._about_dialogs)
        shortcuts = h.show_keyboard_shortcuts()
        self.assertEqual((shortcuts.width(), shortcuts.height()), (700,560))
        self.assertTrue(any(shortcuts.table.item(i,0).text() == 'Keyboard Shortcuts'
                            for i in range(shortcuts.table.rowCount())))
        shortcuts.close()

    def test_selectors_and_title(self):
        h = self.create()
        specs = [s for s in h.registry.specs() if h.registry.availability(s.id).selectable]
        self.assertGreaterEqual(len(specs), 2)
        first = specs[0]
        self.assertTrue(h.activate_engine(first.id))
        w = h.active_workspace
        self.assertEqual(h.windowTitle(), f'{first.name} {first.version} — Felina Fetcher 0.2.7')
        native = h.menuBar()
        root_actions = tuple(native.actions())
        selector = self.action(h._host_view_menu, 'Engine Selector').menu()
        for position, label in [('left','Left Sidebar'), ('right','Right Sidebar'), ('top','Top')]:
            self.action(selector, label).trigger()
            self.app.processEvents()
            self.assertEqual(h._selector_position, position)
            self.assertIs(h.active_workspace, w)
            self.assertEqual(h._outer.indexOf(h.engine_selector), 1 if position=='right' else 0)
            self.assertTrue(self.action(selector, label).isChecked())
            self.assertEqual(h.engine_selector_width() > 0, position!='top')
            self.assertEqual(h.engine_selector_height() > 0, position=='top')
        self.action(selector, 'Show Labels').trigger()
        self.assertTrue(all(b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly for b in h._buttons.values()))
        self.assertFalse(self.action(selector, 'Show Logos').isEnabled())
        self.action(selector, 'Show Labels').trigger()
        self.action(selector, 'Show Logos').trigger()
        self.assertTrue(all(b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextOnly for b in h._buttons.values()))
        self.assertFalse(self.action(selector, 'Show Labels').isEnabled())
        h.set_selector_position('right')
        # Ctrl+arrows cycle even with a focused editable field.
        source = w.findChild(QLineEdit)
        self.assertIsNotNone(source)
        source.setFocus()
        self.app.processEvents()
        QTest.keyClick(source, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(h.active_engine_id, specs[1].id)
        QTest.keyClick(h.active_workspace, Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(h.active_engine_id, first.id)
        QTest.keyClick(h.active_workspace, Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(h.active_engine_id, specs[-1].id)
        QTest.keyClick(h.active_workspace, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(h.active_engine_id, first.id)
        # No reparent/replacement of the native menu roots.
        self.assertIs(h.menuBar(), native)
        self.assertEqual(tuple(native.actions()), root_actions)
        self.assertEqual(h.settings.value('selector/position'), 'right')
        self.close(h)
        restored = self.create()
        self.assertEqual(restored._selector_position, 'right')
        self.assertTrue(restored._selector_labels)
        self.assertFalse(restored._selector_logos)

    def test_help_targets_and_live_shortcuts(self):
        h = self.create()
        specs = [s for s in h.registry.specs() if h.registry.availability(s.id).selectable]
        self.assertGreaterEqual(len(specs),2)
        for spec in specs * 3:
            self.assertTrue(h.activate_engine(spec.id))
            self.app.processEvents()
            menu = h._host_help_menu
            labels = self.labels(menu)
            for label in ('Felina Fetcher Documentation', f'{spec.name} Documentation',
                          'Felina Fetcher GitHub Repository', f'{spec.name} GitHub Repository',
                          'Felina Fetcher Report an Issue', f'{spec.name} Report an Issue',
                          'About Felina Fetcher', f'About {spec.name}', 'Keyboard Shortcuts'):
                self.assertEqual(labels.count(label),1)
            self.assertEqual(len(labels),len(set(labels)))
            self.assertEqual(self.action(menu, 'Felina Fetcher Documentation').shortcut().toString(), 'Shift+F1')
            self.assertEqual(self.action(menu, f'{spec.name} Documentation').shortcut().toString(), 'F1')
            with patch.object(QDesktopServices, 'openUrl', return_value=True) as opened:
                self.action(menu, f'{spec.name} Documentation').trigger()
                self.assertEqual(opened.call_args.args[0].toLocalFile(), str(spec.documentation))
                self.action(menu, 'Felina Fetcher Documentation').trigger()
                self.assertTrue(opened.call_args.args[0].toLocalFile().endswith('felina_fetcher/docs/README.md'))
                self.action(menu, f'{spec.name} GitHub Repository').trigger()
                self.assertEqual(opened.call_args.args[0].toString(), f'https://github.com/brunonlinespace/{spec.id}')
                self.action(menu, f'{spec.name} Report an Issue').trigger()
                self.assertEqual(opened.call_args.args[0].toString(), f'https://github.com/brunonlinespace/{spec.id}/issues')
            self.action(menu, f'About {spec.name}').trigger()
            dlg = h._about_dialogs[spec.id]
            self.assertEqual(dlg.windowTitle(), f'About — {spec.name}')
            texts = [item.text() for item in dlg.findChildren(QLabel)]
            self.assertIn(f'Version {spec.version}', texts)
            self.assertTrue(any(h.active_workspace.settings.fileName() in t for t in texts))
            dlg.close()
        h.activate_engine(specs[0].id)
        dlg = h.show_keyboard_shortcuts()
        table = dlg.table
        rows = {table.item(i,0).text(): table.item(i,1).text() for i in range(table.rowCount())}
        self.assertIn('Ctrl+Up', rows['Previous Engine'])
        self.assertIn('Ctrl+Down', rows['Next Engine'])
        self.assertIn('F1', rows[f'{specs[0].name} Documentation'])
        dlg.search.setText('up control')
        visible = [table.item(i,0).text() for i in range(table.rowCount()) if not table.isRowHidden(i)]
        self.assertIn('Previous Engine',visible)
        dlg.search.setText('zzzzzzzzzz')
        self.assertTrue(table.isHidden())
        h.activate_engine(specs[1].id)
        self.assertIsNone(h._shortcuts_dialog)

if __name__ == '__main__':
    unittest.main(verbosity=2)
