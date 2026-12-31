"""No network, no installed media tools, no Qt required."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine_test_support import load_engine
load_engine('youlina')
from felina_fetcher.engines.youlina import runtime_support as rt
from felina_fetcher.engines.youlina.video_downloader import VideoCapabilities


class RuntimeTests(unittest.TestCase):
    def test_ready_and_incomplete_status(self):
        c = VideoCapabilities(True, True, "/tools/ffmpeg", "deno", "/tools/deno", "deno 2.4.0")
        ready = rt.RuntimeReport(c, "/tools/ffprobe")
        self.assertEqual(ready.blocking, ())
        self.assertTrue(ready.merge_ready)
        self.assertIn("deno 2.4.0", ready.describe())
        self.assertFalse(rt.RuntimeReport(c).merge_ready)
        missing = rt.RuntimeReport(VideoCapabilities(False, False))
        self.assertEqual(len(missing.blocking), 1)
        self.assertFalse(missing.merge_ready)
        self.assertIn("no", missing.describe().lower())

    def test_probe_only_checks_executable_locations_and_frozen_detector(self):
        with patch.object(rt, "bundle_directory", return_value=None), patch.object(rt, "detect_video_capabilities", return_value=VideoCapabilities(True, True)) as detector, patch.object(rt.shutil, "which", return_value="/usr/bin/ffprobe") as which:
            before = dict(os.environ)
            report = rt.probe_runtime()
            self.assertEqual(report.ffprobe_path, "/usr/bin/ffprobe")
            self.assertEqual(dict(os.environ), before)
            detector.assert_called_once_with()
            which.assert_called_once_with("ffprobe")

    def test_complete_native_bundle_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            bundle = root / "assets" / "runtime" / "linux-x86_64"
            bundle.mkdir(parents=True)
            with patch.object(rt, "__file__", str(root / "runtime_support.py")), patch.object(rt.platform, "system", return_value="Linux"), patch.object(rt.platform, "machine", return_value="AMD64"):
                self.assertIsNone(rt.bundle_directory())
                for name in ("deno", "ffmpeg", "ffprobe"):
                    file = bundle / name
                    file.write_text("fixture")
                    file.chmod(0o755)
                self.assertEqual(rt.bundle_directory(), bundle)
                with patch.dict(os.environ, {"PATH": "/system"}, clear=True):
                    with self.assertRaisesRegex(RuntimeError, "probe error"):
                        with rt.bundled_path() as path:
                            self.assertEqual(path, bundle)
                            self.assertEqual(os.environ["PATH"], str(bundle) + os.pathsep + "/system")
                            raise RuntimeError("probe error")
                    self.assertEqual(os.environ["PATH"], "/system")
                (bundle / "ffprobe").unlink()
                self.assertIsNone(rt.bundle_directory())

    def test_windows_fixture_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            bundle = root / "assets" / "runtime" / "windows-x86_64"
            bundle.mkdir(parents=True)
            for name in ("deno.exe", "ffmpeg.exe", "ffprobe.exe"):
                (bundle / name).write_bytes(b"fixture only")
            with patch.object(rt, "__file__", str(root / "runtime_support.py")), patch.object(rt.platform, "system", return_value="Windows"), patch.object(rt.platform, "machine", return_value="AMD64"):
                self.assertEqual(rt.bundle_directory(), bundle)
            self.assertIn("winget install --id DenoLand.Deno -e", rt.WINDOWS_COMMANDS)
            self.assertIn("winget install --id Gyan.FFmpeg -e", rt.WINDOWS_COMMANDS)

    def test_worker_dispatch_scope(self):
        from felina_fetcher.engines.youlina.entry import worker
        with patch.object(rt, "bundle_directory", return_value=None), patch("felina_fetcher.engines.youlina.video_downloader.video_worker_process_main", return_value=17) as run:
            self.assertEqual(worker(["request", "events", "result"]), 17)
            run.assert_called_once_with("request", "events", "result")
            self.assertEqual(worker([]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
