import unittest

from package_release import PACKAGE, REQUIRED, validate


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.files = [PACKAGE + name for name in REQUIRED] + ["SilverPalace/SilverPalace.exe"]

    def test_runtime_only(self):
        validate(self.files, ["silverpalace.look", "silverpalace.pilot", "cv2", "numpy.core"])

    def test_missing_program_data(self):
        for i in range(len(REQUIRED)):
            with self.assertRaises(ValueError):
                validate(self.files[:i] + self.files[i + 1 :], [])

    def test_models_and_binary_blobs(self):
        for extra in ("x/det.onnx", "x/ui.npz", "x/weights.pt", "cv2/opencv_videoio_ffmpeg4130_64.dll", "auto.log"):
            with self.assertRaises(ValueError):
                validate(self.files + [extra], [])

    def test_ml_runtimes_and_dev_tools(self):
        for name in ("torch", "torch.cuda", "onnxruntime.capi", "onnxocr.onnx_paddleocr", "pytest", "mss.tools"):
            with self.assertRaises(ValueError):
                validate(self.files, [name])
