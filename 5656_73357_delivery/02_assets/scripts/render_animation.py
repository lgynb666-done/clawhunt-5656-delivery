"""Render the final 288-frame 5656 order film with Cycles OptiX GPU.

Usage:
  blender --background 03_cache/5656_final.blend --python render_animation.py -- \
    --outdir ABS/final_frames --width 1920 --height 1080 --samples 96

This is an actual frame-by-frame render of the final .blend (not a slideshow,
not preview upscaling). Existing PNG frames are skipped only when their PNG
IEND terminator is present, making an interrupted render resumable.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import bpy


def cli():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--outdir", required=True)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--start", type=int, default=None)
    p.add_argument("--end", type=int, default=None)
    p.add_argument("--skip-existing", action="store_true")
    return p.parse_args(argv)


def has_png_iend(path):
    try:
        if path.stat().st_size < 10000:
            return False
        with path.open("rb") as fh:
            fh.seek(-12, 2)
            return b"IEND" in fh.read(12)
    except OSError:
        return False


def setup_gpu(scene, args):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = None
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devices = [d for d in prefs.devices if d.type == backend]
            if devices:
                for d in prefs.devices:
                    d.use = d.type == backend
                chosen = backend
                break
        except Exception as exc:
            print("GPU_BACKEND_WARN", backend, repr(exc), flush=True)
    if chosen is None:
        raise RuntimeError("No OptiX/CUDA device; refusing CPU fallback or mislabeled output")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    print("GPU_SET", chosen, "samples", scene.cycles.samples, "denoiser", scene.cycles.denoiser, flush=True)


def main():
    args = cli()
    scene = bpy.context.scene
    setup_gpu(scene, args)
    assert scene.render.resolution_x == args.width and scene.render.resolution_y == args.height
    assert args.width == 1920 and args.height == 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.compression = 15
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    start = args.start if args.start is not None else scene.frame_start
    end = args.end if args.end is not None else scene.frame_end
    ledger = outdir.parent / (outdir.name + "_render_ledger.jsonl")
    started = time.time()
    count = 0
    for f in range(start, end + 1):
        out = outdir / f"5656_{f:04d}.png"
        if args.skip_existing and has_png_iend(out):
            print("SKIP_COMPLETE", f, out.stat().st_size, flush=True)
            continue
        scene.frame_set(f)
        scene.render.filepath = str(out)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        elapsed = time.time() - t0
        ok = has_png_iend(out)
        if not ok:
            raise RuntimeError(f"RENDER_MISSING_OR_TRUNCATED {out}")
        count += 1
        row = {"frame": f, "file": str(out), "bytes": out.stat().st_size,
               "seconds": round(elapsed, 3), "ok": ok,
               "total_seconds": round(time.time() - started, 1)}
        with ledger.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print("FRAME_OK", f, out.stat().st_size, "bytes", f"{elapsed:.2f}s",
              "done", count, "elapsed", row["total_seconds"], flush=True)
    print("ANIMATION_RENDER_COMPLETE", start, end, "rendered_this_run", count,
          "total_seconds", round(time.time() - started, 1), flush=True)


if __name__ == "__main__":
    main()
