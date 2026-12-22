"""Real host integration checks. Do not run against personal configuration."""
import os, sys, tempfile, unittest
from threading import Event
from time import monotonic, sleep
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QMessageBox
except ImportError:
    QApplication = None
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

@unittest.skipIf(QApplication is None,'PyQt6 unavailable')
class HostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                              XDG_CONFIG_HOME=str(self.home/'.config'), XDG_DATA_HOME=str(self.home/'.local/share'))
        self.env.start(); self.addCleanup(self.env.stop)
        self.legacy = self.home/'.config/brunonlinespace/qrawlina/qrawlina.conf'
        self.legacy.parent.mkdir(parents=True)
        self.legacy.write_text('[General]\nworkers=31\n')
        from PyQt6.QtCore import QSettings
        config = self.home/'.config/brunonlinespace/felina-fetcher/felina-fetcher.conf'
        settings = QSettings(str(config), QSettings.Format.IniFormat)
        settings.setValue('active_engine', 'qrawlina'); settings.sync()
        self.host = LindoMainWindow()
        self.w = self.host.active_workspace
        self.addCleanup(self.cleanup_host)

    def cleanup_host(self):
        self.host.finish_workers(self.app)
        self.host.close(); self.app.processEvents()

    def test_real_workspace_and_identity(self):
        self.assertIsInstance(self.host,QMainWindow)
        self.assertIsInstance(self.w,QWidget)
        self.assertNotIsInstance(self.w,QMainWindow)
        self.assertFalse(self.w.isWindow())
        self.assertEqual(self.host.engine_stack.count(),1)
        self.assertEqual(self.host.windowTitle(),'Qrawlina 0.4.1 — Felina Fetcher 0.2.7')
        self.assertIs(self.host.registry.workspace('qrawlina',self.host),self.w)
        self.assertEqual([a.text() for a in self.host.menuBar().actions()],['&File','&View','&Crawl','&Engines','&Help'])

    def test_configuration_isolation(self):
        self.w._set_speed_value(7); self.w._save_settings()
        self.assertEqual(self.w.settings.value('workers',type=int),7)
        self.assertEqual(self.legacy.read_text(),'[General]\nworkers=31\n')
        self.assertEqual(self.w.config_file,self.home/'.config/brunonlinespace/felina-fetcher/engines/qrawlina.conf')

    def test_layout_and_text_only_actions(self):
        self.host.show(); self.app.processEvents()
        for mode in (1,2,3,4):
            self.w.set_layout_mode(mode); self.app.processEvents()
            self.assertEqual(self.w.layout_mode,mode)
            self.assertTrue(self.w.layout_actions[mode].isChecked())
        self.assertTrue(self.w.start_action.icon().isNull())
        self.assertTrue(self.w.stop_action.icon().isNull())
        self.assertIsNone(self.w.primary_toggle_button.menu())
        self.assertEqual(self.w.start_action.shortcut().toString(),'F5')
        self.assertEqual(self.w.stop_action.shortcut().toString(),'Shift+F5')

    def test_all_active_layout_shortcuts(self):
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import Qt
        self.host.show()
        for spec in self.host.registry.specs():
            if not self.host.registry.availability(spec.id).selectable:
                continue
            self.assertTrue(self.host.activate_engine(spec.id))
            w=self.host.active_workspace
            ordered=[]
            for word in ("top", "right", "bottom", "left"):
                action=next(a for a in w.layout_actions.values() if a.text().lower().endswith(word) or
                            a.text().lower().endswith(word+" sidebar"))
                ordered.append(action)
            for i,action in enumerate(ordered,1):
                self.assertEqual(action.shortcut().toString(),f"Ctrl+{i}")
                key=(Qt.Key.Key_1,Qt.Key.Key_2,Qt.Key.Key_3,Qt.Key.Key_4)[i-1]
                self.app.processEvents()
                QTest.keyClick(w, key, Qt.KeyboardModifier.ControlModifier)
                self.app.processEvents()
                self.assertTrue(action.isChecked())
            for other in self.host.registry.workspaces():
                if other is not w:
                    self.assertTrue(all(a.shortcut().isEmpty() for a in other.layout_actions.values()))

    def until(self, condition, timeout=10):
        deadline=monotonic()+timeout
        while not condition() and monotonic()<deadline:
            self.app.processEvents(); sleep(.01)
        self.assertTrue(condition())

    def test_switching_and_status_isolation(self):
        self.host.show(); self.app.processEvents()
        q=self.w; self.until(lambda: q._discovery_worker is None and q._metadata_worker is None); q.status_message.setText('Qrawlina status')
        self.host.activate_engine('youlina'); y=self.host.active_workspace
        self.assertEqual(self.host.engine_stack.count(),2)
        self.assertEqual([a.text() for a in self.host.menuBar().actions()],['&File','&View','&Download','&Engines','&Help'])
        self.assertTrue(q.start_action.shortcut().isEmpty())
        self.assertEqual(y.start_action.shortcut().toString(),'F5')
        self.assertEqual(y.stop_action.shortcut().toString(),'Shift+F5')
        self.assertEqual(set(y.review_pages),{'results','errors','activity'})
        self.assertEqual(y.media_mode,'video'); self.assertEqual(y.video_format_choice,'mp4')
        self.assertEqual(y.video_quality_choice,'1080')
        for mode in (1,2,3,4):
            y.set_layout_mode(mode); self.app.processEvents()
            self.assertEqual(y.layout_mode,mode)
            self.assertTrue(y.layout_actions[mode].isChecked())
        y.status_message.setText('Youlina status')
        y.show_status_action.setChecked(False); y.toggle_status_bar()
        self.assertTrue(self.host.statusBar().isHidden())
        self.host.activate_engine('qrawlina')
        self.assertIs(self.host.active_workspace,q)
        self.assertTrue(y.start_action.shortcut().isEmpty())
        self.assertEqual(q.start_action.shortcut().toString(),'F5')
        self.assertEqual(q.status_message.text(),'Qrawlina status')
        self.assertTrue(self.host.statusBar().isHidden())  # Shared API 3 visibility.
        self.assertEqual(q.layout_mode,4)
        size=self.host.minimumSize()
        y._update_adaptive_window_constraints(compact=True)
        self.assertEqual(self.host.minimumSize(),size)
        self.host.activate_engine('youlina')
        self.assertIs(self.host.active_workspace,y)
        self.assertEqual(y.status_message.text(),'Youlina status')

    def test_independent_workers_and_shutdown_confirmation(self):
        from felina_fetcher.engines.qrawlina import workspace as qw
        from felina_fetcher.engines.youlina import workspace as yw
        q=self.w; self.host.show()
        q.download_folder=str(self.home/'crawl'); q.url_edit.setText('https://example.org/')
        q_started=Event(); y_started=Event()
        class Summary:
            def __init__(self, data): self.data=data
            def to_dict(self): return self.data
        class Crawler:
            def __init__(self,*args,**kwargs): pass
            def crawl(self,stop_event,on_log,on_progress):
                q_started.set(); stop_event.wait(30)
                return Summary({'stopped': True,'visited':1,'downloaded_files':0,'errors':0})
        def video(url, folder, *, stop_event, **kwargs):
            y_started.set(); stop_event.wait(30)
            return Summary({'stopped':True,'files':[],'media_mode':'video','output_dir':folder})
        with patch.object(qw,'SiteCrawler',Crawler), patch.object(yw,'download_youtube_video_isolated',video), patch.object(yw.YoulinaController,'_runtime_ready',return_value=True):
            q.start_crawl(); self.until(q_started.is_set)
            self.host.activate_engine('youlina'); y=self.host.active_workspace
            y.download_folder=str(self.home/'media'); y.url_edit.setText('https://www.youtube.com/watch?v=dQw4w9WgXcQ')
            y.start_download(); self.until(y_started.is_set)
            self.assertTrue(q.operation_active()); self.assertTrue(y.operation_active())
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.No) as prompt:
                self.host.close(); prompt.assert_called_once()
            self.assertFalse(q.worker.stop_event.is_set()); self.assertFalse(y.video_worker.stop_event.is_set())
            self.host.activate_engine('qrawlina'); y.stop_download()
            self.until(lambda: not y.operation_active())
            self.assertTrue(q.operation_active()); self.assertFalse(q.worker.stop_event.is_set())
            self.assertTrue(y._engine_notifications)
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                self.host.close(); self.until(lambda: self.host._shutdown_complete)
            self.assertFalse(q.operation_active()); self.assertFalse(y.operation_active())
            self.assertFalse(self.host.isVisible())

if __name__=='__main__': unittest.main(verbosity=2)
