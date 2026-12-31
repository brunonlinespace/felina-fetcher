#!/usr/bin/env python3
"""Dependency-light tests for Youlina's URL gate and helper behavior."""
from __future__ import annotations

from pathlib import Path
from threading import Event, Thread
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine_test_support import load_engine
PROGRAM_DIR = load_engine("youlina")
sys.path.insert(0, str(PROGRAM_DIR))

from video_downloader import (  # noqa: E402
    _native_format_plan,
    download_youtube_video,
    download_youtube_video_isolated,
    normalise_youtube_url,
)


class VideoDownloaderTests(unittest.TestCase):
    def test_watch_url_normalises_and_drops_playlist_context(self):
        url = normalise_youtube_url(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=abc&t=30"
        )
        self.assertEqual(url, "https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    def test_youtu_be_normalises(self):
        url = normalise_youtube_url("https://youtu.be/dQw4w9WgXcQ?t=30")
        self.assertEqual(url, "https://youtu.be/dQw4w9WgXcQ")

    def test_playlist_rejected(self):
        with self.assertRaises(ValueError):
            normalise_youtube_url("https://www.youtube.com/playlist?list=PL123")

    def test_non_youtube_host_rejected(self):
        with self.assertRaises(ValueError):
            normalise_youtube_url("https://example.com/watch?v=dQw4w9WgXcQ")

    def test_embedded_credentials_rejected(self):
        with self.assertRaises(ValueError):
            normalise_youtube_url("https://user:pass@youtube.com/watch?v=dQw4w9WgXcQ")

    def test_single_video_does_not_use_yt_dlp_max_downloads_counter(self):
        captured = {}

        class FakeBackend:
            class DownloadCancelled(RuntimeError):
                pass

            class DownloadError(RuntimeError):
                pass

            class YoutubeDL:
                def __init__(self, options):
                    captured.update(options)
                    self.options = options

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

                def extract_info(self, url, download=True):
                    folder = Path(self.options["paths"]["home"])
                    (folder / "fixture [dQw4w9WgXcQ].mp4").write_bytes(b"fixture")
                    return {"title": "fixture", "id": "dQw4w9WgXcQ"}

        with tempfile.TemporaryDirectory() as temp_dir:
            job = Path(temp_dir) / "job"
            job.mkdir()
            summary = download_youtube_video(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                job,
                _backend=FakeBackend,
            )
            self.assertFalse(summary.stopped)
            self.assertEqual(summary.downloaded_files, 1)
            self.assertNotIn("max_downloads", captured)
            self.assertTrue(captured.get("noplaylist"))
            self.assertEqual(captured.get("allowed_extractors"), ["^youtube$"])

    def test_native_video_presets_never_request_transcoding(self):
        mp4, mp4_single, mp4_sort = _native_format_plan(
            "video", "mp4", "1080", ffmpeg_available=True
        )
        self.assertEqual(
            mp4,
            "bv*[ext=mp4][height<=?1080]+ba[ext=m4a]/b[ext=mp4][height<=?1080]",
        )
        self.assertEqual(mp4_single, "b[ext=mp4][height<=?1080]")
        self.assertEqual(mp4_sort, [])

        webm, webm_single, webm_sort = _native_format_plan(
            "video", "webm", "720", ffmpeg_available=True
        )
        self.assertEqual(
            webm,
            "bv*[ext=webm][height<=?720]+ba[ext=webm]/b[ext=webm][height<=?720]",
        )
        self.assertEqual(webm_single, "b[ext=webm][height<=?720]")
        self.assertEqual(webm_sort, [])

        auto, auto_single, auto_sort = _native_format_plan(
            "video", "auto", "best", ffmpeg_available=True
        )
        self.assertEqual(auto, "bv*+ba/b")
        self.assertEqual(auto_single, "b")
        self.assertEqual(auto_sort, [])

    def test_audio_only_presets_select_native_audio_streams(self):
        m4a, m4a_retry, m4a_sort = _native_format_plan(
            "audio", "m4a", "best", ffmpeg_available=True
        )
        self.assertEqual(m4a, "ba[ext=m4a]/ba[acodec^=mp4a]")
        self.assertEqual(m4a_retry, m4a)
        self.assertEqual(m4a_sort, [])

        webm, webm_retry, webm_sort = _native_format_plan(
            "audio", "webm", "best", ffmpeg_available=True
        )
        self.assertIn("acodec=opus", webm)
        self.assertEqual(webm_retry, webm)
        self.assertEqual(webm_sort, [])

    def test_audio_only_download_accepts_native_m4a_as_media(self):
        captured = {}

        class FakeBackend:
            class DownloadCancelled(RuntimeError):
                pass

            class DownloadError(RuntimeError):
                pass

            class YoutubeDL:
                def __init__(self, options):
                    captured.update(options)
                    self.options = options

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

                def extract_info(self, url, download=True):
                    folder = Path(self.options["paths"]["home"])
                    (folder / "fixture [dQw4w9WgXcQ].m4a").write_bytes(b"native-audio")
                    return {"title": "fixture", "id": "dQw4w9WgXcQ"}

        with tempfile.TemporaryDirectory() as temp_dir:
            job = Path(temp_dir) / "job"
            job.mkdir()
            summary = download_youtube_video(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                job,
                media_mode="audio",
                format_choice="m4a",
                quality="best",
                _backend=FakeBackend,
            )
            self.assertFalse(summary.stopped)
            self.assertEqual(summary.media_mode, "audio")
            self.assertEqual(summary.format_choice, "m4a")
            self.assertEqual(summary.downloaded_files, 1)
            self.assertNotIn("postprocessors", captured)
            self.assertNotIn("merge_output_format", captured)
            self.assertNotIn("recodevideo", captured)
            self.assertEqual(captured.get("format"), "ba[ext=m4a]/ba[acodec^=mp4a]")


    def test_transient_403_reextracts_and_resumes_partial(self):
        attempts = []
        option_snapshots = []

        class FlakyBackend:
            class DownloadCancelled(RuntimeError):
                pass

            class DownloadError(RuntimeError):
                pass

            class YoutubeDL:
                def __init__(self, options):
                    self.options = options
                    option_snapshots.append(dict(options))

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    return False

                def extract_info(self, url, download=True):
                    folder = Path(self.options["paths"]["home"])
                    attempts.append(url)
                    partial = folder / "fixture [dQw4w9WgXcQ].mp4.part"
                    final = folder / "fixture [dQw4w9WgXcQ].mp4"
                    if len(attempts) == 1:
                        partial.write_bytes(b"partial-media")
                        raise FlakyBackend.DownloadError(
                            "ERROR: unable to download video data: HTTP Error 403: Forbidden"
                        )
                    self_test = partial.read_bytes()
                    if self_test != b"partial-media":
                        raise AssertionError("partial data was discarded before retry")
                    partial.unlink()
                    final.write_bytes(b"completed-media")
                    return {"title": "fixture", "id": "dQw4w9WgXcQ"}

        logs = []
        with tempfile.TemporaryDirectory() as temp_dir:
            job = Path(temp_dir) / "job"
            job.mkdir()
            summary = download_youtube_video(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                job,
                on_log=logs.append,
                _backend=FlakyBackend,
                _retry_delay_seconds=0.0,
            )
            self.assertFalse(summary.stopped)
            self.assertEqual(len(attempts), 2)
            self.assertEqual(summary.downloaded_files, 1)
            self.assertTrue((job / "fixture [dQw4w9WgXcQ].mp4").is_file())
            self.assertFalse(any(path.suffix == ".part" for path in job.iterdir()))
            self.assertTrue(all(options.get("continuedl") for options in option_snapshots))
            self.assertTrue(all(options.get("retries") == 10 for options in option_snapshots))
            self.assertTrue(any("re-extracting YouTube media URLs" in line for line in logs))

    def test_isolated_stop_terminates_blocked_worker_promptly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            job = Path(temp_dir) / "job"
            job.mkdir()
            stop_event = Event()

            def request_stop() -> None:
                time.sleep(0.20)
                stop_event.set()

            stopper = Thread(target=request_stop, daemon=True)
            stopper.start()
            started = time.monotonic()
            summary = download_youtube_video_isolated(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                job,
                stop_event=stop_event,
                _worker_command=[sys.executable, "-c", "import time; time.sleep(30)"],
            )
            elapsed = time.monotonic() - started
            stopper.join(timeout=1)
            self.assertTrue(summary.stopped)
            self.assertLess(elapsed, 5.0, f"Stop took too long: {elapsed:.2f}s")
            self.assertEqual(list(job.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
