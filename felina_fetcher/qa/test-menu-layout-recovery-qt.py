"""0.0.6 regression checks: stable native menu roots and actual form geometry.
Offscreen Qt exercises widget ownership, not desktop global-menu export.
"""
import os, sys, tempfile, unittest
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PyQt6.QtWidgets import QApplication, QMenuBar, QLabel, QPushButton, QComboBox, QLineEdit, QToolButton
except ImportError:
    QApplication = None
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

@unittest.skipIf(QApplication is None, 'PyQt6 unavailable')
class MenuLayoutRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from felina_fetcher.core.discovery import discover_specs
        from felina_fetcher.gui.main_window import LindoMainWindow
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, HOME=self.tmp.name, USERPROFILE=self.tmp.name)
        env.start(); self.addCleanup(env.stop)
        specs = tuple(replace(s, dependencies=(), optional_dependencies=()) for s in discover_specs())
        with patch('felina_fetcher.gui.main_window.discover_specs', return_value=specs):
            self.host = LindoMainWindow(Path(self.tmp.name)/'felina')
        self.addCleanup(self.dispose)
        self.host.show(); self.app.processEvents()

    def dispose(self):
        self.host.finish_workers(self.app); self.host.close(); self.app.processEvents()

    def test_stable_menu_roots_and_contributions(self):
        bar = self.host.menuBar()
        roots = tuple(bar.actions())
        native = bar.isNativeMenuBar()
        self.assertEqual(len(roots), 5)
        common = None
        for key, title in [('qrawlina','&Crawl'),('youlina','&Download'),('sbooqydoo','&Analyse'),('syndina','&Fetch'),('libralina','&Search')]*4:
            if key not in {s.id for s in self.host.registry.specs()}:
                continue
            self.assertTrue(self.host.activate_engine(key)); self.app.processEvents()
            w = self.host.active_workspace
            self.assertIs(self.host.menuBar(), bar)
            self.assertEqual(tuple(bar.actions()), roots)
            self.assertEqual(bar.isNativeMenuBar(), native)
            self.assertFalse(w.findChildren(QMenuBar))
            self.assertEqual([a.text() for a in roots if a.isVisible()], ['&File','&View',title,'&Engines','&Help'])
            for source in w.engine_menu_actions():
                dest = next(a for a in roots if a.text() == source.text())
                def compare(native, private):
                    visible = [a for a in native.actions() if a.isVisible()]
                    expected = [a for a in private.actions() if a.isVisible()]
                    self.assertEqual([a.text() for a in visible], [a.text() for a in expected])
                    for proxy, original in zip(visible, expected):
                        self.assertIsNot(proxy, original)
                        self.assertEqual(proxy.isChecked(), original.isChecked())
                        if original.menu():
                            compare(proxy.menu(), original.menu())
                if source.text() in ('&View', '&Help'):
                    # Host-owned selector and paired Help commands augment
                    # the private workspace's engine-specific contributions.
                    actual = [a.text() for a in dest.menu().actions() if a.isVisible() and not a.isSeparator()]
                    for original in source.menu().actions():
                        if original.isVisible() and not original.isSeparator():
                            self.assertIn(original.text(), actual)
                    self.assertEqual(len(actual), len(set(actual)))
                else:
                    compare(dest.menu(), source.menu())
            view = self.host._host_view_menu
            fixed = tuple(a for a in view.actions() if a.isVisible())[:6]
            if common is None:
                common = fixed
            self.assertEqual(fixed, common)
            self.assertEqual(getattr(w, w.spec.start_action).shortcut().toString(), 'F5')
            for other in self.host.registry.workspaces():
                if other is not w:
                    self.assertTrue(getattr(other, other.spec.start_action).shortcut().isEmpty())

    def test_sbooqydoo_form_and_review_geometry(self):
        self.assertTrue(self.host.activate_engine('sbooqydoo'))
        w = self.host.active_workspace
        for mode in (1,2,3,4):
            w.set_layout_mode(mode); self.app.processEvents()
            self.host.resize(960, 600)
            for _ in range(5): self.app.processEvents()
            self.assertTrue(w.source_section.isVisible())
            self.assertTrue(w.action_section.isVisible())
            self.assertTrue(w.review_panel.isVisible())
            self.assertGreaterEqual(w.result_tree.height(), w.result_tree.minimumHeight())
            self.assertEqual(w.workspace_splitter.indexOf(w.source_section),-1)
            self.assertEqual(w.workspace_splitter.indexOf(w.action_section),-1)
            if mode in (3,4):
                self.assertTrue(w.configuration_scroll.isVisible())
                self.assertIs(w.configuration_scroll.widget(),w.configuration_panel)
            else:
                self.assertFalse(w.configuration_scroll.isVisible())
            for container in (w.source_section,w.configuration_panel,w.action_section):
                for control in container.findChildren(QToolButton)+container.findChildren(QComboBox)+container.findChildren(QLineEdit):
                    if not control.isVisible() or isinstance(control.parentWidget(),QComboBox): continue
                    self.assertGreaterEqual(control.height(),control.minimumSizeHint().height(), control.objectName() or type(control).__name__)

if __name__ == '__main__': unittest.main(verbosity=2)
