"""Actual package discovery/install + API 3-only host closure; no live network."""
from pathlib import Path
import os
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

try:
    from PyQt6.QtWidgets import QApplication, QWidget
except ImportError:
    QApplication = None

fixture = runpy.run_path(str(Path(__file__).with_name("test_engine_contract.py")))
make_package = fixture["create"]
seal_package = fixture["seal"]


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class ClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = patch.dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root),
                              XDG_DATA_HOME=str(self.root/"data"), XDG_CONFIG_HOME=str(self.root/"config"),
                              APPDATA=str(self.root/"config"), LOCALAPPDATA=str(self.root/"data"))
        self.env.start()
        self.addCleanup(self.env.stop)
        # Unique fixture IDs avoid sharing Python module identities between tests.
        self.addCleanup(self.remove_fixture_modules)

    def remove_fixture_modules(self):
        for name in tuple(sys.modules):
            if name.startswith("felina_fetcher.engines.closure"):
                sys.modules.pop(name, None)

    def host(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        host = LindoMainWindow(self.root/"host-config")
        self.addCleanup(self.close_host, host)
        host.show()
        self.app.processEvents()
        return host

    def close_host(self, host):
        host.finish_workers(self.app)
        host.close()
        self.app.processEvents()

    def test_empty_and_obsolete_package_diagnostic(self):
        from felina_fetcher.core.paths import user_engine_root
        portable = self.root/"empty-portable"
        with patch("felina_fetcher.core.paths.application_engine_root", return_value=portable):
            host = self.host()
            self.assertEqual(host.registry.specs(), ())
            self.assertIsNone(host.active_workspace)
            self.assertFalse(portable.exists())
            self.assertFalse(user_engine_root().exists())
            self.assertTrue(host._engine_menu.menuAction().isVisible())
            self.close_host(host)
            package = make_package(user_engine_root(), "closurelegacy", api=2,
                                   body='raise RuntimeError("obsolete package executed")')
            legacy_host = self.host()
            self.assertEqual(legacy_host.registry.specs(), ())
            self.assertIsNone(legacy_host.active_workspace)
            self.assertNotIn("felina_fetcher.engines.closurelegacy", sys.modules)
            legacy_host.show_engine_manager()
            tree = legacy_host._manager_tree
            self.assertEqual(tree.topLevelItemCount(), 1)
            row = tree.topLevelItem(0)
            self.assertEqual(row.text(2), "Discovery rejected")
            self.assertIn("independent GUI is retired", row.text(4))
            self.assertIn("API 3 release", row.text(4))
            self.assertIn("restart", row.text(4))
            self.assertTrue(package.is_dir())  # No destructive migration.

    def test_real_fifth_engine_archive_installed_without_host_change(self):
        from felina_fetcher.core.paths import user_engine_root, application_engine_root
        from felina_fetcher.core.payload import install_engine
        from felina_fetcher.core.discovery import discover_specs, dispatch_command
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        available = {s.id for s in discover_specs()}
        known = {"qrawlina","youlina","sbooqydoo","syndina"}
        if not known.issubset(available):
            self.skipTest("Stage all four accepted payloads to exercise the fifth-engine matrix")
        p = make_package(self.root/"build", "closurefifth")
        archive = self.root/"fixture.zip"
        with zipfile.ZipFile(archive,"w") as z:
            for f in p.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(p.parent).as_posix())
        installed = install_engine(archive, user_engine_root(), other_stores=(application_engine_root(),))
        self.assertEqual(installed, user_engine_root()/"closurefifth")
        specs = discover_specs()
        fifth = next(s for s in specs if s.id=="closurefifth")
        self.assertEqual(fifth.source_directory, installed)
        self.assertNotIn("felina_fetcher.engines.closurefifth",sys.modules)
        host = self.host()
        roots = tuple(host.menuBar().actions())
        self.assertEqual(set(s.id for s in host.registry.specs()), available | {"closurefifth"})
        for key in ("qrawlina","youlina","sbooqydoo","syndina","closurefifth"):
            self.assertTrue(host.activate_engine(key), key)
            w = host.active_workspace
            self.assertIsInstance(w,UniversalWorkspace)
            self.assertIs(type(w)._build_ui, UniversalWorkspace._build_ui)
            self.assertEqual(tuple(host.menuBar().actions()), roots)
        fifth_view = host.active_workspace
        self.assertEqual(fifth_view.result_tree.columnCount(),2)
        self.assertEqual(fifth_view.count.maximum(),12)
        self.assertEqual(fifth_view.log_tabs.count(),2)
        fifth_view.start_action.trigger()
        self.assertEqual(fifth_view.status_message.text(),"Fixture started")
        fifth_view.stop_action.trigger()
        self.assertEqual(fifth_view.status_message.text(),"Fixture stopped")
        self.assertEqual(dispatch_command(["--closurefifth","7"],specs),7)
        self.assertTrue(host.activate_engine("qrawlina"))
        self.assertTrue(fifth_view.start_action.shortcut().isEmpty())
        self.assertTrue(host.activate_engine("closurefifth"))
        self.assertIs(host.active_workspace,fifth_view)
        self.assertEqual(fifth_view.start_action.shortcut().toString(),"F5")

    def test_repository_zip_via_dialog_then_restart(self):
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        from felina_fetcher.core.paths import user_engine_root
        from felina_fetcher.core.discovery import discover_specs, dispatch_command
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        p = make_package(self.root/"build", "closurerepozip")
        archive = self.root/"arbitrary-repo-main.zip"
        with zipfile.ZipFile(archive, "w") as z:
            for f in p.rglob("*"):
                if f.is_file():
                    z.write(f, "arbitrary-repo-main/" + f.relative_to(p).as_posix())
        portable = self.root/"empty-portable"
        with patch("felina_fetcher.core.paths.application_engine_root", return_value=portable), \
             patch("felina_fetcher.gui.main_window.application_engine_root", return_value=portable):
            host = self.host()
            self.assertEqual(host.registry.specs(), ())
            with patch.object(QFileDialog,"getOpenFileName",return_value=(str(archive),"")), \
                 patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes), \
                 patch.object(QMessageBox,"information") as success, \
                 patch.object(QMessageBox,"warning") as failure:
                host.install_engine_dialog()
                failure.assert_not_called()
                success.assert_called_once()
            self.assertTrue((user_engine_root()/"closurerepozip"/"engine.json").is_file())
            self.assertNotIn("felina_fetcher.engines.closurerepozip",sys.modules)
            host.close()
            self.app.processEvents()
            restarted = self.host()
            spec, = discover_specs()
            self.assertEqual(spec.id, "closurerepozip")
            self.assertTrue(restarted.activate_engine(spec.id))
            self.assertIsInstance(restarted.active_workspace, UniversalWorkspace)
            self.assertEqual(restarted.windowTitle(), "Closurerepozip 0.0.1 — Felina Fetcher 0.3.0")
            restarted.active_workspace.start_action.trigger()
            self.assertEqual(restarted.active_workspace.status_message.text(), "Fixture started")
            restarted.active_workspace.stop_action.trigger()
            self.assertEqual(dispatch_command(["--closurerepozip","8"],(spec,)),8)

    def test_api3_non_descriptor_refused_with_previous_workspace_preserved(self):
        from felina_fetcher.core.paths import user_engine_root
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        portable = self.root/"empty-portable"
        make_package(user_engine_root(),"closuregood")
        p = make_package(user_engine_root(),"closurereject")
        (p/"entry.py").write_text("def describe_workspace():\n    return object()\n"
                                  "def command(args):\n    return 0\n")
        seal_package(p)
        with patch("felina_fetcher.core.paths.application_engine_root", return_value=portable):
            host = self.host()
            self.assertTrue(host.activate_engine("closuregood"))
            previous = host.active_workspace
            self.assertIsInstance(previous,UniversalWorkspace)
            self.assertFalse(host.activate_engine("closurereject"))
            self.assertEqual(host.registry.availability("closurereject").state,"Load failed")
            self.assertIn("requires a WorkspaceSpec",host.registry.availability("closurereject").detail)
            self.assertIs(host.active_workspace,previous)
            self.assertTrue(previous.start_action.isEnabled())
            self.assertEqual(previous.start_action.shortcut().toString(),"F5")
            self.assertEqual(host.engine_stack.count(),1)


if __name__=="__main__":
    unittest.main(verbosity=2)
