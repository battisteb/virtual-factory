"""Learns from good parts and reports results on objects the model never saw.

  python vision/train.py data/raw          one folder per object, see photos.py
  python vision/train.py --synthetic       drawn caps, to check the software only"""
import argparse
import pathlib
import sys

import numpy as np

from inspector import DEFECT, GOOD, UNSURE, Inspector, unroll
from photos import load
from synthetic import DEFECTS, cap

parser = argparse.ArgumentParser()
parser.add_argument("photos", nargs="?")
parser.add_argument("--synthetic", action="store_true")
parser.add_argument("--out", default="data/model.npz")
args = parser.parse_args()

if args.synthetic:
    rng = np.random.default_rng(7)
    pictures = [(f"cap{i % 6}", "good", cap(rng)) for i in range(60)]
    pictures += [(f"cap{i % 6}", kind, cap(rng, kind)) for kind in DEFECTS for i in range(24)]
elif args.photos:
    found, refused = load(args.photos)
    for path in refused:
        print(f"skipped, cannot be read: {path}")
    pictures = [(owner, kind, image) for owner, kind, _, image in found]
else:
    sys.exit(__doc__)

parts = [(owner, kind, unroll(image)) for owner, kind, image in pictures]
unseen = sum(polar is None for *_, polar in parts)
good = [(owner, polar) for owner, kind, polar in parts if kind == "good" and polar is not None]
owners = sorted({owner for owner, _ in good})
if len(owners) < 4:
    sys.exit(f"Need good photos of at least 4 different objects, found {len(owners)}.")


def learn(rows):
    return Inspector.learn([polar for _, polar in rows], [owner for owner, _ in rows])


# Each object is judged by a model that was never shown it, neither good nor damaged.
results = {}
for owner in owners:
    model = learn([row for row in good if row[0] != owner])
    for name, kind, polar in parts:
        if name == owner:
            results.setdefault(kind, []).append(model.judge_unrolled(polar)[0])

print("DRAWN parts, not real ones" if args.synthetic else "Real photos",
      f"- {len(owners)} objects, each judged by a model that never saw it")
print(f"{'group':10}{'photos':>7}{'good':>6}{'defect':>8}{'unsure':>8}")
for kind, verdicts in results.items():
    print(f"{kind:10}{len(verdicts):7}{verdicts.count(GOOD):6}{verdicts.count(DEFECT):8}{verdicts.count(UNSURE):8}")
if unseen:
    print(f"{unseen} photo(s) counted as unsure or left out of learning: no part found in them")

pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
learn(good).save(args.out)
print(f"model saved to {args.out}, learnt from every good photo")
