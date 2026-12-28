"""Adds the captions to the film made by the simulator, then writes docs/line.mp4 and docs/line.gif.

  python video/caption.py video/out/<film>.mp4 3        3 = simulated second at which the film starts"""
import pathlib
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

CAPTIONS = [  # simulated second, text, colour
    (3.0, "Each part stops and waits for a verdict", (255, 255, 255)),
    (4.8, "Good part: released", (120, 230, 140)),
    (9.7, "Each verdict must carry the number of its part", (255, 255, 255)),
    (15.0, "Defect found: the PLC sends it to the pusher", (255, 170, 90)),
    (18.8, "Rejected, and a sensor confirms the fall", (120, 230, 140)),
    (21.5, "Now the vision program dies", (255, 110, 100)),
    (22.4, "No heartbeat for 1 second: the belt stops", (255, 110, 100)),
    (27.5, "Reset, then Start: nothing restarts by itself", (255, 255, 255)),
    (28.5, "The line runs again", (120, 230, 140)),
]
source, start = sys.argv[1], float(sys.argv[2])
film = cv2.VideoCapture(source)
fps, width, height = film.get(5), int(film.get(3)), int(film.get(4))
width, height = width - width % 2, height - height % 2
font = next((f for f in ("C:/Windows/Fonts/segoeuib.ttf", "DejaVuSans-Bold.ttf") if pathlib.Path(f).exists()), None)
font = ImageFont.truetype(font, height // 24) if font else ImageFont.load_default(height // 24)
bar = height // 10
docs = pathlib.Path(__file__).parents[1] / "docs"
mp4 = docs / "line.mp4"
out = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
                        "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
                        "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
n = 0
while True:
    ok, frame = film.read()
    if not ok:
        break
    now = start + n / fps
    text, colour = [(t, c) for at, t, c in CAPTIONS if at <= now + 1e-6][-1]
    image = Image.fromarray(cv2.cvtColor(frame[:height, :width], cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, height - bar, width, height), fill=(20, 26, 34))
    draw.text((width // 2, height - bar // 2), text, font=font, fill=colour, anchor="mm")
    out.stdin.write(cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR).tobytes())
    n += 1
out.stdin.close()
out.wait()
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mp4), "-vf",
                "fps=8,scale=640:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                str(docs / "line.gif")], check=True)
print(f"{n} pictures, {n / fps:.0f} s")
