#!/usr/bin/env python3
"""
batch_expose_frames.py

Read frames from an input folder, estimate a single global brightness/contrast
(levels) and apply it to all frames, preserving bit depth and channels.
Optional flips/rotations are applied after the levels.

Usage:
  python3 batch_expose_frames.py IN_DIR OUT_DIR
  # options:
  --hflip                (default: off)
  --vflip                (default: off)
  --rotate {0,90,180,270}  (default: 0)
  --hi-percentile 99.0
  --lo-percentile 0.5
  --glob-clip 0.001
"""
import argparse
from pathlib import Path
import numpy as np
import cv2 as cv


def read_anydepth_color(path: str) -> np.ndarray:
    img = cv.imread(path, cv.IMREAD_UNCHANGED)
    if img is None:
        raise SystemExit(f"Failed to read: {path}")
    if img.ndim == 2:
        img = cv.cvtColor(img, cv.COLOR_GRAY2BGR)
    elif img.ndim == 3 and img.shape[2] == 4:
        img = img[:, :, :3]
    elif img.ndim == 3 and img.shape[2] == 3:
        pass
    else:
        raise SystemExit(f"Unsupported image shape: {img.shape}")
    return img


def to_u8_preview(img: np.ndarray) -> np.ndarray:
    if img.dtype == np.uint8:
        return img
    if img.dtype == np.uint16:
        return (img.astype(np.uint32) >> 8).astype(np.uint8)
    a = img.astype(np.float32)
    mn, mx = float(a.min()), float(a.max())
    if mx <= mn:
        return np.zeros_like(a, dtype=np.uint8)
    return np.clip((a - mn) * (255.0 / (mx - mn)), 0, 255).astype(np.uint8)


def save_png(img: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv.imwrite(str(path), img):
        raise SystemExit(f"Failed to write: {path}")


def dtype_info(img: np.ndarray):
    if img.dtype == np.uint8:
        return np.uint8, 255.0
    if img.dtype == np.uint16:
        return np.uint16, 65535.0
    raise SystemExit(f"Unsupported dtype: {img.dtype}")


def collect_frame_list(in_dir: Path):
    exts = {".png", ".tif", ".tiff"}
    files = sorted([p for p in in_dir.iterdir() if p.suffix.lower() in exts])
    if not files:
        raise SystemExit(f"No frames found in: {in_dir}")
    return files


def estimate_levels(frames: list[np.ndarray],
                    hi_pct: float,
                    lo_pct: float,
                    eps: float):
    dtype, maxv = dtype_info(frames[0])
    C = 3

    # global low percentile for black point
    samples = []
    stride = max(1, len(frames) // 20)
    for img in frames[::stride]:
        s = img.reshape(-1, C)
        step = max(1, s.shape[0] // 50000)
        samples.append(s[::step])
    S = np.concatenate(samples, axis=0)
    black_point = np.percentile(S, lo_pct, axis=0)

    # white percentile on (img - black)
    ups = []
    for img in frames[::stride]:
        diff = img.astype(np.float64) - black_point.reshape(1, 1, C)
        diff = np.maximum(diff, 0.0)
        ups.append(diff.reshape(-1, C))
    U = np.concatenate(ups, axis=0)
    white_rel = np.percentile(U, hi_pct, axis=0)
    white_rel = np.maximum(white_rel, eps)

    scale = (maxv / white_rel).astype(np.float64)
    return black_point.astype(np.float64), scale


def apply_levels(img: np.ndarray, black_point: np.ndarray, scale: np.ndarray) -> np.ndarray:
    dtype, maxv = dtype_info(img)
    out = img.astype(np.float64) - black_point.reshape(1, 1, 3)
    out = out * scale.reshape(1, 1, 3)
    out = np.clip(out, 0.0, maxv)
    return out.astype(dtype)


def do_rotate(img: np.ndarray, angle: int) -> np.ndarray:
    if angle == 0:
        return img
    if angle == 90:
        return cv.rotate(img, cv.ROTATE_90_CLOCKWISE)
    if angle == 180:
        return cv.rotate(img, cv.ROTATE_180)
    if angle == 270:
        return cv.rotate(img, cv.ROTATE_90_COUNTERCLOCKWISE)
    raise SystemExit(f"Unsupported rotate: {angle}")


def main():
    ap = argparse.ArgumentParser(description="Batch brightness/contrast normalization for frames (preserves bit depth).")
    ap.add_argument("in_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--hflip", action="store_true")
    ap.add_argument("--vflip", action="store_true")
    ap.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0)
    ap.add_argument("--hi-percentile", type=float, default=99.0)
    ap.add_argument("--lo-percentile", type=float, default=0.5)
    ap.add_argument("--glob-clip", type=float, default=1e-3)
    args = ap.parse_args()

    in_dir = Path(args.in_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    files = collect_frame_list(in_dir)
    frames = [read_anydepth_color(str(p)) for p in files]

    bp, sc = estimate_levels(frames, args.hi_percentile, args.lo_percentile, args.glob_clip)
    print(f"[levels] black_point={bp.round(2).tolist()} scale={sc.round(4).tolist()}")

    for src, img in zip(files, frames):
        out = apply_levels(img, bp, sc)
        if args.hflip:
            out = cv.flip(out, 1)
        if args.vflip:
            out = cv.flip(out, 0)
        if args.rotate:
            out = do_rotate(out, args.rotate)
        save_png(out, out_dir / src.name)


if __name__ == "__main__":
    main()
