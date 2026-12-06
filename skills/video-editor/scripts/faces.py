"""Print the largest face as path, top, bottom, left, right (tab-separated), or path and '-'."""
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor_platform import MODEL


class FaceDetector:
    def __init__(self):
        if not MODEL.is_file():
            raise FileNotFoundError(f"Missing {MODEL}. Run this skill's setup.")
        # Read with Python so Windows usernames with Unicode work with OpenCV too.
        model = np.frombuffer(MODEL.read_bytes(), dtype=np.uint8)
        self.detector = cv2.FaceDetectorYN.create("onnx", model, (), (540, 960))

    def largest(self, image):
        width, height = image.size
        pixels = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(pixels)
        if faces is None:
            return None
        x, y, w, h = max(faces, key=lambda face: face[2] * face[3])[:4]
        return (max(0, round(y)), min(height, round(y + h)),
                max(0, round(x)), min(width, round(x + w)))


if __name__ == "__main__":
    detector = FaceDetector()
    for path in sys.argv[1:]:
        try:
            with Image.open(path) as image:
                box = detector.largest(image)
        except OSError:
            box = None
        print(path, *(box if box is not None else ("-",)), sep="\t")
