"""Read-only audit of the re-encoded v2 MP4 against the v2 official PNG frames.

Decodes the MP4 sequentially through a pipe; does not modify any delivery file.
For every decoded frame n (0-based) it finds the best-matching source frame
among all 288 using 96x54 RGB MSE, then reports same-index match statistics.
Usage: python audit_v2_mp4_alignment.py --mp4 <final.mp4> --frames <dir> --out <json>
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

FFMPEG = r"C:\Users\blue\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
W, H = 96, 54


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


ap = argparse.ArgumentParser()
ap.add_argument("--mp4", required=True)
ap.add_argument("--frames", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()
mp4 = Path(args.mp4)
frames_dir = Path(args.frames)
src_paths = [frames_dir / f"5656_{f:04d}.png" for f in range(1, 289)]
missing = [str(p) for p in src_paths if not p.exists()]
if missing:
    raise SystemExit(f"missing source frames: {missing[:3]} count={len(missing)}")
src = np.empty((288, H, W, 3), dtype=np.float32)
for i, p in enumerate(src_paths):
    with Image.open(p) as im:
        src[i] = np.asarray(im.convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
cmd = [FFMPEG, "-v", "error", "-i", str(mp4), "-vf", f"scale={W}:{H}:flags=bicubic",
       "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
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
    rows.append({"decoded_n0": n, "expected_frame_from_index": n + 1,
                 "best_source_frame": best + 1,
                 "best_mse": round(float(mses[best]), 4),
                 "same_index_mse": round(float(mses[n]), 4) if n < 288 else None})
summary = {
    "mp4": str(mp4), "mp4_bytes": mp4.stat().st_size, "mp4_sha256": sha(mp4),
    "frames_dir": str(frames_dir), "decoded_frames": n_dec, "source_frames": 288,
    "metric": "96x54 RGB MSE vs every v2 source frame; lower is better",
    "exact_same_index_matches": sum(1 for r in rows if r["best_source_frame"] == r["expected_frame_from_index"]),
    "mismatches": [r for r in rows if r["best_source_frame"] != r["expected_frame_from_index"]],
    "max_same_index_mse": max(x for x in same_mse if x is not None),
    "mean_same_index_mse": float(np.mean([x for x in same_mse if x is not None])),
    "rows": rows,
}
out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print("V2_ALIGN decoded_frames", n_dec, "source_frames 288")
print("V2_ALIGN exact_same_index_matches", summary["exact_same_index_matches"], "of", n_dec)
print("V2_ALIGN mismatches", len(summary["mismatches"]))
print("V2_ALIGN mean_same_index_mse", round(summary["mean_same_index_mse"], 4),
      "max", round(summary["max_same_index_mse"], 4))
for n in (0, 24, 48, 85, 144, 216, 237, 248, 251, 257, 262, 267, 269, 270, 272, 277, 282, 287):
    r = rows[n]
    print(f"V2_ALIGN n={n} expected={n+1} best={r['best_source_frame']} mse={r['best_mse']}")
