"""Hosted bookmark workflow and three-engine lifecycle; no internet needed."""
import os, sys, tempfile, unittest
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PyQt6.QtWidgets import QApplication, QWidget, QMainWindow, QMessageBox, QDialog, QLabel, QListWidget, QFileDialog
except ImportError:
    QApplication = None
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

@unittest.skipIf(QApplication is None, 'PyQt6 unavailable')
class SbooqydooHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = patch.dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root))
        env.start(); self.addCleanup(env.stop)
        self.legacy = self.root/'.config/brunonlinespace/sbooqydoo/sbooqydoo.conf'
        self.legacy.parent.mkdir(parents=True)
        self.legacy.write_text('[General]\nworkers=31\n')
        self.host = LindoMainWindow(self.root/'felina')
        self.addCleanup(self.close_host)
        self.host.show(); self.app.processEvents()
        self.host.activate_engine('sbooqydoo'); self.app.processEvents()
        self.w = self.host.active_workspace

    def close_host(self):
        self.host.finish_workers(self.app)
        self.host.close(); self.app.processEvents()

    def until(self, condition, timeout=15):
        deadline = monotonic()+timeout
        while not condition() and monotonic() < deadline:
            self.app.processEvents(); sleep(.005)
        self.assertTrue(condition())

    def test_workspace_menus_geometry_and_settings(self):
        w = self.w
        self.assertIsInstance(w, QWidget); self.assertNotIsInstance(w, QMainWindow)
        self.assertFalse(w.isWindow()); self.assertTrue(w.acceptDrops())
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        self.assertIsInstance(w, UniversalWorkspace)
        self.assertTrue(hasattr(w,'show_review_action'))
        self.assertEqual([a.text() for a in self.host.menuBar().actions()], ['&File','&View','&Analyse','&Engines','&Help'])
        self.assertEqual([w.log_tabs.tabText(i) for i in range(3)], ['Results','Errors','Activity'])
        self.assertEqual([w.result_tree.headerItem().text(i) for i in range(7)], ['Name','Organisation','Domain','URL','Result','Code','Meaning'])
        self.assertEqual([w.error_tree.headerItem().text(i) for i in range(4)], ['Errno / Type','Meaning','URL','Detail'])
        self.assertEqual(w.start_action.shortcut().toString(),'F5')
        self.assertEqual(w.reanalyse_report_action.shortcut().toString(),'Ctrl+R')
        self.assertEqual(w.report_mode,'combined')
        for mode in (1,2,3,4):
            w.set_layout_mode(mode); self.app.processEvents()
            self.assertTrue(w.layout_actions[mode].isChecked())
        w.show_code_guide(); self.assertTrue(w.code_guide_dialog.isVisible())
        w._set_speed_value(7); w._save_settings()
        self.assertEqual(w.settings.value('workers',type=int),7)
        self.assertEqual(self.legacy.read_text(),'[General]\nworkers=31\n')
        self.assertEqual(w.config_file,self.root/'felina/engines/sbooqydoo.conf')
        w.show_status_action.setChecked(False); w.toggle_status_bar(False)
        self.assertTrue(self.host.statusBar().isHidden())
        self.host.activate_engine('youlina'); self.app.processEvents()
        self.assertTrue(self.host.statusBar().isHidden())
        self.assertTrue(w.start_action.shortcut().isEmpty())
        self.assertFalse(w.code_guide_dialog.isVisible())
        size=self.host.minimumSize(); w.apply_engine_geometry()
        self.assertEqual(self.host.minimumSize(),size)
        self.host.activate_engine('qrawlina'); self.host.activate_engine('sbooqydoo')
        self.assertIs(self.host.active_workspace,w); self.assertEqual(self.host.engine_stack.count(),3)
        self.assertEqual(w.start_action.shortcut().toString(),'F5')
        self.assertTrue(self.host.statusBar().isHidden())
        # Distinct host and engine Abouts use the actual installed identities.
        host_about = self.host.show_about()
        self.assertEqual(host_about.windowTitle(), 'About — Felina Fetcher')
        engine_about = self.host.show_about(self.host._active_spec())
        self.assertEqual(engine_about.windowTitle(), 'About — Sbooqydoo')
        captured = [label.text() for label in engine_about.findChildren(QLabel)]
        self.assertIn('Version 0.2.0', captured)
        engine_about.close(); host_about.close()

    def test_offline_restore_duplicates_and_extraction_data(self):
        from felina_fetcher.engines.sbooqydoo.bookmark_engine import BookmarkResult, write_results_csv, load_analysis_reports
        report=self.root/'deadoralive.csv'
        write_results_csv(report,[BookmarkResult(0,'Alive','https://example.test/alive','Preserved',200),BookmarkResult(1,'Duplicate','https://example.test/alive','Lost',404)])
        original=report.read_bytes()
        with patch('requests.sessions.Session.request',side_effect=AssertionError('offline operation used network')):
            self.w._load_report_paths((report,))
            self.assertIsNone(self.w.worker)
            self.assertEqual(len(self.w._current_results),2)
            self.assertTrue(self.w.reanalyse_report_action.isEnabled())
            self.assertIs(self.w.primary_toggle_button.defaultAction(),self.w.reanalyse_report_action)
            self.assertFalse(self.w.start_action.isEnabled())
            self.assertTrue(self.w.extract_results_action.isEnabled())
            self.w.find_duplicates()
            self.w.result_search.setText('Alive'); self.w._filter_result_tree()
            from PyQt6.QtCore import Qt
            out=self.root/'extracted.csv'
            def select_preserved(dialog):
                values=dialog.findChild(QListWidget)
                for i in range(values.count()):
                    row=values.item(i)
                    if row.data(Qt.ItemDataRole.UserRole)=='Preserved':
                        row.setCheckState(Qt.CheckState.Checked)
                return QDialog.DialogCode.Accepted
            with patch.object(QDialog,'exec',select_preserved), patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'')):
                self.w.extract_results_action.trigger()
            rows,_=load_analysis_reports((out,)); self.assertEqual(len(rows),1)
        self.assertEqual(report.read_bytes(),original)
        self.assertIn('No network requests',self.w._session_log_path.read_text())

    def test_three_workers_and_partial_report_shutdown(self):
        from felina_fetcher.engines.qrawlina import workspace as qw
        from felina_fetcher.engines.youlina import workspace as yw
        from felina_fetcher.engines.sbooqydoo import workspace as sw
        from felina_fetcher.engines.sbooqydoo.bookmark_engine import BookmarkResult, write_results_csv
        s=self.w; q_started=Event(); y_started=Event(); s_started=Event()
        source=self.root/'bookmarks.csv'; source.write_text('Title,URL\nExample,https://example.test/\n')
        original=source.read_bytes(); s._set_target_file(source); s.report_folder=str(self.root/'reports')
        class Summary:
            def __init__(self,data): self.data=data
            def to_dict(self): return self.data
        class Crawler:
            def __init__(self,*args,**kwargs): pass
            def crawl(self,stop_event,on_log,on_progress):
                q_started.set(); stop_event.wait(30)
                return Summary({'stopped':True,'visited':1,'downloaded_files':0,'errors':0})
        def video(url,folder,*,stop_event,**kwargs):
            y_started.set(); stop_event.wait(30)
            return Summary({'stopped':True,'files':[],'media_mode':'video','output_dir':folder})
        class Checker:
            def __init__(self,source,folder,**kwargs): self.folder=Path(folder)
            def check(self,*,stop_event,on_log,on_progress,on_result):
                result=BookmarkResult(0,'Example','https://example.test/','Preserved',200)
                on_result(result); s_started.set(); stop_event.wait(30)
                report=write_results_csv(self.folder/'deadoralive.csv',[result])
                return Summary({'stopped':True,'total':1,'checked':1,'preserved':1,'lost':0,'errors':0,'output_dir':str(self.folder),'report_files':[str(report)]})
        with patch.object(qw,'SiteCrawler',Crawler), patch.object(yw,'download_youtube_video_isolated',video), patch.object(sw,'BookmarkChecker',Checker), patch.object(yw.YoulinaController,'_runtime_ready',return_value=True):
            s.start_check(); self.until(s_started.is_set)
            self.host.activate_engine('qrawlina'); q=self.host.active_workspace
            q.download_folder=str(self.root/'crawl'); q.url_edit.setText('https://example.org/'); q.start_crawl(); self.until(q_started.is_set)
            self.host.activate_engine('youlina'); y=self.host.active_workspace
            y.download_folder=str(self.root/'media'); y.url_edit.setText('https://www.youtube.com/watch?v=dQw4w9WgXcQ'); y.start_download(); self.until(y_started.is_set)
            self.assertTrue(all(w.operation_active() for w in (q,y,s)))
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.No) as prompt:
                self.host.close(); prompt.assert_called_once()
                self.assertIn('Sbooqydoo',prompt.call_args.args[2])
            self.assertFalse(any(w.stop_event.is_set() for w in (q.worker,y.video_worker,s.worker)))
            s.stop_check(); self.until(lambda:not s.operation_active())
            self.assertTrue(q.operation_active()); self.assertTrue(y.operation_active())
            self.assertTrue(list((self.root/'reports').rglob('deadoralive.csv')))
            self.assertTrue(s._engine_notifications)
            # Restart after full completion, then close with all engines active.
            s_started.clear(); self.host.activate_engine('sbooqydoo'); s.start_check(); self.until(s_started.is_set)
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                self.host.close(); self.until(lambda:self.host._shutdown_complete)
            self.assertFalse(any(w.operation_active() for w in (q,y,s)))
            self.assertFalse(self.host.isVisible())
            self.assertEqual(len(list((self.root/'reports').rglob('deadoralive.csv'))),2)
            self.assertEqual(source.read_bytes(),original)
            self.assertFalse(s._session_log_path.exists())


    def test_actual_checker_csv_workflow_and_report_delivery(self):
        import requests
        from felina_fetcher.engines.sbooqydoo.bookmark_engine import load_analysis_reports
        w=self.w
        source=self.root/'bookmarks.csv'
        source.write_text('Title,URL\nAlive,https://example.test/alive\nDuplicate,https://example.test/alive\nMissing,https://example.test/missing\nTimeout,https://example.test/timeout\n')
        original=source.read_bytes()
        w.report_folder=str(self.root/'reports'); w._sync_folder_display()
        with patch.object(QFileDialog,'getOpenFileName',return_value=(str(source),'')):
            w.choose_target_action.trigger()
        self.assertTrue(w.start_action.isEnabled())
        self.assertIs(w.primary_toggle_button.defaultAction(),w.start_action)
        w.find_duplicates_action.trigger()
        self.assertEqual(w.duplicates_group.childCount(),1)
        self.assertIn('BOOKMARKS',w.source_type_label.text())
        def fixture_get(url,**kwargs):
            if url.endswith('/timeout'):
                raise requests.exceptions.Timeout('fixture timeout')
            response=requests.Response()
            response.status_code=404 if url.endswith('/missing') else 200
            response.url=url
            response.headers['Content-Type']='text/plain'
            response._content=b'fixture';response._content_consumed=True
            return response
        with patch.object(requests,'get',side_effect=fixture_get) as get:
            w.start_action.trigger()
            self.until(lambda: not w.operation_active())
            self.assertEqual(get.call_count,4)
            self.assertEqual(w.preserved_group.childCount(),2)
            self.assertEqual(w.lost_group.childCount(),2)
            self.assertEqual(w.error_tree.topLevelItemCount(),1)
            self.assertEqual(len(w._current_results),4)
            report=next((self.root/'reports').rglob('deadoralive.csv'))
            rows,_=load_analysis_reports((report,))
            self.assertEqual(len(rows),4)
            self.assertEqual(sum(r.status=='Preserved' for r in rows),2)
            self.assertIn('Timeout',w.error_tree.topLevelItem(0).text(0))
            self.assertEqual(w.busy_bar.value(),4)
            w.primary_toggle_button.click()
            self.until(lambda: not w.operation_active())
            self.assertEqual(get.call_count,8)
            w.split_report_action.trigger()
            self.assertEqual(w.delivery_combo.currentData(),'split')
            w.start_action.trigger()
            self.until(lambda: not w.operation_active())
            self.assertEqual(get.call_count,12)
        alive=list((self.root/'reports').rglob('alive.csv'))
        dead=list((self.root/'reports').rglob('dead.csv'))
        self.assertEqual(len(alive),1); self.assertEqual(len(dead),1)
        self.assertEqual(source.read_bytes(),original)
        self.assertTrue(w.extract_results_action.isEnabled())
        self.assertFalse(w.stop_action.isEnabled())
        self.assertFalse(w.result_tree.isSortingEnabled())
        self.assertFalse(w.error_tree.isSortingEnabled())
        self.assertIn('Timeout',w.error_tree.topLevelItem(0).text(0))

    def test_drop_multi_reports_and_reanalysis_dispatch(self):
        from types import SimpleNamespace
        from PyQt6.QtCore import QMimeData,QUrl
        from felina_fetcher.engines.sbooqydoo.bookmark_engine import BookmarkResult,write_results_csv
        a=self.root/'a.csv';b=self.root/'b.csv'
        write_results_csv(a,[BookmarkResult(0,'A','https://example.test/a','Preserved',200)])
        write_results_csv(b,[BookmarkResult(1,'B','https://example.test/b','Lost',404)])
        mime=QMimeData(); mime.setUrls([QUrl.fromLocalFile(str(a)),QUrl.fromLocalFile(str(b))])
        event=SimpleNamespace(mimeData=lambda:mime,acceptProposedAction=lambda:None)
        with patch('requests.get',side_effect=AssertionError('offline report made request')):
            self.w.dropEvent(event)
        self.assertEqual(len(self.w._current_results),2)
        self.assertIs(self.w.primary_toggle_button.defaultAction(),self.w.reanalyse_report_action)
        with patch.object(self.w,'_start_check_sources') as start:
            self.w.primary_toggle_button.click()
            start.assert_called_once_with(self.w._imported_report_paths,reanalysis=True)
        self.w.log_tabs.tabBar().moveTab(0,2)
        self.assertEqual(self.w.review_tab_order,['errors','activity','results'])
        self.w.set_layout_mode(4)
        self.host.activate_engine('qrawlina');self.app.processEvents()
        self.assertEqual(self.host.active_workspace.layout_mode,4)
        self.host.activate_engine('sbooqydoo');self.app.processEvents()
        self.assertEqual(self.w.review_tab_order,['errors','activity','results'])


    def test_real_checker_cooperative_stop_writes_partial_report(self):
        import requests
        from felina_fetcher.engines.sbooqydoo.bookmark_engine import load_analysis_reports
        w=self.w
        source=self.root/'stop.csv'
        source.write_text('Title,URL\nFirst,https://example.test/first\nWait,https://example.test/wait\n')
        w._set_target_file(source);w.report_folder=str(self.root/'reports');w._set_speed_value(1)
        waiting=Event();release=Event()
        def fixture_get(url,**kwargs):
            if url.endswith('/wait'):
                waiting.set()
                if not release.wait(3): raise AssertionError('fixture was not released')
            response=requests.Response();response.status_code=200;response.url=url
            response.headers['Content-Type']='text/plain';response._content=b'x';response._content_consumed=True
            return response
        with patch.object(requests,'get',side_effect=fixture_get):
            try:
                w.start_action.trigger()
                self.until(lambda:waiting.is_set() and len(w._current_results)==1)
                self.assertIs(w.primary_toggle_button.defaultAction(),w.stop_action)
                self.assertFalse(w.import_report_action.isEnabled())
                w.primary_toggle_button.click()
                self.assertTrue(w.worker.stop_event.is_set())
            finally:
                release.set()
            self.until(lambda:not w.operation_active())
        report=next((self.root/'reports').rglob('deadoralive.csv'))
        rows,_=load_analysis_reports((report,))
        # The unchanged checker can collect an already in-flight response
        # while its future wait awakens after Stop. At least the first result
        # is persisted; either one or both completed results is valid.
        self.assertIn(len(rows),(1,2))
        self.assertTrue(any(row.name=="First" for row in rows))
        self.assertEqual(w.status_message.text(),'Stopped')
        self.assertTrue(w.start_action.isEnabled())

    def test_queued_completion_guard(self):
        from unittest.mock import Mock
        w=self.w
        pending=Mock(); pending.isRunning.return_value=False
        w.worker=pending
        try:
            with patch.object(w,'_start_check_sources') as start:
                w.start_check(); start.assert_not_called()
            self.assertTrue(w.operation_active()); self.assertFalse(w.shutdown_ready())
        finally: w.worker=None

if __name__=='__main__': unittest.main(verbosity=2)
