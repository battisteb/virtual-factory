"""Learns from good parts and reports honest results on parts the model never saw.

  python vision/train.py data/raw          folders good/ and defect/ of photos
  python vision/train.py --synthetic       drawn caps, to check the software only"""
import argparse
import pathlib
import sys

import cv2
import numpy as np

from inspector import DEFECT, GOOD, UNSURE, Inspector
from synthetic import DEFECTS, cap

parser = argparse.ArgumentParser()
parser.add_argument("photos", nargs="?")
parser.add_argument("--synthetic", action="store_true")
parser.add_argument("--out", default="data/model.npz")
args = parser.parse_args()
rng = np.random.default_rng(7)

if args.synthetic:
    good = [cap(rng) for _ in range(120)]
    bad = [(kind, cap(rng, kind)) for kind in DEFECTS for _ in range(25)]
elif args.photos:
    def photos(kind):
        files = sorted((pathlib.Path(args.photos) / kind).glob("*.png"))
        return [(f.stem, cv2.imread(str(f))) for f in files]
    good, bad = [image for _, image in photos("good")], [("defect", image) for _, image in photos("defect")]
else:
    sys.exit(__doc__)

order = rng.permutation(len(good))
cut = int(len(good) * 0.6)
model = Inspector.learn([good[i] for i in order[:cut]])
pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
model.save(args.out)

groups = {"good": [good[i] for i in order[cut:]]}
for kind, image in bad:
    groups.setdefault(kind, []).append(image)
print("DRAWN parts, not real ones" if args.synthetic else "Real photos")
print(f"{'group':10}{'parts':>6}{'good':>6}{'defect':>8}{'unsure':>8}")
for name, images in groups.items():
    verdicts = [model.judge(image)[0] for image in images]
    print(f"{name:10}{len(images):6}{verdicts.count(GOOD):6}{verdicts.count(DEFECT):8}{verdicts.count(UNSURE):8}")
