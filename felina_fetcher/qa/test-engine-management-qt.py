"""Actual manager controls and deferred-removal lifecycle, offline."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
try:
    from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox
except ImportError:
    QApplication=None

tools=runpy.run_path(str(Path(__file__).with_name("test-engine-management.py")))
create,split,archive=tools["create"],tools["split"],tools["archive"]


@unittest.skipIf(QApplication is None,"PyQt6 unavailable")
class ManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.u,self.p=self.root/"user",self.root/"portable"
        self.env=patch.dict(os.environ, HOME=str(self.root),USERPROFILE=str(self.root),
            XDG_CONFIG_HOME=str(self.root/"config"), XDG_DATA_HOME=str(self.root/"data"))
        self.env.start(); self.addCleanup(self.env.stop)
        for module in ("felina_fetcher.core.paths","felina_fetcher.gui.main_window"):
            for function,value in (("user_engine_root",self.u),("application_engine_root",self.p)):
                context=patch(f"{module}.{function}",return_value=value)
                context.start(); self.addCleanup(context.stop)
        self.addCleanup(self.clear_modules)

    def clear_modules(self):
        for name in list(sys.modules):
            if name.startswith("felina_fetcher.engines.mgmtqt"):
                sys.modules.pop(name,None)

    def host(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        host=LindoMainWindow(self.root/"config")
        self.addCleanup(self.close_host,host)
        host.show()
        host.show_engine_manager()
        self.app.processEvents()
        return host

    def close_host(self,h):
        h.finish_workers(self.app); h.close(); self.app.processEvents()

    def install(self,h,name,target=0):
        package=split(create(self.root/"build",name))
        a=archive(package,self.root/(name+".zip"))
        h._manager_destination.setCurrentIndex(target)
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(a),"")), \
             patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes), \
             patch.object(QMessageBox,"information") as info, patch.object(QMessageBox,"warning") as warn:
            h._manager_install.click()
            info.assert_called_once(); warn.assert_not_called()

    def select(self,h,name,location=None):
        for i in range(h._manager_tree.topLevelItemCount()):
            item=h._manager_tree.topLevelItem(i)
            if item.text(0).lower()==name and (location is None or item.text(3)==location):
                h._manager_tree.setCurrentItem(item)
                return item
        self.fail("Engine row missing: "+name)

    def confirm_remove(self,h):
        with patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes), \
             patch.object(QMessageBox,"warning") as warn:
            h._manager_uninstall.click()
            warn.assert_not_called()

    def test_empty_install_and_remove_in_manager(self):
        h=self.host()
        self.assertFalse(h._manager_uninstall.isEnabled())
        labels=[a.text() for a in h._engine_menu.actions()]
        self.assertIn("Engine Manager…",labels)
        self.assertNotIn("Install Engine…",labels)
        self.install(h,"mgmtqtnew",target=1)
        path=self.p/"mgmtqtnew"
        self.assertTrue(path.is_dir())
        self.assertEqual(self.select(h,"mgmtqtnew").text(2),"Restart required")
        self.assertTrue(h._manager_uninstall.isEnabled())
        self.confirm_remove(h)
        self.assertFalse(path.exists())
        self.assertEqual(h._manager_tree.topLevelItemCount(),0)

    def test_loaded_uninstall_deferred_and_busy_guard(self):
        path=split(create(self.u,"mgmtqtloaded"))
        h=self.host()
        self.assertEqual(h.active_engine_id,"mgmtqtloaded")
        self.select(h,"mgmtqtloaded")
        with patch.object(h.active_workspace,"operation_active",return_value=True):
            h._update_activity()
            self.assertFalse(h._manager_uninstall.isEnabled())
            h.uninstall_engine_dialog()
            self.assertFalse(h._pending_removals)
        h._update_activity()
        self.assertTrue(h._manager_uninstall.isEnabled())
        self.confirm_remove(h)
        self.assertTrue(path.is_dir())
        self.assertEqual(self.select(h,"mgmtqtloaded").text(2),"Uninstall on exit")
        h._manager_uninstall.click()
        self.assertFalse(h._pending_removals)
        self.assertTrue(path.is_dir())
        self.confirm_remove(h)
        self.close_host(h)
        self.assertFalse(path.exists())
        self.assertTrue(h.config_file.exists())

    def test_refresh_sees_external_install_and_both_stores(self):
        path=split(create(self.u,"mgmtqtshadow"))
        local=split(create(self.p,"mgmtqtshadow"))
        h=self.host()
        self.assertEqual(self.select(h,"mgmtqtshadow","Application").text(2),"Shadowed")
        path2=split(create(self.p,"mgmtqtadditional"))
        h.refresh_engines()
        self.assertEqual(self.select(h,"mgmtqtadditional").text(2),"Restart required")
        self.assertNotIn("mgmtqtadditional",[s.id for s in h.registry.specs()])
        self.assertTrue(path.exists() and path2.exists() and local.exists())


if __name__=="__main__":
    unittest.main(verbosity=2)
