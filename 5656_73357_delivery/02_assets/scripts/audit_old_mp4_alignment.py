"""Read-only audit of the FROZEN v1 MP4 against v1 16-bit source frames.

Decodes the MP4 sequentially through a pipe; does not modify the v1 package.
For every decoded frame n (0-based) it finds the best-matching source frame
among all 288 using 96x54 RGB MSE, then reports same-index match statistics.
Usage: python audit_old_mp4_alignment.py --v1 <frozen delivery dir> --out <json>
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

FFMPEG = r"C:\Users\blue\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
W, H = 96, 54

ap = argparse.ArgumentParser()
ap.add_argument("--v1", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()
v1 = Path(args.v1)
mp4 = v1 / "07_output" / "5656_final_1080p24_h264.mp4"
frames_dir = v1 / "04_render" / "shot_01"

# Source frames may live under 04_render/shot_01 when extracted from the ZIP.
src_paths = [frames_dir / f"5656_{f:04d}.png" for f in range(1, 289)]
missing = [str(p) for p in src_paths if not p.exists()]
if missing:
    raise SystemExit(f"missing source frames: {missing[:3]} count={len(missing)}")
src = np.empty((288, H, W, 3), dtype=np.float32)
for i, p in enumerate(src_paths):
    with Image.open(p) as im:
        src[i] = np.asarray(im.convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)

cmd = [FFMPEG, "-v", "error", "-i", str(mp4), "-vf", f"scale={W}:{H}:flags=bicubic", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
cp = subprocess.run(cmd, check=True, capture_output=True)
raw = np.frombuffer(cp.stdout, dtype=np.uint8)
fsz = W * H * 3
assert raw.size % fsz == 0
n_dec = raw.size // fsz
dec = raw.reshape(n_dec, H, W, 3).astype(np.float32)
rows = []
same_mse = []
for n in range(n_dec):
    mses = ((src - dec[n]) ** 2).mean(axis=(1, 2, 3))
    best = int(mses.argmin())
    same_mse.append(float(mses[n]) if n < 288 else None)
    rows.append({"decoded_n0": n, "best_source_frame": best + 1, "best_mse": round(float(mses[best]), 4),
                 "same_index_mse": round(float(mses[n]), 4) if n < 288 else None,
                 "expected_frame_from_pts": n + 1})
summary = {
    "mp4": str(mp4), "mp4_sha256_note": "computed separately", "decoded_frames": n_dec,
    "source_frames": 288, "metric": "96x54 RGB MSE vs every source frame; lower is better",
    "exact_same_index_matches": sum(1 for r in rows if r["best_source_frame"] == r["expected_frame_from_pts"]),
    "mismatches": [r for r in rows if r["best_source_frame"] != r["expected_frame_from_pts"]],
    "max_same_index_mse": max(x for x in same_mse if x is not None),
    "mean_same_index_mse": float(np.mean([x for x in same_mse if x is not None])),
    "rows": rows,
}
out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print("ALIGN decoded_frames", n_dec, "source_frames 288")
print("ALIGN exact_same_index_matches", summary["exact_same_index_matches"], "of", n_dec)
print("ALIGN mismatches", len(summary["mismatches"]))
print("ALIGN mean_same_index_mse", round(summary["mean_same_index_mse"], 4), "max", round(summary["max_same_index_mse"], 4))
for n in (0, 85, 139, 140, 141, 142, 143, 144, 145, 146, 147, 214, 215, 216, 217, 218, 249, 250, 277, 278, 287):
    r = rows[n]
    print(f"ALIGN n={n} pts_frame={n+1} best={r['best_source_frame']} mse={r['best_mse']}")
