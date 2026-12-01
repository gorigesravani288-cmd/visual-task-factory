"""Named colours shared by the line-chart and pie-chart families (public: questions refer to them by name)."""
import numpy as np

NAMED = {
    "blue": (31, 119, 180), "orange": (255, 127, 14), "green": (44, 160, 44),
    "purple": (120, 70, 190), "magenta": (200, 50, 150), "gold": (230, 170, 0),
}
NAMES = list(NAMED)
RGB = np.array([NAMED[n] for n in NAMES], dtype=np.float32)
TOL = 45.0


def classify(arr: np.ndarray, tol: float = TOL):
    """Per-pixel nearest named colour. Returns (index_map, valid_mask)."""
    a = arr.astype(np.float32)
    d = np.linalg.norm(a[:, :, None, :] - RGB[None, None, :, :], axis=3)
    return d.argmin(2), d.min(2) < tol
