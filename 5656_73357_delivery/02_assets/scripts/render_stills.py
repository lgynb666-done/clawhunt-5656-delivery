"""Render chosen frames of a saved 5656 blend on the OptiX RTX GPU.

blender.exe --background FILE.blend --python render_stills.py -- \
  --frames 1,145,288 --width 960 --height 540 --samples 32 \
  --outdir ABS_DIR --prefix TEST
"""
import argparse
import os
import sys
import time
from pathlib import Path

import bpy


def cli():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--frames", default="1")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--outdir", required=True)
    p.add_argument("--prefix", default="5656")
    p.add_argument("--exposure", type=float, default=None)
    p.add_argument("--denoiser", default="OPENIMAGEDENOISE")
    return p.parse_args(argv)


def setup_gpu(scene, args):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = None
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_types = [backend]
            devices = [d for d in prefs.devices if d.type in gpu_types]
            if devices:
                for d in prefs.devices:
                    d.use = d.type in gpu_types
                chosen = backend
                print("GPU_DEVICES", backend, [(d.name, d.type, d.use) for d in prefs.devices])
                break
        except Exception as exc:
            print("GPU_BACKEND_WARN", backend, repr(exc))
    if chosen is None:
        raise RuntimeError("No OptiX/CUDA render device available; refusing to mislabel CPU output")
    scene.cycles.device = "GPU"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = args.denoiser
    except Exception as exc:
        print("DENOISER_WARN", repr(exc))
    print("GPU_SET", chosen, "samples", scene.cycles.samples, "denoiser", scene.cycles.denoiser)


def main():
    args = cli()
    scene = bpy.context.scene
    setup_gpu(scene, args)
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    if args.exposure is not None:
        scene.view_settings.exposure = args.exposure
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    for f in [int(x) for x in args.frames.split(",") if x.strip()]:
        scene.frame_set(f)
        out = outdir / f"{args.prefix}_{f:04d}.png"
        scene.render.filepath = str(out)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        elapsed = time.time() - t0
        if not out.is_file() or out.stat().st_size < 1000:
            raise RuntimeError(f"RENDER_MISSING {out}")
        print("STILL_OK", f, out, out.stat().st_size, "bytes", f"{elapsed:.2f}s")


if __name__ == "__main__":
    main()
