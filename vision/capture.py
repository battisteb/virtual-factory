"""Takes photos with the webcam. One part at a time, plain background, constant light.

  python vision/capture.py can1        the name says which object it is

Keys: g = save as good, d = save as defect, q = quit. Turn or change the part between two photos."""
import pathlib
import sys
import time

import cv2

from inspector import unroll

if len(sys.argv) != 2:
    sys.exit(__doc__)
camera = cv2.VideoCapture(0)
if not camera.isOpened():
    raise SystemExit("No webcam: close the programs that use it, then try again.")
while True:
    ok, frame = camera.read()
    if not ok:
        raise SystemExit("The webcam stopped.")
    height, width = frame.shape[:2]
    left = (width - height) // 2
    square = frame[:, left:left + height]
    view = square.copy()
    found = unroll(square) is not None
    cv2.putText(view, "part found: g good, d defect, q quit" if found else "no part found", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 0) if found else (0, 0, 255), 2)
    cv2.imshow("capture", view)
    key = cv2.waitKey(30) & 0xFF
    if key == ord("q"):
        break
    if found and key in (ord("g"), ord("d")):
        folder = pathlib.Path("data/raw") / sys.argv[1] / ("good" if key == ord("g") else "defect")
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / f"{time.time_ns()}.png"), square)
        print(folder.name, len(list(folder.glob("*.png"))))
camera.release()
cv2.destroyAllWindows()
