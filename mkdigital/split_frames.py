#!/usr/bin/env python3
"""
split_frames.py — RGB/Color version

Rotate each input image to make the two strongest vertical film borders perfectly vertical,
then (intensity-only) crop by locating the two local minima of the column-sum profile.
Across all images, enforce a *common* crop width (the smallest detected width, aligned).
Detect horizontal frames by per-row intensity sums, choose a global frame height
(smallest / median / largest, aligned to 8 per rules), and export all frames from the
original bit depth/color.

Inputs: one or more PNG files (RGB/RGBA/gray supported; will be treated as color)
Output directory: required via --out_dir

Debug artifacts per image:
  00_input_preview_<stem>.png         — 8-bit preview of input
  14_rotated_preview_<stem>.png       — 8-bit preview of rotated image
  20_cropped_debug_<stem>.png         — 8-bit preview of cropped image
  30_row_sum_<stem>.csv               — per-row sums (cropped)
  31_row_sum_smooth_<stem>.csv        — smoothed per-row sums
  32_row_sum_norm_<stem>.csv          — normalized [0..1] per-row sums

Usage:
  python3 split_frames.py --out_dir OUT a.png b.png ...
  # knobs if needed:
  --align 8
  --edge-pad 0
  --smooth-win 33
  --left-frac 0.33
  --right-frac 0.33
  --ksize 3
  --preblur 0
  --strip-width 25
  --min-peak-sep 0.25
  --point-quantile 92
  --row-threshold 0.90
  --row-smooth-win 101
  --height-mode median|smallest|largest

Dependencies:
  python3 -m pip install opencv-python-headless numpy
"""
import argparse
import math
from pathlib import Path
from typing import List, Tuple, Dict, Any
import numpy as np
import cv2 as cv


# -------- I/O utils --------

def read_color_anydepth(path: str) -> np.ndarray:
    """Read image preserving bit depth and channels; return BGR with 3 channels (drop alpha if present)."""
    img = cv.imread(path, cv.IMREAD_UNCHANGED)
    if img is None:
        raise SystemExit(f"Failed to read: {path}")
    if img.ndim == 2:
        # gray -> BGR
        if img.dtype == np.uint16:
            img = cv.cvtColor(img, cv.COLOR_GRAY2BGR)
        else:
            img = cv.cvtColor(img, cv.COLOR_GRAY2BGR)
    elif img.ndim == 3 and img.shape[2] == 4:
        # BGRA -> BGR (drop alpha)
        img = img[:, :, :3]
    elif img.ndim == 3 and img.shape[2] == 3:
        pass
    else:
        raise SystemExit(f"Unsupported image shape: {img.shape}")
    return img

def to_u8_preview(gray_or_bgr: np.ndarray) -> np.ndarray:
    """Make an 8-bit preview for debug (keeps channels if present)."""
    if gray_or_bgr.dtype == np.uint8:
        return gray_or_bgr
    if gray_or_bgr.dtype == np.uint16:
        return (gray_or_bgr.astype(np.uint32) >> 8).astype(np.uint8)
    # float fallback
    a = gray_or_bgr.astype(np.float32)
    amin, amax = float(a.min()), float(a.max())
    if amax <= amin:
        return np.zeros_like(a, dtype=np.uint8)
    return np.clip((a - amin) * (255.0 / (amax - amin)), 0, 255).astype(np.uint8)

def bgr_to_gray_u8(img_bgr: np.ndarray) -> np.ndarray:
    """Convert color (any bit depth) to 8-bit grayscale for analysis."""
    if img_bgr.dtype == np.uint16:
        # Convert to 32F first to avoid overflow, then to 8U
        g = cv.cvtColor(img_bgr.astype(np.float32) / 65535.0, cv.COLOR_BGR2GRAY)
        return np.clip(g * 255.0, 0, 255).astype(np.uint8)
    else:
        g = cv.cvtColor(img_bgr, cv.COLOR_BGR2GRAY)
        return g

