"""Answers the line: takes a picture when it asks, judges it, sends the verdict with the part's number.

  python vision/serve.py --port 5601 --source webcam      a real part in front of the camera
  python vision/serve.py --port 5601 --source synthetic   a drawn part matching the colour of the simulated one"""
import argparse
import json
import socket
import time

import cv2
import numpy as np

from inspector import Inspector
from synthetic import DEFECTS, cap

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=5601)
parser.add_argument("--source", choices=("webcam", "synthetic"), required=True)
parser.add_argument("--model", default="data/model.npz")
args = parser.parse_args()
model = Inspector.load(args.model)
rng = np.random.default_rng()
camera = cv2.VideoCapture(0) if args.source == "webcam" else None


def picture(colour):
    if camera is None:
        return cap(rng, rng.choice(DEFECTS) if colour == 1 else None)
    ok, frame = camera.read()
    if not ok:
        raise SystemExit("The webcam stopped.")  # the heartbeat stops with it, so the line stops too
    height, width = frame.shape[:2]
    left = (width - height) // 2
    return frame[:, left:left + height]


model.judge(picture(1))  # the first run is slow: do it before the line counts on the heartbeat

for _ in range(300):
    try:
        link = socket.create_connection(("127.0.0.1", args.port), timeout=1)
        break
    except OSError:
        time.sleep(0.1)
else:
    raise SystemExit("The factory is not running.")

beat, answered, verdict = 0, 0, 0
for line in link.makefile(encoding="utf-8"):
    state = json.loads(line)
    frame = picture(state["colour"]) if camera is not None or state["request"] else None  # keeps the webcam fresh
    if state["request"] and state["partId"] != answered:
        start = time.perf_counter()
        verdict, score = model.judge(frame)
        answered = state["partId"]
        shown = "no part seen" if score is None else f"score {score:.1f}"
        print(f"part {answered}: {('?', 'good', 'defect', 'unsure')[verdict]} ({shown}, "
              f"{1000 * (time.perf_counter() - start):.0f} ms)", flush=True)
    elif not state["request"]:
        answered, verdict = 0, 0  # an old verdict must never meet a new part
    beat = (beat + 1) % 1000
    link.sendall((json.dumps({"beat": beat, "partId": answered, "verdict": verdict}) + "\n").encode())
