"""Before the full series: shows what the program sees in a few trial photos.

  python vision/check.py folder/of/photos        writes data/check.png"""
import pathlib
import sys

import cv2
import numpy as np

from inspector import locate
from photos import READABLE, read

if len(sys.argv) != 2:
    sys.exit(__doc__)
tiles = []
for path in sorted(pathlib.Path(sys.argv[1]).rglob("*")):
    if not path.is_file():
        continue
    image = read(path) if path.suffix.lower() in READABLE else None
    if image is None:
        print(f"{path.name}: cannot be read. On an iPhone, choose Settings > Camera > Formats > Most Compatible.")
        continue
    found = locate(image)
    if found is None:
        print(f"{path.name}: NO PART FOUND. Use a plain darker background and keep the whole part in view.")
        shown = cv2.resize(image, (480, 480))
    else:
        small, x, y, radius = found
        grey = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        mask = np.zeros(grey.shape, np.uint8)
        cv2.circle(mask, (int(x), int(y)), int(radius), 255, -1)
        glare = 100 * np.mean(grey[mask > 0] > 250)
        size = 200 * radius / min(small.shape[:2])
        print(f"{path.name}: part found, {size:.0f} % of the picture, {glare:.0f} % of it blinded by light"
              + (" - TOO MUCH GLARE" if glare > 5 else "") + (" - MOVE CLOSER" if size < 40 else ""))
        shown = small.copy()
        cv2.circle(shown, (int(x), int(y)), int(radius), (0, 255, 0), 3)
        shown = cv2.resize(shown, (480, 480 * shown.shape[0] // shown.shape[1]))[:480]
        shown = cv2.copyMakeBorder(shown, 0, 480 - shown.shape[0], 0, 0, cv2.BORDER_CONSTANT)
    tiles.append(shown)
if tiles:
    pathlib.Path("data").mkdir(exist_ok=True)
    cv2.imwrite("data/check.png", np.hstack(tiles[:6]))
    print("See data/check.png: the green circle must follow the edge of the part.")