def save_png(img: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv.imwrite(str(path), img):
        raise SystemExit(f"Failed to write: {path}")


# -------- rotation helpers (Sobel only for tilt estimation) --------

def sobel_dx_abs_u16(g8: np.ndarray, ksize: int, preblur: int) -> np.ndarray:
    if preblur and preblur > 1:
        k = preblur | 1
        g8 = cv.GaussianBlur(g8, (k, k), 0)
    dx16 = cv.Sobel(g8, cv.CV_16S, 1, 0, ksize=ksize)
    return np.abs(dx16).astype(np.uint16)

def gaussian1d(vec: np.ndarray, k: int) -> np.ndarray:
    k = max(3, k | 1)
    tmp = cv.GaussianBlur(vec.astype(np.float32).reshape(1, -1), (k, 1), 0, borderType=cv.BORDER_REPLICATE)
    return tmp.ravel()

def find_two_peaks(col_energy: np.ndarray, min_sep_px: int) -> tuple[int, int]:
    scores = col_energy.copy()
    idx_sorted = np.argsort(-scores)
    taken = np.zeros_like(scores, dtype=bool)
    picks = []
    for i in idx_sorted:
        lo = max(0, i - min_sep_px)
        hi = min(len(scores), i + min_sep_px + 1)
        if not taken[lo:hi].any():
            picks.append(i)
            taken[lo:hi] = True
            if len(picks) == 2:
                break
    if len(picks) < 2:
        top = idx_sorted[:min(10, len(idx_sorted))]
        a, b, best = 0, min(1, len(top) - 1), -1
        for i in top:
            for j in top:
                if i == j:
                    continue
                d = abs(i - j)
                if d > best:
                    best, a, b = d, i, j
        picks = [a, b]
    picks.sort()
    return picks[0], picks[1]

def weighted_line_fit_x_of_y(xs: np.ndarray, ys: np.ndarray, ws: np.ndarray) -> tuple[float, float]:
    w = ws.astype(np.float64)
    y = ys.astype(np.float64)
    x = xs.astype(np.float64)
    W = w.sum() + 1e-12
    yb = (w * y).sum() / W
    xb = (w * x).sum() / W
    yy = y - yb
    xx = x - xb
    var_y = (w * (yy ** 2)).sum() + 1e-12
    cov_yx = (w * (yy * xx)).sum()
    a = cov_yx / var_y
    b = xb - a * yb
    return a, b  # x = a*y + b

def rotate_keep_all(img: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate arbitrary dtype/color image, keeping all content (replicate border)."""
    H, W = img.shape[:2]
    center = (W / 2.0, H / 2.0)
    M = cv.getRotationMatrix2D(center, angle_deg, 1.0)
    cos = abs(M[0, 0]); sin = abs(M[0, 1])
    newW = int(W * cos + H * sin)
    newH = int(W * sin + H * cos)
    M[0, 2] += (newW / 2.0) - center[0]
    M[1, 2] += (newH / 2.0) - center[1]
    return cv.warpAffine(img, M, (newW, newH), flags=cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)


# -------- column-sum crop --------

def align_outwards_sym(xL: int, xR: int, W: int, align: int) -> tuple[int, int]:
    width = xR - xL
    new_width = int(np.ceil(width / align) * align)
    grow = new_width - width
    left_grow = grow // 2
    right_grow = grow - left_grow
    xL2 = max(0, xL - left_grow)
    xR2 = min(W, xR + right_grow)
    if (xR2 - xL2) < new_width:
        if xL2 == 0:
            xR2 = min(W, new_width)
        elif xR2 == W:
            xL2 = max(0, W - new_width)
    return xL2, xR2

def crop_by_column_sum_minima(rot_u8gray: np.ndarray,
                              align: int = 8,
                              pad: int = 0,
                              smooth_win: int = 33,
                              left_frac: float = 0.33,
                              right_frac: float = 0.33) -> tuple[int, int]:
    H, W = rot_u8gray.shape
    col_sums = rot_u8gray.astype(np.int64).sum(axis=0)

    k = max(1, smooth_win | 1)
    kernel = np.ones(k, dtype=np.float64) / float(k)
    pad_width = k // 2
    padded = np.pad(col_sums.astype(np.float64), (pad_width, pad_width), mode="edge")
    smoothed = np.convolve(padded, kernel, mode="valid")  # length W

    L_end = max(1, min(W - 1, int(W * left_frac)))
    R_start = max(0, min(W - 1, int(W * (1.0 - right_frac))))

    left_region = smoothed[:L_end] if L_end > 0 else smoothed
    left_min_idx = int(np.argmin(left_region))
    right_region = smoothed[R_start:] if R_start < W else smoothed[-1:]
    right_min_idx = int(np.argmin(right_region)) + R_start

    crop_left = max(0, left_min_idx - pad)
    crop_right = min(W, right_min_idx + pad)
    if crop_right <= crop_left:
        crop_left = max(0, min(crop_left, W - 2))
        crop_right = min(W, max(crop_right, crop_left + 2))

    crop_left, crop_right = align_outwards_sym(crop_left, crop_right, W, align=align)
    return crop_left, crop_right


# -------- row-sum frame detection (debug + metadata) --------

def debug_detect_frames_by_row_sum(cropped_u8: np.ndarray,
                                   out_dir: Path,
                                   stem: str,
                                   threshold: float = 0.65,
                                   smooth_win: int = 101) -> List[Tuple[int, int, int]]:
    """
    Analyze horizontal structure using ONLY per-row intensity sums.

    Steps:
      1) Sum each row's intensity.
      2) Smooth the sum curve (box filter of length `smooth_win`, odd).
      3) Min-max normalize to [0,1].
      4) Detect frames with a simple threshold: enter when >= threshold, leave when < threshold.
      5) Print one debug line per frame with start, end, height. Include stem.

    Writes:
      - 30_row_sum_<stem>.csv
      - 31_row_sum_smooth_<stem>.csv
      - 32_row_sum_norm_<stem>.csv
    """
    H, W = cropped_u8.shape
    row_sum = cropped_u8.astype(np.int64).sum(axis=1)

    k = max(3, smooth_win | 1)
    kernel = np.ones(k, dtype=np.float64) / float(k)
    pad = k // 2
    smoothed = np.convolve(np.pad(row_sum.astype(np.float64), (pad, pad), mode="edge"),
                           kernel, mode="valid")

    s_min = 0.0
    s_max = float(255 * W)
    denom = (s_max - s_min) if (s_max > s_min) else 1.0
    norm = (smoothed - s_min) / denom
    norm = np.clip(norm, 0.0, 1.0)

    with open(out_dir / f"30_row_sum_{stem}.csv", "w") as f:
        for v in row_sum:
            f.write(f"{int(v)}\n")
    with open(out_dir / f"31_row_sum_smooth_{stem}.csv", "w") as f:
        for v in smoothed:
            f.write(f"{float(v)}\n")
    with open(out_dir / f"32_row_sum_norm_{stem}.csv", "w") as f:
        for v in norm:
            f.write(f"{float(v)}\n")

    frames: List[Tuple[int, int, int]] = []
    in_frame = False
    has_started = False
    start = 0
    for y, v in enumerate(norm):
        if not in_frame:
            if has_started and v >= threshold:
                in_frame = True
                start = y
            elif v < threshold:
                has_started = True
        elif in_frame and v < threshold:
            end = y
            frames.append((start, end, end - start))
            print(f"[frame] {stem} start={start} end={end} height={end - start}")
            in_frame = False

    return frames


# -------- helpers for global height selection --------

def align_height_to8(h: int, mode: str) -> int:
    if mode == "smallest":
        # round *down* to multiple of 8 if needed
        return max(8, (h // 8) * 8)
    # median / largest: round *up*
    return int(np.ceil(h / 8.0) * 8)


# -------- main --------

def main():
    ap = argparse.ArgumentParser(description="Rotate via strongest vertical borders, crop by column-sum minima with common width across images, detect frames, and export.")
    ap.add_argument("--out_dir", required=True, help="Output directory")
    ap.add_argument("inputs", nargs="+", help="Input PNG files (RGB/RGBA/gray; original bit depth preserved)")

    # Rotation (Sobel used only for border/tilt)
    ap.add_argument("--ksize", type=int, default=3, choices=(1, 3, 5, 7), help="Sobel kernel size for border detection")
    ap.add_argument("--preblur", type=int, default=0, help="Optional Gaussian pre-blur kernel (odd)")
    ap.add_argument("--strip-width", type=int, default=25, help="Half-width for line fit around each film border (px)")
    ap.add_argument("--min-peak-sep", type=float, default=0.25, help="Min sep between the two border peaks (fraction of width)")
    ap.add_argument("--point-quantile", type=float, default=92.0, help="Percentile for weighted fit points")

    # Column-sum crop parameters
    ap.add_argument("--align", type=int, default=8, help="Align final crop width to a multiple of N")
    ap.add_argument("--edge-pad", type=int, default=0, help="Extra pixels kept inside the crop per side")
    ap.add_argument("--smooth-win", type=int, default=33, help="Box smoothing window for column sums (odd)")
    ap.add_argument("--left-frac", type=float, default=0.33, help="Left search region width as fraction of image width")
    ap.add_argument("--right-frac", type=float, default=0.33, help="Right search region width as fraction of image width")

    # Row-sum frame detection
    ap.add_argument("--row-threshold", type=float, default=0.65, help="Normalized threshold [0..1] to detect frame bands")
    ap.add_argument("--row-smooth-win", type=int, default=101, help="Smoothing window for per-row sums (odd)")

    # Global frame height policy
    ap.add_argument("--height-mode", choices=("smallest", "median", "largest"), default="median",
                    help="How to pick frame height across all images")

    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # ---- Pass 0: load & rotate per image ----
    items: List[Dict[str, Any]] = []
    for path_str in args.inputs:
        p = Path(path_str)
        stem = p.stem

        img = read_color_anydepth(str(p))  # keep bit depth
        # debug preview of input
        save_png(to_u8_preview(img), out_dir / f"00_input_preview_{stem}.png")

        # 8-bit gray for rotation detection
        g8 = bgr_to_gray_u8(img)

        # rotation by strongest vertical borders
        H, W = g8.shape
        adx = sobel_dx_abs_u16(g8, args.ksize, args.preblur)
        col_energy = adx.sum(axis=0).astype(np.float32)
        k1d = max(5, (W // 300) | 1)
        col_energy_s = gaussian1d(col_energy, k1d)
        _ = (255.0 * (col_energy_s - col_energy_s.min()) / (np.ptp(col_energy_s) + 1e-6)).astype(np.uint8)

        min_sep = max(10, int(args.min_peak_sep * W))
        xL_peak, xR_peak = find_two_peaks(col_energy_s, min_sep)

        tilts = []
        for x0 in (xL_peak, xR_peak):
            x1 = max(0, x0 - args.strip_width)
            x2 = min(W, x0 + args.strip_width + 1)
            strip = adx[:, x1:x2].astype(np.float32)
            thr = np.percentile(strip, args.point_quantile)
            mask = strip >= thr
            ys, xs_local = np.where(mask)
            if ys.size < 50:
                thr = np.percentile(strip, min(85.0, args.point_quantile))
                mask = strip >= thr
                ys, xs_local = np.where(mask)
            xs = xs_local + x1
            ws = strip[ys, xs_local]
            a, _b = weighted_line_fit_x_of_y(xs, ys, ws)
            tilts.append(math.degrees(math.atan(a)))

        rotation_deg = -float(np.mean(tilts))

        rot_color = rotate_keep_all(img, rotation_deg)
        rot_gray8  = bgr_to_gray_u8(rot_color)

        save_png(to_u8_preview(rot_color), out_dir / f"14_rotated_preview_{stem}.png")

        items.append(dict(
            path=p, stem=stem,
            orig=img, rot_color=rot_color, rot_gray8=rot_gray8,
            rotation_deg=rotation_deg
        ))

    # ---- Pass 1: per-image tentative crop, pick common width ----
    widths = []
    centers = []
    crops_lr = []
    for it in items:
        L, R = crop_by_column_sum_minima(
            it["rot_gray8"],
            align=args.align,
            pad=args.edge_pad,
            smooth_win=args.smooth_win,
            left_frac=args.left_frac,
            right_frac=args.right_frac
        )
        W = it["rot_gray8"].shape[1]
        width = R - L
        center = (L + R) // 2
        widths.append(width)
        centers.append(center)
        crops_lr.append((L, R))

    common_width = min(widths)
    # ensure common width is aligned to args.align (round down to avoid exceeding image bounds)
    common_width = max(args.align, (common_width // args.align) * args.align)

    # Apply final crop (same width, centered per image), save cropped debug + row diagnostics
    all_frame_heights: List[int] = []
    all_frames_per_image: List[List[Tuple[int, int, int]]] = []
    for it, center in zip(items, centers):
        H, W = it["rot_gray8"].shape
        half = common_width // 2
        L = max(0, center - half)
        R = L + common_width
        if R > W:
            R = W
            L = max(0, R - common_width)

        cropped_color = it["rot_color"][:, L:R]
        cropped_gray8 = it["rot_gray8"][:, L:R]

        it["crop_LR"] = (L, R)
        it["cropped_color"] = cropped_color
        it["cropped_gray8"] = cropped_gray8

        save_png(to_u8_preview(cropped_color), out_dir / f"20_cropped_debug_{it['stem']}.png")

        # Row-sum frame detection + debug CSVs (print info in this pass)
        frames = debug_detect_frames_by_row_sum(
            cropped_gray8, out_dir, it["stem"],
            threshold=args.row_threshold, smooth_win=args.row_smooth_win
        )
        all_frames_per_image.append(frames)
        all_frame_heights.extend([h for (_s, _e, h) in frames])

    # ---- Decide global frame height ----
    if not all_frame_heights:
        print("[warn] No frames detected; exiting without exporting frames.")
        return

    mode = args.height_mode
    if mode == "smallest":
        chosen_h = min(all_frame_heights)
    elif mode == "largest":
        chosen_h = max(all_frame_heights)
    else:
        chosen_h = int(np.median(np.array(all_frame_heights, dtype=np.int64)))

    chosen_h = align_height_to8(chosen_h, mode)
    print(f"[height] mode={mode} chosen_height={chosen_h}")

    # ---- Export frames from original bit depth/color ----
    frame_idx = 1
    for it, frames in zip(items, all_frames_per_image):
        cropped_color = it["cropped_color"]
        Hc = cropped_color.shape[0]
        for (ys, ye, _h) in frames:
            yc = (ys + ye) // 2
            y0 = yc - (chosen_h // 2)
            y1 = y0 + chosen_h
            # clamp to image
            if y0 < 0:
                y1 -= y0
                y0 = 0
            if y1 > Hc:
                shift = y1 - Hc
                y0 = max(0, y0 - shift)
                y1 = Hc
            if (y1 - y0) != chosen_h or y0 < 0 or y1 > Hc:
                # if still mismatched due to very short image, skip
                continue

            frame_img = cropped_color[y0:y1, :]
            save_png(frame_img, frames_dir / f"frame_{frame_idx:04d}.png")
            frame_idx += 1

    # ---- Console summary per image ----
    for it in items:
        L, R = it["crop_LR"]
        print(f"[image] {it['stem']} rotation={it['rotation_deg']:.4f} crop=({L},{R}) width={R-L}")
    print(f"[result] frames_written={frame_idx - 1}, common_width={common_width}, chosen_height={chosen_h}")


if __name__ == "__main__":
    main()
