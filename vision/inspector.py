"""Decides whether a round part looks like the good ones it was shown.

It learns from good parts only: a mean picture and how much each point normally varies.
A part is unrolled around its centre, turned to match the mean, then compared point by point."""
import cv2
import numpy as np

GOOD, DEFECT, UNSURE = 1, 2, 3
ANGLES, RADII = 256, 64


def unroll(image):
    """The part as an angle x radius picture, or None when no single round part is in view."""
    blurred = cv2.GaussianBlur(image, (5, 5), 0).astype(np.float32)
    border = np.concatenate([blurred[:8].reshape(-1, 3), blurred[-8:].reshape(-1, 3),
                             blurred[:, :8].reshape(-1, 3), blurred[:, -8:].reshape(-1, 3)])
    distance = np.linalg.norm(blurred - np.median(border, axis=0), axis=2)
    if np.percentile(distance, 99) < 25:  # nothing stands out from the background
        return None
    mask = cv2.threshold(np.clip(distance, 0, 255).astype(np.uint8), 0, 255, cv2.THRESH_OTSU)[1]
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    part = max(contours, key=cv2.contourArea)
    (x, y), radius = cv2.minEnclosingCircle(part)
    height, width = image.shape[:2]
    if radius < 0.1 * height or cv2.contourArea(part) < 0.6 * np.pi * radius ** 2:
        return None
    if x - radius < 1 or y - radius < 1 or x + radius > width - 2 or y + radius > height - 2:
        return None  # cut by the edge of the picture
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    polar = cv2.warpPolar(grey, (RADII, ANGLES), (x, y), radius * 1.02, cv2.WARP_POLAR_LINEAR).astype(np.float32)
    polar = cv2.GaussianBlur(polar, (3, 3), 0)
    return (polar - polar.mean()) / (polar.std() + 1e-6)


def turn_to(polar, reference):
    """Rotates the part to the angle where it matches the reference best."""
    match = np.fft.ifft((np.fft.fft(reference, axis=0) * np.conj(np.fft.fft(polar, axis=0))).sum(axis=1)).real
    return np.roll(polar, int(match.argmax()), axis=0)


class Inspector:
    def __init__(self, mean, spread, accept, reject):
        self.mean, self.spread, self.accept, self.reject = mean, spread, float(accept), float(reject)

    @classmethod
    def learn(cls, good_images):
        parts = [p for p in map(unroll, good_images) if p is not None]
        if len(parts) < 10:
            raise ValueError(f"need at least 10 readable good parts, got {len(parts)}")
        fit, held_out = parts[::2] + parts[1::4], parts[3::4]  # thresholds come from parts the mean never saw
        mean = fit[0]
        for _ in range(3):
            mean = np.mean([turn_to(p, mean) for p in fit], axis=0)
        spread = np.std([turn_to(p, mean) for p in fit], axis=0) + 0.12
        model = cls(mean, spread, 0, 0)
        worst = max(model.score(p) for p in held_out)
        model.accept, model.reject = 1.1 * worst, 1.4 * worst
        return model

    def score(self, polar):
        gap = np.abs(turn_to(polar, self.mean) - self.mean) / self.spread
        gap = np.sort(cv2.GaussianBlur(gap, (5, 5), 0).ravel())
        return float(gap[-gap.size // 200:].mean())  # the worst 0.5 % of the surface

    def judge(self, image):
        polar = unroll(image)
        if polar is None:
            return UNSURE, None
        score = self.score(polar)
        return (GOOD if score <= self.accept else DEFECT if score >= self.reject else UNSURE), score

    def save(self, path):
        np.savez_compressed(path, mean=self.mean, spread=self.spread, limits=[self.accept, self.reject])

    @classmethod
    def load(cls, path):
        with np.load(path) as f:
            return cls(f["mean"], f["spread"], *f["limits"])
