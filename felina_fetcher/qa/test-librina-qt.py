"""Actual shared-workspace integration using local deterministic network fixtures."""
import os,sys,tempfile,unittest,time
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
except ImportError:
    QApplication=None

@unittest.skipIf(QApplication is None,"PyQt6 unavailable")
class LibrinaQt(unittest.TestCase):
    def test_search_download_preview_library_and_shortcuts(self):
        from felina_fetcher.core.discovery import discover_specs
        from felina_fetcher.gui.main_window import LindoMainWindow
        from engine_test_support import load_engine
        load_engine("libralina")
        from felina_fetcher.engines.libralina import core,workspace
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,HOME=tmp,USERPROFILE=tmp):
            specs=tuple(replace(s,dependencies=(),optional_dependencies=()) for s in discover_specs())
            with patch("felina_fetcher.gui.main_window.discover_specs",return_value=specs):
                host=LindoMainWindow(Path(tmp)/"config")
            try:
                host.show();app.processEvents()
                self.assertTrue(host.activate_engine("libralina"))
                w=host.active_workspace
                self.assertIsInstance(w,UniversalWorkspace)
                w.folder.setText(str(Path(tmp)/"library"));w.sources=["gutenberg"]
                w.query_edit.setText("Book")
                book=core.BookRecord("gutenberg","one","Book",["Writer"],formats={"pdf":"https://example.org/one.pdf"},license_info="Public Domain")
                class Response:
                    def __enter__(self):return self
                    def __exit__(self,*a): pass
                    def iter_content(self,**kw):yield b"%PDF-1.4 fixture"
                def wait():
                    deadline=time.monotonic()+5
                    while w.worker is not None and time.monotonic()<deadline:
                        app.processEvents();time.sleep(.01)
                    self.assertIsNone(w.worker)
                with patch.dict(workspace.ADAPTERS,{"gutenberg":lambda *a: [book]}):
                    QTest.keyClick(w.query_edit,Qt.Key.Key_F5);app.processEvents();wait()
                self.assertEqual(w.results.topLevelItemCount(),1)
                row=w.results.topLevelItem(0);w.results.setCurrentItem(row);row.setSelected(True)
                app.processEvents()
                self.assertIn("Writer",w.result_preview.toPlainText())
                self.assertTrue(w.download_action.isEnabled())
                w.metadata_only.setChecked(True)
                w.download_action.trigger();wait()
                self.assertEqual(w.library.topLevelItem(0).text(3),"Metadata saved")
                w.metadata_only.setChecked(False)
                with patch.object(core.PoliteClient,"get",return_value=Response()):
                    w.download_action.trigger();wait()
                self.assertEqual(w.library.topLevelItem(0).text(3),"Downloaded")
                w.refresh_library()
                self.assertEqual(w.library.topLevelItemCount(),1)
                for key,mode in ((Qt.Key.Key_1,1),(Qt.Key.Key_2,4),(Qt.Key.Key_3,2),(Qt.Key.Key_4,3)):
                    QTest.keyClick(w.query_edit,key,Qt.KeyboardModifier.ControlModifier);app.processEvents()
                    self.assertEqual(w.layout_mode,mode)
                self.assertTrue(w.result_preview.isVisible())
                from threading import Event
                entered=Event()
                def slow(client,*args):
                    entered.set()
                    client.cancel.wait(3)
                    core.check_cancel(client.cancel)
                    return []
                with patch.dict(workspace.ADAPTERS,{"gutenberg":slow}):
                    w.start_action.trigger()
                    self.assertTrue(entered.wait(1))
                    QTest.keyClick(w.query_edit,Qt.Key.Key_Escape)
                    app.processEvents()
                    wait()
                self.assertEqual(w.status_message.text(),"Stopped")
            finally:
                host.finish_workers(app);host.close();app.processEvents()

if __name__=="__main__":unittest.main(verbosity=2)
