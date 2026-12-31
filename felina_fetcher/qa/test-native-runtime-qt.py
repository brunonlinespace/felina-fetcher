"""GUI readiness gates; never execute a real downloader."""
import os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    QApplication = None

@unittest.skipIf(QApplication is None, "PyQt6 unavailable")
class RuntimeQtTests(unittest.TestCase):
    def test_missing_runtime_never_creates_job(self):
        from felina_fetcher.core.discovery import discover_specs
        from felina_fetcher.gui.main_window import LindoMainWindow
        from engine_test_support import load_engine
        load_engine("youlina")
        from felina_fetcher.engines.youlina.runtime_support import RuntimeReport, VideoCapabilities
        from felina_fetcher.engines.youlina import workspace
        app = QApplication.instance() or QApplication([])
        spec = next(s for s in discover_specs() if s.id == 'youlina')
        with tempfile.TemporaryDirectory() as folder, patch('felina_fetcher.core.engine_registry.find_spec', return_value=object()):
            host = LindoMainWindow(folder)
            host.activate_engine(spec.id)
            try:
                win = host.active_workspace
                self.assertIsNotNone(win)
                self.assertIn(win.runtime_action, win.help_menu.actions())
                report = RuntimeReport(VideoCapabilities(False, True))
                with patch.object(workspace, 'probe_runtime', return_value=report), patch.object(win, 'show_runtime') as show, patch.object(win, '_create_job_folder') as make:
                    win._start_video_download('https://www.youtube.com/watch?v=s_nc1IVoMxc', False, 'video', 'auto', 'best')
                    show.assert_called_once_with(report)
                    make.assert_not_called()
                    self.assertIsNone(win.video_worker)
                ready = RuntimeReport(VideoCapabilities(True, True, '/ffmpeg', 'deno', '/deno', 'deno 2.4.0'), '/ffprobe')
                with patch.object(workspace, 'probe_runtime', return_value=ready), patch.object(win, '_create_job_folder', return_value=None) as make:
                    win._start_video_download('https://www.youtube.com/watch?v=s_nc1IVoMxc', False, 'video', 'auto', 'best')
                    make.assert_called_once_with()
            finally:
                host.finish_workers(app); host.close()

if __name__ == '__main__':
    unittest.main(verbosity=2)
