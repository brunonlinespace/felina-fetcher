"""Hosted Syndina: real worker and original feed/enclosure code, deterministic local transport."""
import csv
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from threading import Event
from time import monotonic, sleep
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QPlainTextEdit, QAbstractItemView, QFileDialog, QDialog, QMessageBox
except ImportError:
    QApplication = None

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
fixture_module = runpy.run_path(str(Path(__file__).with_name("test-syndina.py")))
RSS = fixture_module["RSS"]


@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class SyndinaConvergenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        LocalTransportTests = fixture_module["LocalTransportTests"]
        LocalTransportTests.setUpClass()
        cls.addClassCleanup(LocalTransportTests.tearDownClass)
        cls.base = LocalTransportTests.base

    def setUp(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = patch.dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root))
        env.start()
        self.addCleanup(env.stop)
        self.host = LindoMainWindow(self.root/"config")
        self.addCleanup(self.close_host)
        self.host.show()
        self.host.activate_engine("syndina")
        self.app.processEvents()
        self.w = self.host.active_workspace

    def close_host(self):
        self.host.finish_workers(self.app)
        self.host.close()
        self.app.processEvents()

    def until(self, condition, timeout=10):
        deadline = monotonic() + timeout
        while not condition() and monotonic() < deadline:
            self.app.processEvents()
            sleep(.005)
        self.assertTrue(condition())

    def parser(self, raw, **kwargs):
        self.assertEqual(raw, RSS)
        return {"version":"rss20", "feed":{"title":"Fixture Podcast"}, "entries":[
            {"title":"Episode A", "link":"episode-a", "published":"Fri, 18 Dec 2026 12:00:00 GMT",
             "summary":"Example summary", "itunes_duration":"12:34", "enclosures":[
                 {"href":"track.mp3", "type":"audio/mpeg", "length":"3"}]},
            {"title":"Episode B", "link":"episode-b", "summary":"Other summary", "enclosures":[
                {"href":"track.mp3","type":"audio/mpeg","length":"3"},
                {"href":"other.mp3","type":"audio/mpeg","length":"3"}]},
        ]}

    def fetch_fixture(self):
        import feedparser
        self.w.url_edit.setText(self.base + "/redirect")
        with patch.object(feedparser,"parse",self.parser):
            self.w.fetch_action.trigger()
            self.assertIsNotNone(self.w.worker)
            self.assertEqual(self.w.primary_toggle_button.defaultAction(), self.w.stop_action)
            self.until(lambda: self.w.worker is None)
        self.assertIsNotNone(self.w.feed)
        self.assertEqual(self.w.feed.final_url,self.base+"/feed")

    def test_provider_source_and_operational_settings(self):
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        from felina_fetcher.engines.syndina import workspace as sw
        w = self.w
        self.assertIsInstance(w, UniversalWorkspace)
        self.assertEqual(w.provider.count(),45)
        self.assertEqual(w.provider.completer().caseSensitivity(), Qt.CaseSensitivity.CaseInsensitive)
        self.assertEqual(w.provider.completer().filterMode(), Qt.MatchFlag.MatchContains)
        self.assertEqual(w.limit.value(),100)
        self.assertEqual(w.timeout.value(),15)
        self.assertEqual(w.timeout.suffix()," s")
        with patch.object(sw.feed_engine,"fetch_feed") as network:
            idx=w.provider.findText("NPR Planet Money"); self.assertGreater(idx,0)
            w.provider.activated.emit(idx)
            url=w.provider.itemData(idx)
            self.assertEqual(w.url_edit.text(),url)
            w.provider.lineEdit().setText("npr planet money")
            w.provider_typed()
            self.assertEqual(w.url_edit.text(),url)
            w.provider_selected(0); self.assertEqual(w.url_edit.text(),"")
            self.assertFalse(w.fetch_action.isEnabled())
            # Real dialog construction and its existing transaction via store.
            def manage(dialog):
                self.assertIsInstance(dialog,sw.ProviderDialog)
                sw.save_personal(w.providers_path,{"Personal feed":self.base+"/feed"},expected={})
                return QDialog.DialogCode.Accepted
            with patch.object(sw.ProviderDialog,"exec",manage):
                w.manage_action.trigger()
            self.assertEqual(w.provider.count(),46)
            self.assertEqual(w.providers["Personal feed"], self.base+"/feed")
            network.assert_not_called()
        w.folder.setText(str(self.root/"new downloads"));w.limit.setValue(23);w.timeout.setValue(8)
        for mode in (1,4,2,3):
            w.set_layout_mode(mode); self.app.processEvents()
            self.assertEqual(w.folder.text(),str(self.root/"new downloads"))
        w.url_edit.setText(self.base+"/feed")
        w._save_settings()
        self.assertEqual(w.settings.value("folder"),str(self.root/"new downloads"))
        self.assertEqual(w.settings.value("limit",type=int),23)
        self.assertEqual(w.settings.value("timeout",type=int),8)
        self.assertEqual(w.settings.value("feed_url"),self.base+"/feed")

    def test_actual_worker_fetch_preview_selection_filter_and_download(self):
        w=self.w
        self.fetch_fixture()
        self.assertEqual(w.feed_heading.text(),"Fixture Podcast — 2 / 2 entries")
        self.assertEqual(w.log_tabs.tabText(w._review_index("entries")),"Entries (2)")
        self.assertEqual(w.log_tabs.tabText(w._review_index("enclosures")),"Enclosures (3)")
        self.assertIsInstance(w.summary,QPlainTextEdit)
        self.assertTrue(w.summary.isReadOnly())
        self.assertEqual(w.summary.document().maximumBlockCount(),20000)
        self.assertEqual(w.entries.selectionMode(),QAbstractItemView.SelectionMode.ExtendedSelection)
        self.assertFalse(w.entries.rootIsDecorated())
        self.assertTrue(w.entries.alternatingRowColors())
        a,b=(w.entries.topLevelItem(i) for i in range(2))
        a.setSelected(True)
        self.assertIn("Example summary",w.summary.toPlainText())
        b.setSelected(True)
        self.assertEqual(set(w.selected_enclosures()),{self.base+"/track.mp3",self.base+"/other.mp3"})
        w.search.setText("Episode A")
        self.assertFalse(b.isSelected()); self.assertTrue(b.isHidden())
        self.assertEqual(w.selected_enclosures(),(self.base+"/track.mp3",))
        w.search.clear()
        # Selecting on a wrapped page must not use the raw tree as currentWidget.
        w.log_tabs.setCurrentWidget(w.review_pages["enclosures"])
        for i in range(w.enclosures.topLevelItemCount()):w.enclosures.topLevelItem(i).setSelected(True)
        self.assertEqual(len(w.selected_enclosures()),2)
        w.folder.setText(str(self.root/"downloads"))
        w.download_action.trigger()
        self.assertEqual(w.primary_toggle_button.defaultAction(),w.stop_action)
        self.until(lambda:w.worker is None)
        self.assertEqual(w.status_message.text(),"Completed")
        self.assertEqual(w.download_table.topLevelItemCount(),2)
        self.assertEqual(w.download_count.text(),"Downloaded Files: 2")
        self.assertEqual({p.name:p.read_bytes() for p in (self.root/"downloads").iterdir()},
                         {"track.mp3":b"abc","other.mp3":b"abc"})
        self.assertEqual(w.primary_toggle_button.defaultAction(),w.fetch_action)
        w.log_tabs.setCurrentWidget(w.review_pages["downloads"])
        self.assertFalse(w.download_action.isEnabled())
        from felina_fetcher.engines.syndina import workspace as sw
        with patch.object(sw.QDesktopServices,"openUrl") as opened:
            w.open_download(w.download_table.topLevelItem(0))
            self.assertEqual(opened.call_args.args[0].toLocalFile(),str(self.root/"downloads"))
            w.open_entry(a)
            self.assertEqual(opened.call_args.args[0].toString(),self.base+"/episode-a")

    def test_exports_and_controls(self):
        w=self.w
        self.assertFalse(w.export_json.isEnabled())
        self.assertFalse(w.export_csv.isEnabled())
        self.assertFalse(w.export_xml.isEnabled())
        self.fetch_fixture()
        for kind, action in (("xml",w.export_xml),("json",w.export_json),("csv",w.export_csv)):
            p=self.root/("result."+kind)
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(p),"")):
                action.trigger()
            self.assertTrue(p.is_file())
        self.assertEqual((self.root/"result.xml").read_bytes(),RSS)
        data=json.loads((self.root/"result.json").read_text())
        self.assertEqual(len(data["items"]),2)
        with (self.root/"result.csv").open(encoding="utf-8-sig") as f:
            self.assertEqual([x["Title"] for x in csv.DictReader(f)],["Episode A","Episode B"])
        w.show_review_action.setChecked(False);w.toggle_review()
        w.filter_action.trigger();self.app.processEvents()
        self.assertTrue(w.show_review_action.isChecked())
        self.assertTrue(w.search.hasFocus())
        self.assertIsNone(w.clear_log_button)

    def test_worker_cancel_and_error(self):
        from felina_fetcher.engines.syndina import workspace as sw
        w=self.w
        entered=Event()
        def wait_for_cancel(*args,**kwargs):
            entered.set()
            if not kwargs["cancel"].wait(5):raise RuntimeError("test cancellation deadline")
            raise sw.Cancelled()
        w.url_edit.setText(self.base+"/feed")
        with patch.object(sw.feed_engine,"fetch_feed",wait_for_cancel):
            w.fetch_action.trigger();self.until(entered.is_set)
            self.assertTrue(w.stop_action.isEnabled())
            self.assertFalse(w.fetch_action.isEnabled())
            w.stop_action.trigger()
            self.assertFalse(w.stop_action.isEnabled())
            self.until(lambda:w.worker is None)
        self.assertEqual(w.status_message.text(),"Cancelled")
        w.url_edit.setText(self.base+"/404")
        w.fetch_action.trigger()
        self.until(lambda:w.worker is None)
        self.assertEqual(w.status_message.text(),"Failed")
        self.assertGreater(len(w.errors),0)
        self.assertTrue(w.error_log.toPlainText())
        self.assertTrue(w.fetch_action.isEnabled())

    def test_review_layout_and_shared_lifecycle(self):
        w=self.w
        self.assertEqual([a.text() for a in self.host.menuBar().actions()],
                         ["&File","&View","&Fetch","&Engines","&Help"])
        self.assertEqual([w.log_tabs.tabText(i) for i in range(5)],["Entries","Enclosures","Downloads","Errors","Activity"])
        self.assertTrue(w.log_tabs.isMovable())
        self.assertEqual([s.toString() for s in w.stop_action.shortcuts()],["Shift+F5","Esc"])
        for mode,key in ((1,"Ctrl+1"),(4,"Ctrl+2"),(2,"Ctrl+3"),(3,"Ctrl+4")):
            w.layout_actions[mode].trigger();self.host.resize(960,600)
            for _ in range(8):self.app.processEvents()
            self.assertEqual(w.layout_mode,mode)
            self.assertEqual(w.layout_actions[mode].shortcut().toString(),key)
            self.assertGreater(w.review_panel.width(),0)
            self.assertGreater(w.review_panel.height(),0)
            self.assertGreaterEqual(w.summary.height(),46)
            self.assertGreater(w.configuration_scroll.height(),0)
            self.assertLess(w.workspace_splitter.geometry().bottom(),w.action_section.geometry().top())
        w.log_tabs.tabBar().moveTab(w._review_index("downloads"),0)
        w.set_default_tab("enclosures")
        w._save_settings()
        for eid in ("qrawlina","youlina","sbooqydoo"):
            self.host.activate_engine(eid);self.app.processEvents()
            self.assertEqual(self.host.active_workspace.layout_mode,3)
            self.assertEqual(w.stop_action.shortcuts(),[])
            self.assertFalse(w.manage_action.isEnabled())
        self.host.activate_engine("syndina");self.app.processEvents()
        self.assertIs(self.host.active_workspace,w)
        self.assertEqual(w._review_index("downloads"),0)
        self.assertEqual(w.default_tab_key,"enclosures")
        self.assertEqual([s.toString() for s in w.stop_action.shortcuts()],["Shift+F5","Esc"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
