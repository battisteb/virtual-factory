"""Drawn bottle caps, to test the software before real photos exist. They prove nothing about real parts."""
import cv2
import numpy as np

DEFECTS = ("scratch", "stain", "dent", "chip")


def cap(rng, defect=None):
    size, radius = 320, rng.integers(95, 115)
    centre = np.array([160, 160]) + rng.integers(-18, 19, 2)
    image = np.full((size, size, 3), (70, 75, 72), np.uint8)
    turn = rng.uniform(0, 2 * np.pi)
    t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    edge = radius * (1 + 0.025 * np.sign(np.sin(21 * (t - turn))))
    if defect == "chip":
        edge[np.abs((t - rng.uniform(0.5, 5.7))) < 0.16] *= 0.8
    outline = (centre + np.stack([np.cos(t), np.sin(t)], 1) * edge[:, None]).astype(np.int32)
    cv2.fillPoly(image, [outline], (40, 60, 200))
    c = tuple(int(v) for v in centre)
    cv2.circle(image, c, int(radius * 0.8), (55, 80, 225), -1)
    logo = np.zeros((size, size), np.uint8)
    cv2.putText(logo, "VF", (c[0] - 48, c[1] + 24), cv2.FONT_HERSHEY_DUPLEX, 2.2, 255, 6, cv2.LINE_AA)
    logo = cv2.warpAffine(logo, cv2.getRotationMatrix2D(c, -np.degrees(turn), radius / 105), (size, size))
    image[logo > 100] = (235, 235, 235)
    angle, far = rng.uniform(0, 2 * np.pi), rng.uniform(0.25, 0.65) * radius
    spot = centre + far * np.array([np.cos(angle), np.sin(angle)])
    if defect == "scratch":
        way = rng.uniform(0, 2 * np.pi)
        half = rng.uniform(14, 28) * np.array([np.cos(way), np.sin(way)])
        cv2.line(image, tuple((spot - half).astype(int).tolist()), tuple((spot + half).astype(int).tolist()),
                 (190, 200, 235), int(rng.integers(2, 4)), cv2.LINE_AA)
    elif defect == "stain":
        cv2.circle(image, tuple(spot.astype(int).tolist()), int(rng.integers(7, 14)), (30, 35, 60), -1)
    elif defect == "dent":
        shade = np.zeros((size, size), np.float32)
        cv2.circle(shade, tuple(spot.astype(int).tolist()), int(rng.integers(14, 22)), 1, -1)
        image = (image * (1 - 0.45 * cv2.GaussianBlur(shade, (0, 0), 5))[..., None]).astype(np.uint8)
    ramp = np.linspace(-1, 1, size)
    light = rng.uniform(0.85, 1.1) + rng.uniform(-0.08, 0.08) * ramp[None] + rng.uniform(-0.08, 0.08) * ramp[:, None]
    noisy = image * light[..., None] + rng.normal(0, 4, image.shape)
    return cv2.GaussianBlur(np.clip(noisy, 0, 255).astype(np.uint8), (3, 3), 0)
