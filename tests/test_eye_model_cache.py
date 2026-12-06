"""First-run download and offline reuse of the webcam keyboard's model."""
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nzeus_mind import gaze


class EyeModelCacheTests(unittest.TestCase):
    def test_failed_download_can_be_retried_and_then_used_offline(self):
        complete = b"complete test model"
        checksum = hashlib.sha256(complete).hexdigest()
        with tempfile.TemporaryDirectory() as folder, patch.object(gaze, "MODEL_SHA256", checksum):
            model = Path(folder) / "face_landmarker.task"
            with patch("urllib.request.urlopen", return_value=io.BytesIO(b"partial")):
                with self.assertRaises(OSError):
                    gaze.fetch_model(model)
            self.assertEqual(list(model.parent.iterdir()), [])

            model.write_bytes(b"invalid cached model")
            with patch("urllib.request.urlopen", return_value=io.BytesIO(complete)):
                self.assertEqual(gaze.fetch_model(model), model)
            with patch("urllib.request.urlopen", side_effect=AssertionError("unnecessary download")):
                self.assertEqual(gaze.fetch_model(model), model)
            self.assertEqual(model.read_bytes(), complete)


if __name__ == "__main__":
    unittest.main()
