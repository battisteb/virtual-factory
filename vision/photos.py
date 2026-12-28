"""Reads the photos: one folder per object, each with its good and damaged pictures.

  data/raw/can1/good/*.jpg     data/raw/can1/defect/*.jpg     data/raw/can2/good/...
French folder names (bon, defaut) work too."""
import pathlib

import cv2
import numpy as np

KINDS = {"good": "good", "bon": "good", "defect": "defect", "defaut": "defect", "défaut": "defect"}
READABLE = {".jpg", ".jpeg", ".png", ".webp"}


def read(path):
    """The picture, turned upright as the phone recorded it. Works with accents in Windows paths."""
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def load(folder):
    """[(object, kind, file, picture)], and the files that could not be read."""
    photos, refused = [], []
    for path in sorted(pathlib.Path(folder).glob("*/*/*")):
        kind = KINDS.get(path.parent.name.lower())
        if kind is None or not path.is_file():
            continue
        image = read(path) if path.suffix.lower() in READABLE else None
        if image is None:
            refused.append(path)
        else:
            photos.append((path.parent.parent.name, kind, path, image))
    return photos, refused
