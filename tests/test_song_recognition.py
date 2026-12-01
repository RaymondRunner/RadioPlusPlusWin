import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("radio_app", Path(__file__).resolve().parents[1] / "app.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class RecognitionTests(unittest.TestCase):
    def test_uploads_short_sample_only_on_call(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def read(self, *args):
                return json.dumps({"status": "success", "result": {
                    "artist": "Artist", "title": "Track"}}).encode()

        with patch("imageio_ffmpeg.get_ffmpeg_exe", return_value="ffmpeg"), \
             patch.object(app.subprocess, "run") as run, \
             patch.object(app, "urlopen", return_value=Response()) as upload:
            run.return_value.returncode = 0
            run.return_value.stdout = b"x" * 1200
            self.assertEqual(app.recognize_song("https://example.org/live", "private-token"),
                             "Artist — Track")
            args = run.call_args.args[0]
            self.assertEqual(args[args.index("-t") + 1], "12")
            self.assertEqual(args[args.index("-i") + 1], "https://example.org/live")
            request = upload.call_args.args[0]
            self.assertNotIn(b"https://example.org/live", request.data)
            self.assertIn(b"private-token", request.data)


if __name__ == "__main__":
    unittest.main()
