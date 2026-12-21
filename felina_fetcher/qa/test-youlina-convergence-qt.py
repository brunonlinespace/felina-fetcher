"""Production API 3 engines: shared presentation and typed choice state, no live network."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import Qt, QMimeData
except ImportError:
    QApplication=None

@unittest.skipIf(QApplication is None,"PyQt6 unavailable")
class ConvergenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name)
        self.env=patch.dict(os.environ,HOME=str(self.home),USERPROFILE=str(self.home),
                            XDG_CONFIG_HOME=str(self.home/'.config'),XDG_DATA_HOME=str(self.home/'.local/share'))
        self.env.start();self.addCleanup(self.env.stop)
        self.host=LindoMainWindow(self.home/'config')
        self.addCleanup(self.cleanup)
        self.host.show()
        for key in ("qrawlina","youlina"):
            self.assertTrue(self.host.registry.availability(key).selectable, self.host.registry.availability(key))
            self.assertTrue(self.host.activate_engine(key), self.host.registry.availability(key))
            self.assertIsInstance(self.host.active_workspace,UniversalWorkspace)
            self.app.processEvents()
        self.y=self.host.active_workspace
        self.q=self.host.registry.existing_workspace("qrawlina")

    def cleanup(self):
        self.host.finish_workers(self.app)
        self.host.close(); self.app.processEvents()

    def test_actual_workspace_and_static_helpers(self):
        self.assertIs(type(self.q)._build_ui,type(self.y)._build_ui)
        self.assertIs(type(self.q).apply_layout_mode,type(self.y).apply_layout_mode)
        self.assertTrue(self.q._parse_download_types_setting(None))
        self.assertEqual(self.q._lexical_path(Path("x")).name,"x")
        self.assertTrue(self.q._dialog_title("Test").startswith("Test"))
        self.assertEqual([self.q.log_tabs.tabText(i) for i in range(3)],[self.y.log_tabs.tabText(i) for i in range(3)])
        self.assertTrue(self.y.log_tabs.isMovable())
        self.assertIsNone(self.y.primary_toggle_button.menu())
        self.assertTrue(self.y.start_action.icon().isNull())
        self.assertTrue(self.y.stop_action.icon().isNull())
        self.assertIn(self.y.runtime_action,self.y.help_menu.actions())
        self.assertEqual(self.y.runtime_action.text(),"Runtime…")

    def test_controls_and_menus_bidirectional(self):
        y=self.y
        self.assertEqual(y.media_combo.currentData(),"video")
        self.assertEqual(y.format_combo.currentData(),"mp4")
        y.format_combo.setCurrentIndex(y.format_combo.findData("auto"))
        self.assertEqual(y.video_format_choice,"auto")
        self.assertTrue(y.format_output_actions[("video","auto")].isChecked())
        y.quality_combo.setCurrentIndex(y.quality_combo.findData("720"))
        self.assertEqual(y.video_quality_choice,"720")
        self.assertTrue(y.quality_output_actions["720"].isChecked())
        y.extras_combo.setCurrentIndex(y.extras_combo.findData(True))
        self.assertTrue(y.subtitles_action.isChecked())
        y.media_output_actions["audio"].trigger()
        self.assertEqual(y.media_combo.currentData(),"audio")
        self.assertFalse(y.quality_combo.isEnabled())
        self.assertFalse(y.extras_combo.isEnabled())
        self.assertFalse(y.subtitles_action.isChecked())
        self.assertFalse(y.subtitles_action.isEnabled())
        self.assertFalse(y.quality_output_menu.isEnabled())
        self.assertTrue(y.format_output_actions[("audio","m4a")].isVisible())
        self.assertFalse(y.format_output_actions[("video","mp4")].isVisible())
        y.format_output_actions[("audio","webm")].trigger()
        self.assertEqual(y.format_combo.currentData(),"webm")
        self.assertEqual(y.audio_format_choice,"webm")
        y.media_combo.setCurrentIndex(y.media_combo.findData("video"))
        self.assertEqual(y.format_combo.currentData(),"auto")
        self.assertEqual(y.quality_combo.currentData(),"720")
        self.assertTrue(y.quality_combo.isEnabled())
        self.assertTrue(y.extras_combo.isEnabled())
        self.assertTrue(y.media_output_actions["video"].isChecked())
        y.quality_output_actions["best"].trigger()
        self.assertEqual(y.quality_combo.currentData(),"best")
        y.subtitles_action.trigger()
        self.assertIs(y.extras_combo.currentData(),True)
        y.media_output_actions["audio"].trigger()
        self.assertEqual(y.format_combo.currentData(),"webm")
        self.assertTrue(y.format_output_actions[("audio","webm")].isChecked())

    def test_shared_geometry_reorder_and_operational_isolation(self):
        for mode in (1,4,2,3):
            self.y.set_layout_mode(mode)
            self.app.processEvents()
            self.assertTrue(self.host.activate_engine("qrawlina"))
            self.app.processEvents()
            self.assertEqual(self.q.layout_mode,mode)
            self.assertTrue(self.q.layout_actions[mode].isChecked())
            self.assertTrue(self.host.activate_engine("youlina"))
            self.app.processEvents()
            self.assertEqual(self.y.layout_mode,mode)
            self.assertEqual(self.y.workspace_splitter.indexOf(self.y.source_section),-1)
            self.assertEqual(self.y.workspace_splitter.indexOf(self.y.action_section),-1)
        self.y.log_tabs.tabBar().moveTab(0,2)
        self.assertEqual(self.y.review_tab_order,["errors","activity","results"])
        self.assertEqual(self.q.review_tab_order,["results","errors","activity"])
        self.y.set_default_tab("activity")
        self.assertEqual(self.q.default_tab_key,"results")
        self.y.show_status_action.setChecked(False)
        self.y.toggle_status_bar()
        self.assertTrue(self.host.activate_engine("qrawlina"))
        self.assertTrue(self.host.statusBar().isHidden())
        self.assertFalse(self.q.show_status_action.isChecked())
        self.assertTrue(self.y.start_action.shortcut().isEmpty())
        self.assertEqual(self.q.start_action.shortcut().toString(),"F5")

    def test_source_and_processing_dispatch_parameters(self):
        y=self.y
        mime=QMimeData(); mime.setText("https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual(y.url_edit._website_link_from_mime(mime),"https://youtu.be/dQw4w9WgXcQ")
        y.url_edit.setText("https://youtu.be/dQw4w9WgXcQ")
        y.format_output_actions[("video","webm")].trigger()
        y.quality_output_actions["480"].trigger()
        y.subtitles_action.trigger()
        with patch.object(y,"_start_video_download") as start:
            y.start_download()
            start.assert_called_once_with("https://youtu.be/dQw4w9WgXcQ",True,"video","webm","480")
        y.media_output_actions["audio"].trigger()
        y.format_output_actions[("audio","webm")].trigger()
        with patch.object(y,"_start_video_download") as start:
            y.start_download()
            start.assert_called_once_with("https://youtu.be/dQw4w9WgXcQ",False,"audio","webm","best")

    def test_busy_button_and_runtime_preservation(self):
        y=self.y
        y._set_video_running(True)
        self.assertEqual(y.primary_toggle_button.defaultAction(),y.stop_action)
        self.assertTrue(y.stop_action.isEnabled())
        self.assertFalse(y.media_combo.isEnabled())
        self.assertFalse(y.quality_combo.isEnabled())
        self.assertFalse(y.source_action.isEnabled())
        y._set_video_running(False)
        self.assertEqual(y.primary_toggle_button.defaultAction(),y.start_action)
        self.assertTrue(y.media_combo.isEnabled())
        self.assertTrue(y.start_action.isEnabled())

if __name__=="__main__": unittest.main(verbosity=2)
