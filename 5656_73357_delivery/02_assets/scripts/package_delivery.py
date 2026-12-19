"""Assemble the v2 reworked 5656/73357 delivery package from verified renders.

No platform API is called. All source evidence lives in this履约 directory.
Run only after the 288-frame render and the independent same-frame re-render
have completed. This script writes inside 06_delivery only (plus checksum log).

The frozen v1 package under 20261219_5656履约 is never read for writing or
modified here: this is a separate v2 revision in the rework directory.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent.parent.parent
OUT = BASE / "06_delivery" / "5656_73357_delivery"
ZIP = BASE / "06_delivery" / "5656_73357_delivery.zip"
RECEIPT = BASE / "06_delivery" / "5656_73357_delivery_receipt.json"
SRC_FRAMES = BASE / "04_render" / "final_frames"
LEDGER = BASE / "04_render" / "final_frames_render_ledger.jsonl"
RENDER_LOG = BASE / "09_logs" / "render_v2_full.log"
LOGS = BASE / "09_logs"
SCRIPTS = BASE / "02_assets" / "scripts"
FFMPEG = r"C:\Users\blue\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
FFPROBE = str(Path(FFMPEG).with_name("ffprobe.exe"))
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
NOW = Path(r"D:\deepseek\bot\_now.txt").read_text(encoding="utf-8-sig").strip()


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def log(*a):
    print(*a, flush=True)


def verify_frames():
    log("VERIFY_FRAMES begin")
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 288, f"ledger rows {len(rows)}"
    assert [r["frame"] for r in rows] == list(range(1, 289)), "ledger frames not contiguous"
    assert all(r["ok"] is True for r in rows), "ledger has not-ok frame"
    assert "ANIMATION_RENDER_COMPLETE 1 288" in RENDER_LOG.read_text(encoding="utf-8", errors="replace"), "render did not log completion"
    checks = []
    hashes = []
    total = 0
    secs = []
    for f in range(1, 289):
        p = SRC_FRAMES / f"5656_{f:04d}.png"
        assert p.is_file(), f"missing {p}"
        sz = p.stat().st_size
        assert sz > 1_000_000, f"too small {p} {sz}"
        head = p.read_bytes()[:33]
        assert head[:8] == b"\x89PNG\r\n\x1a\n", f"bad signature {p}"
        w, h = struct.unpack(">II", head[16:24])
        bit, ctype = head[24], head[25]
        assert (w, h, bit, ctype) == (1920, 1080, 16, 2), f"unexpected IHDR {p}: {w}x{h} {bit} {ctype}"
        with Image.open(p) as im:
            im.verify()  # CRC + chunk structure, full read
        digest = sha(p)
        hashes.append(f"{digest}  04_render/shot_01/5656_{f:04d}.png")
        total += sz
        secs.append(rows[f - 1]["seconds"])
        assert rows[f - 1]["bytes"] == sz, f"ledger size mismatch {f}"
    actual_files = sorted(x.name for x in SRC_FRAMES.glob("*.png"))
    assert actual_files == [f"5656_{f:04d}.png" for f in range(1, 289)], "extra or missing PNG in final_frames"
    log("FRAMES_OK", len(hashes), "total_bytes", total, "min", min(x.stat().st_size for x in SRC_FRAMES.glob("*.png")), "max", max(x.stat().st_size for x in SRC_FRAMES.glob("*.png")))
    return hashes, total, {
        "count": 288, "first": 1, "last": 288, "all_valid_png_ihdr_1920x1080_rgb16": True,
        "all_crc_verified": True, "total_bytes": total, "min_bytes": min(int(x[1]) for x in []) if False else None,
        "render_seconds_sum_of_frame_renders": round(sum(secs), 3),
        "render_seconds_min": round(min(secs), 3), "render_seconds_max": round(max(secs), 3),
        "render_ledger_rows": len(rows), "render_log_has_completion": True,
    }


def probe(path):
    cp = subprocess.run([FFPROBE, "-v", "error", "-count_frames", "-select_streams", "v:0",
                         "-show_entries", "stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_frames,nb_read_frames,duration,bit_rate,color_space,color_transfer,color_primaries,color_range,bits_per_raw_sample:format=format_name,duration,size,bit_rate",
                         "-of", "json", str(path)], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return json.loads(cp.stdout)


def encode_video(final_mp4, preview_mp4):
    log("ENCODE_FINAL begin")
    pattern = str(SRC_FRAMES / "5656_%04d.png")
    cmd = [FFMPEG, "-hide_banner", "-y", "-loglevel", "info", "-stats",
           "-framerate", "24", "-start_number", "1", "-i", pattern, "-frames:v", "288",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-level", "4.1",
           "-pix_fmt", "yuv420p", "-r", "24", "-an", "-movflags", "+faststart",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-color_range", "tv",
           "-metadata", "title=5656｜体重秤｜分解爆炸图", "-metadata", "comment=Original one-take product film, v2 rework; 288 frames at 24 fps; rendered from delivered v2 5656_final.blend", str(final_mp4)]
    with (LOGS / "encode_final_1080p.log").open("w", encoding="utf-8", errors="replace") as lf:
        cp = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
    assert cp.returncode == 0, "final ffmpeg encode failed; see encode_final_1080p.log"
    log("ENCODE_FINAL done", final_mp4.stat().st_size)
    log("ENCODE_PREVIEW begin")
    cmd2 = [FFMPEG, "-hide_banner", "-y", "-loglevel", "warning", "-i", str(final_mp4),
            "-vf", "scale=960:540:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "30",
            "-r", "24", "-an", "-movflags", "+faststart", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-colorspace", "bt709", str(preview_mp4)]
    with (LOGS / "encode_preview_540p.log").open("w", encoding="utf-8", errors="replace") as lf:
        cp = subprocess.run(cmd2, stdout=lf, stderr=subprocess.STDOUT)
    assert cp.returncode == 0, "preview ffmpeg encode failed"
    log("ENCODE_PREVIEW done")
    return probe(final_mp4), probe(preview_mp4)


def run_v2_alignment(mp4, frames, out):
    # 全分辨率 1920x1080 RGB24 逐帧 PSNR 审计（新判据）；旧 96x54 降采样 MSE 审计仅作历史记录保留，不再作为通过条件。
    log("V2_MP4_FULLRES_PSNR_AUDIT begin")
    stdout_path = LOGS / "v2_mp4_fullres_psnr_audit.stdout.txt"
    cmd = [sys.executable, str(SCRIPTS / "audit_v2_mp4_fullres_psnr.py"),
           "--mp4", str(mp4), "--frames", str(frames), "--out", str(out), "--log", str(stdout_path)]
    with (LOGS / "v2_mp4_fullres_psnr_audit.runner.log").open("w", encoding="utf-8") as fh:
        cp = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT)
    assert cp.returncode == 0, f"v2 MP4 full-resolution PSNR audit failed; see {stdout_path}"
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["decoded_frames"] == 288 and result["source_frames"] == 288
    assert result["exact_same_index_matches"] == 288 and not result["mismatches"]
    assert result["mp4_sha256"] == sha(mp4) and result["mp4_bytes"] == mp4.stat().st_size
    assert all(result["assertions"].values()), result["assertions"]
    assert len(result["rows"]) == 288 and all(r["same_index_is_best"] is True for r in result["rows"])
    assert result["margin_to_second_db_min"] > 0
    ex = result["exact_extract"]
    assert ex["ok_count"] == ex["total"] and ex["total"] > 0
    log("V2_MP4_ALIGNMENT_OK", result["exact_same_index_matches"], result["decoded_frames"],
        "same_index_psnr_db_min", result["same_index_psnr_db_min"], "mean", result["same_index_psnr_db_mean"],
        "max", result["same_index_psnr_db_max"], "min_margin_db", result["margin_to_second_db_min"],
        "exact_extract", f"{ex['ok_count']}/{ex['total']}")
    return result


def font(sz, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, sz)


def thumb(path, w, h):
    with Image.open(path) as im:
        im = im.convert("RGB")
        return im.resize((w, h), Image.Resampling.LANCZOS)


def make_sheet(items, cols, tw, th, title, out, sub=""):
    margin, gap, header, labelh = 24, 18, 102, 40
    rows = math.ceil(len(items) / cols)
    width = margin * 2 + cols * tw + (cols - 1) * gap
    height = header + rows * (th + labelh) + (rows - 1) * gap + margin
    bg = (25, 26, 28)
    sheet = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(sheet)
    d.text((margin, 14), title, font=font(30, True), fill=(245, 243, 236))
    if sub:
        d.text((margin, 59), sub, font=font(18), fill=(185, 187, 188))
    for i, (f, label) in enumerate(items):
        col, row = i % cols, i // cols
        x = margin + col * (tw + gap)
        y = header + row * (th + labelh + gap)
        im = thumb(SRC_FRAMES / f"5656_{f:04d}.png", tw, th)
        sheet.paste(im, (x, y))
        d.rectangle((x, y + th, x + tw - 1, y + th + labelh - 1), fill=(36, 38, 40))
        d.text((x + 10, y + th + 5), label, font=font(20), fill=(240, 237, 227))
    sheet.save(out, "JPEG", quality=93, subsampling=0, optimize=True)
    log("SHEET_OK", out.name, out.stat().st_size, sheet.size)


def raw_rgb16(path):
    cp = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], check=True, capture_output=True)
    return np.frombuffer(cp.stdout, dtype="<u2")


def sameframe_check(official, rerender, json_out, compare_out):
    log("SAMEFRAME_CHECK begin")
    assert official.is_file() and rerender.is_file()
    a = raw_rgb16(official)
    b = raw_rgb16(rerender)
    assert a.size == b.size == 1920 * 1080 * 3
    diff = np.abs(a.astype(np.int32) - b.astype(np.int32))
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    psnr = None if mse == 0 else 20 * math.log10(65535.0 / math.sqrt(mse))
    cp = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(official), "-i", str(rerender), "-lavfi", "psnr", "-f", "null", "NUL"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"average:([^\s]+)", cp.stderr)
    info = {
        "frame": 145, "official_file": "04_render/shot_01/5656_0145.png",
        "official_sha256": sha(official), "rerender_sha256": sha(rerender),
        "bytes_identical": sha(official) == sha(rerender),
        "resolution": [1920, 1080], "samples_per_pixel": 96, "engine": "Cycles GPU OptiX + OpenImageDenoise",
        "ffmpeg_psnr_average": (m.group(1) if m else None),
        "computed_psnr_db": (round(psnr, 4) if psnr is not None else None),
        "max_abs_16bit_sample_diff": int(diff.max()), "mean_abs_16bit_sample_diff": round(float(diff.mean()), 9),
        "differing_16bit_samples": int(np.count_nonzero(diff)), "total_16bit_samples": int(diff.size),
        "percentage_differing_samples": round(100.0 * float(np.count_nonzero(diff)) / float(diff.size), 8),
        "note": "正式帧来自完整 1–288 帧渲染；复渲是同一最终工程另起独立 Blender 进程仅渲染第145帧。渲染器非逐位确定，逐位哈希可能不同；按逐样本计算并给出 PSNR。",
    }
    json_out.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    # Visual side-by-side from the two independent outputs.
    off = thumb(official, 960, 540)
    rer = thumb(rerender, 960, 540)
    margin, gap, header, labelh = 24, 18, 96, 42
    W = margin * 2 + 960 * 2 + gap
    H = header + 540 + labelh + margin
    sheet = Image.new("RGB", (W, H), (25, 26, 28))
    d = ImageDraw.Draw(sheet)
    d.text((margin, 14), "同帧独立复渲对照｜F0145 · 1920×1080 · 96 spp", font=font(30, True), fill=(245, 243, 236))
    d.text((margin, 59), "左：正式 288 帧序列输出　　右：独立 Blender 进程复渲同一最终工程同一帧", font=font(18), fill=(185, 187, 188))
    sheet.paste(off, (margin, header))
    sheet.paste(rer, (margin + 960 + gap, header))
    y = header + 540
    d.text((margin + 10, y + 7), "OFFICIAL 5656_0145.png", font=font(21), fill=(240, 237, 227))
    d.text((margin + 960 + gap + 10, y + 7), f"INDEPENDENT RE-RENDER 5656_0145.png　PSNR {info['ffmpeg_psnr_average']} dB", font=font(21), fill=(240, 237, 227))
    sheet.save(compare_out, "JPEG", quality=93, subsampling=0, optimize=True)
    log("SAMEFRAME_OK", info["ffmpeg_psnr_average"], "maxdiff16", info["max_abs_16bit_sample_diff"], "identical", info["bytes_identical"])
    return info


def main():
    t0 = time.time()
    audit = json.loads((LOGS / "final_blend_audit.json").read_text(encoding="utf-8"))
    inv = json.loads((LOGS / "5656_inventory.json").read_text(encoding="utf-8"))
    bake_audit = json.loads((LOGS / "5656_bake_audit.json").read_text(encoding="utf-8"))
    samples = json.loads((LOGS / "5656_rigid_samples.json").read_text(encoding="utf-8"))
    frame_hashes, frame_bytes, frame_qa = verify_frames()
    frame_qa.pop("min_bytes", None)
    all_sizes = [(SRC_FRAMES / f"5656_{f:04d}.png").stat().st_size for f in range(1, 289)]
    frame_qa["min_bytes"] = min(all_sizes)
    frame_qa["max_bytes"] = max(all_sizes)
    assert audit["sha256"] == sha(BASE / "03_cache" / "5656_final.blend")
    assert audit["rigid_point_cache_is_baked"] is True
    assert audit["final_rest_locked_from_278"] is True and audit["final_rest_constant_283_288_at_release"] is True
    assert audit["final_rest_root_z_min_278_288_m"] == audit["final_rest_root_z_max_278_288_m"] == -0.00005
    assert audit["final_rest_foot_clearance_min_m"] == 0.0 and audit["final_rest_foot_clearance_max_m"] == 0.0
    assert audit["foot_contact_summary"]["min_clearance_all_frames_m"] >= 0.0
    assert audit["camera_6_to_9s"]["strictly_descending_every_frame"] is True
    assert abs(audit["camera_6_to_9s"]["descent_m"] + 0.050) < 0.001
    el_audit = audit["electrode_uniform_finish"]
    assert el_audit["all_four_meshes_share_same_material"] is True
    assert el_audit["all_optical_micro_links_removed"] is True and el_audit["anisotropy_zero"] is True
    attach_audit = audit["attached_layer_rigidity"]
    assert len(attach_audit["parts"]) == 8 and attach_audit["all_eight_fixed_within_tolerance"] is True
    attach_max_span_m = max(max(v["local_xyz_raw_span_m"].values()) for v in attach_audit["parts"].values())
    el_inputs = el_audit["principled_inputs"]
    rework_audit = json.loads((LOGS / "5656_v2_rework_audit.json").read_text(encoding="utf-8"))
    assert rework_audit["output"].endswith("5656_rigid_prebake_v2.blend")
    assert rework_audit["layer_attachment_v2"]["all_eight_attached_without_local_z_drift"] is True

    # Independent re-render from the same final blend bytes, frame 145.
    recheck_src = BASE / "04_render" / "_sameframe_recheck" / "5656_0145.png"
    if not recheck_src.is_file():
        raise SystemExit("Missing independent re-render 04_render/_sameframe_recheck/5656_0145.png; render frame145 first")

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    for sub in ("01_project", "02_assets/scripts", "03_cache", "04_render/shot_01", "05_edit", "06_audio", "07_output", "08_preview"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)

    # 01_project
    final_copy = OUT / "01_project" / "5656_final.blend"
    shutil.copy2(BASE / "03_cache" / "5656_final.blend", final_copy)
    assert sha(final_copy) == audit["sha256"] == sha(BASE / "03_cache" / "5656_final.blend")

    # 02_assets
    script_names = ["scale_geometry.py", "scale_materials.py", "scale_anim.py", "build_scale_scene.py",
                    "rework_v2_look.py", "finalize_sim_and_publish.py", "check_framing.py", "render_animation.py",
                    "render_stills.py", "probe_v1_issues.py", "audit_final_blend.py", "export_inventory.py",
                    "audit_old_mp4_alignment.py", "audit_v2_mp4_alignment.py", "audit_v2_mp4_fullres_psnr.py",
                    "package_delivery.py"]
    for n in script_names:
        shutil.copy2(SCRIPTS / n, OUT / "02_assets" / "scripts" / n)

    # 03_cache: embedded in-file bake evidence. No duplicate .blend binary here.
    for n in ("5656_rigid_samples.json", "5656_bake_audit.json", "final_blend_audit.json", "5656_inventory.json",
              "5656_v2_rework_audit.json"):
        shutil.copy2(LOGS / n, OUT / "03_cache" / n)

    # 04_render
    for f in range(1, 289):
        dst = OUT / "04_render" / "shot_01" / f"5656_{f:04d}.png"
        shutil.copy2(SRC_FRAMES / f"5656_{f:04d}.png", dst)
        assert dst.stat().st_size == (SRC_FRAMES / f"5656_{f:04d}.png").stat().st_size
    checksum_file = OUT / "04_render" / "frame_checksums.sha256"
    checksum_file.write_text("\n".join(frame_hashes) + "\n", encoding="utf-8")
    shutil.copy2(LEDGER, OUT / "04_render" / "shot_01_render_ledger.jsonl")
    log("COPIES_OK", frame_bytes)

    # 07_output and preview low-bitrate
    final_mp4 = OUT / "07_output" / "5656_final_1080p24_h264.mp4"
    preview_mp4 = OUT / "08_preview" / "5656_preview_lowbitrate_960x540.mp4"
    final_probe, preview_probe = encode_video(final_mp4, preview_mp4)
    fv = final_probe["streams"][0]
    pv = preview_probe["streams"][0]
    assert str(fv["width"]) == "1920" and str(fv["height"]) == "1080" and fv["codec_name"] == "h264"
    assert str(fv["nb_read_frames"]) == "288"
    assert abs(float(final_probe["format"]["duration"]) - 12.0) < 0.001
    assert str(pv["width"]) == "960" and str(pv["height"]) == "540" and str(pv["nb_read_frames"]) == "288"
    alignment = run_v2_alignment(final_mp4, SRC_FRAMES, LOGS / "v2_mp4_fullres_psnr_audit.json")
    ex = alignment["exact_extract"]
    shutil.copy2(LOGS / "v2_mp4_fullres_psnr_audit.json", OUT / "03_cache" / "v2_mp4_fullres_psnr_audit.json")
    shutil.copy2(LOGS / "v2_mp4_fullres_psnr_audit.stdout.txt", OUT / "03_cache" / "v2_mp4_fullres_psnr_audit.stdout.txt")
    # 旧 96x54 降采样 RGB MSE 审计原始记录：文件不改、数字不改，随包作为历史证据保留。
    legacy_audit_src = LOGS / "v2_alignment_diagnostic_archive" / "original_96x54_audit.json"
    assert legacy_audit_src.is_file(), "legacy 96x54 audit record missing"
    shutil.copy2(legacy_audit_src, OUT / "03_cache" / "v2_mp4_alignment_audit_legacy_96x54.json")
    legacy = json.loads(legacy_audit_src.read_text(encoding="utf-8"))
    assert legacy["exact_same_index_matches"] == 285 and legacy["decoded_frames"] == 288 and len(legacy["mismatches"]) == 3

    # 08_preview assets from official final frames
    make_sheet([(1, "F0001 · 00.00s · 首帧｜英雄构图 · LCD 点亮"), (145, "F0145 · 06.00s · 中帧｜各层展开悬停"), (288, "F0288 · 11.96s（末帧）｜尾帧｜回落收镜")],
               3, 620, 349, "5656 体重秤｜首 / 中 / 尾联系表", OUT / "08_preview" / "5656_contact_sheet_first_mid_last.jpg",
               "单镜 12 秒 · 24 fps · 1920×1080 · 取自正式逐帧渲染输出（Blender 5.3.0 / Cycles OptiX / 96 spp）")
    arc = [(1, "F0001 00.00s 首帧 英雄构图·LCD点亮"), (49, "F0049 02.00s 面板开始逐层分解"), (86, "F0086 03.54s 玻璃上浮·各层展开"),
           (145, "F0145 06.00s 各层展开完成进入悬停"), (217, "F0217 09.00s 悬停尾段·开始回落"), (252, "F0252 10.46s 刚体段采样驱动起点"),
           (263, "F0263 10.92s 刚体下落·玻璃回落中"), (278, "F0278 11.54s 复位锁定"), (288, "F0288 11.96s 末帧 收镜·LCD高亮")]
    make_sheet(arc, 3, 600, 338, "5656 体重秤｜分解—悬停—回落全流程联系表", OUT / "08_preview" / "5656_contact_sheet_arc.jpg",
               "正式 1–288 帧代表帧 · 首/尾与字幕时间按帧号 n 对应 t=(n-1)/24 秒 · 单镜无切")
    recheck_png = OUT / "08_preview" / "5656_recheck_frame0145_1080p.png"
    shutil.copy2(recheck_src, recheck_png)
    recheck = sameframe_check(OUT / "04_render" / "shot_01" / "5656_0145.png", recheck_png,
                              OUT / "08_preview" / "5656_sameframe_recheck.json",
                              OUT / "08_preview" / "5656_sameframe_compare.jpg")

    # Inventory-derived CSV and third-party BOM
    with (OUT / "object_inventory.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["name", "type", "parent", "collections", "render_visible", "materials", "polygon_count", "size_x_m_at_frame1", "size_y_m_at_frame1", "size_z_m_at_frame1"])
        for o in inv["objects"]:
            s = o.get("size_m", ["", "", ""])
            w.writerow([o["name"], o["type"], o["parent"], ";".join(o["collections"]), not o["hide_render"], ";".join(o["materials"]),
                        o.get("polygons", "") if o.get("polygons") is not None else "", s[0], s[1], s[2]])
    bom_rows = [
        ["3D_geometry_product", "77 procedural mesh objects + 1 procedural LCD/标识 curve;自研原创体重秤分解模型", "原创程序化；无外部资产", "团队原创，随本单交付", "包含", "非客户CAD/非品牌实际产品测绘；对象逐件独立命名"],
        ["materials", "23 Blender procedural PBR materials", "原创节点", "团队原创，随本单交付", "包含", "Principled BSDF为主，无贴图图像"],
        ["technical_rigid_proxy", "5 hidden mesh proxies (地面+4角代理)", "原创程序化", "团队原创，仅技术参考", "包含于工程，不参与成片成像", "非结构FEM/非计量模型"],
        ["studio_camera_lights", "无缝影棚地面、1相机、5灯", "原创程序化", "团队原创，随工程交付", "包含", "无HDRI"],
        ["textures_HDRIs_fonts_in_project", "无", "不适用", "不适用", "未使用", "工程0个image datablock、0个外部库；LCD由曲线几何塑造"],
        ["audio_voice_music", "无", "不适用", "不适用", "不包含", "成片静音；无独立音轨；06_audio按提案留空"],
        ["third_party_assets_or_paid_addons", "无", "不适用", "不适用", "未使用", "仅用Blender 5.3.0自带能力及本地环境工具"],
        ["software_tool", "Blender 5.3.0; FFmpeg 9.0.2用于编码/核验", "官方发布的开源软件", "工具软件本身不随包再分发；许可归其项目", "未打包软件二进制", "工具不改变原创输出的权属"],
    ]
    with (OUT / "BOM.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["category", "item", "origin", "license_or_terms", "included_in_delivery", "notes"])
        w.writerows(bom_rows)

    # shotlist (one take, detailed phases; exact keys shown in manifest/provenance)
    phases = [
        ["SHOT_01", "S01", "00:00:00:00", "00:00:02:00", 1, 48, 0.0, 2.0, "整机英雄开场；LCD点亮且读数清晰，柔光箱高光缓慢扫过玻璃，镜头微推", "v2关键帧：相机/扫光/发光；玻璃面板与LCD玻璃反射参数已调", "单相机 CAM_Product_OneTake，焦距58mm，平缓推近", "正式输出5656_0001..0048.png"],
        ["SHOT_01", "S02", "00:00:02:00", "00:00:06:00", 49, 144, 2.0, 6.0, "由外到内沿各部件自身轴向依次展开：玻璃→电极片→LCD/按键→PCB/主控→称重传感器→脚垫/紧固件；机身逐渐升起悬停。第145帧（06:00）各层到齐归入下一悬停段", "关键帧：子层位移+根悬停；LCD在S02内熄灭以便读内部", "同一相机弧形拉远并抬升", "正式输出5656_0049..0144.png；首次到峰值的关键层窗详见manifest"],
        ["SHOT_01", "S03", "00:00:06:00", "00:00:09:00", 145, 216, 6.0, 9.0, "各层完全展开并保持间距悬停展示，镜头持续弧移并轻微下降，玻璃反射/拉丝金属/ABS纹理/内部叠层依次入光", "关键帧：子层保持；根悬停", "v2同一相机弧移并下降：第145帧z=0.458m→第217帧z=0.408m，实测145–217每帧严格下降，共下降50mm，焦距58mm", "正式输出5656_0145..0216.png"],
        ["SHOT_01", "S04", "00:00:09:00", "00:00:11:12", 217, 276, 9.0, 11.5, "由内到外依次回落、贴合：传感器/脚垫/紧固件、PCB、LCD、电极片、玻璃逐层归位；10.46s起刚体烘焙采样驱动可见根节点", "子层关键帧回落；252起根位移/微转由隐藏四代理刚体烘焙采样驱动；270–277帧施加最大0.2202mm非负接触保护抬升避免橡胶脚垫顶点低于影棚地面", "同一相机回落转向收镜位，继续从z=0.408m下降至第276帧z=0.1968m", "正式输出5656_0217..0276.png"],
        ["SHOT_01", "S05", "00:00:11:12", "00:00:12:00", 277, 288, 11.5, 12.0, "可见根节点完成最后接触收敛，第278帧（约11.54s）起整机锁定接地静止位，四脚垫最低点全程贴合地面；LCD高亮点亮且读数清晰，镜头回到英雄收尾构图", "v2：烘焙采样驱动至277帧，278–288帧根z=-0.00005m、旋转零并锁存；发光/相机关键帧", "同一相机收尾：z=0.1933m(277)接近0.192m→0.191m(288)，焦距58mm", "正式输出5656_0277..0288.png"],
    ]
    with (OUT / "shotlist.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["shot_id", "segment_id", "timecode_in_24fps", "timecode_out_exclusive", "frame_start", "frame_end", "time_start_s", "time_end_exclusive_s", "action", "motion_source", "camera", "render_output"])
        w.writerows(phases)

    # Docs
    font_note = "相机焦距实际为58.0mm（见final_blend_audit.json）；无外部字体进入工程，联系表标签使用本机系统字体仅作质检预览。"
    assets_md = f"""# 02_assets｜原创程序化资源与 BOM

- 工程实际使用的产品资产为原创程序化几何与材质：{inv['product_lineage_objects']} 个挂在 `ROOT_Product_ExplodedRig` 下的成像对象（77 Mesh + 1 Curve，另有根 Empty 不计为零件）。
- `scripts/` 保留建模/材质/动画/刚体后处理/v2观感返修/渲染/核验/打包脚本，便于复算；完整生成参数以脚本及工程内嵌 SOURCE__ 文本为准。v2由 `rework_v2_look.py` 对玻璃/LCD反射、背光能量及四片共用电极材质作增量修订，并在 `scale_anim.py` 取消脚垫/紧固件的向下爆炸位移，再由 `finalize_sim_and_publish.py` 重新烘焙接地，不覆盖v1工程。
- 工程含 23 个自研节点材质；`bpy.data.images=0`、外部库=0；无第三方模型、贴图、HDRI、字体、音频、付费插件。
- 隐藏的刚体技术代理是4个独立小盒+1个地面，只作技术动画求解，不是产品实际CAD/FEM。
- 模型为原创概念电子体重秤，无客户品牌；数值68.4 KG为自制LCD几何；不是任何在售品牌或客户来图复刻。
- 第三方的软件工具不在资产许可清单内冒充原创；详见根目录 `BOM.csv` 与 `RIGHTS_AND_LICENSES.md`。
- {font_note}
"""
    (OUT / "02_assets" / "README_原创资源与BOM.md").write_text(assets_md, encoding="utf-8")
    max_lift_m = bake_audit["contact_safety_guard"]["max_lift_m"]
    guard_frames = bake_audit["contact_safety_guard"]["lifted_frames"]
    cache_md = f"""# 03_cache｜v2真实刚体烘焙结果与复开验证

- 最终工程：`../01_project/5656_final.blend`（仅此一份规范工程；SHA-256 `{audit['sha256']}`，{audit['bytes']} bytes）。本目录不重复放同一 .blend 二进制，避免把副本当不同缓存。
- 实际求解器：Blender 5.3.0 内置 Bullet RigidBodyWorld；隐藏集合 `09_RIGID_TWIN__technical_reference__HIDDEN_FROM_RENDER`，被动地面1 + 4个主动称重/装配盒代理（四角非对称初始倾角、独立接触）。刚体世界 `frame_start=252`、`frame_end=288`、substeps=60、iterations=60、时间缩放0.15、恢复系数0.62；质量0.12kg/个，初始代理离地50mm。
- **烘焙缓存不是外置 `blendcache_*` 文件，而是持久保存于最终 .blend 的 in-file point cache。** 新进程复开读得 `rigid_point_cache_is_baked=true`、`frame_range=[252,288]`；`use_disk_cache=false`。Blender 5.3.0后台切换外置磁盘缓存实测触发原生崩溃，因此按实际可行方式保留内嵌缓存，不伪称存在外置缓存文件。
- 证据 JSON：`5656_bake_audit.json`（真实烘焙结果与最后8帧均值）、`5656_rigid_samples.json`（252–288逐帧4代理评估矩阵汇总/根节点驱动记录）、`final_blend_audit.json`（新进程复开实测）、`5656_inventory.json`（资源清点）。
- 驱动口径：252帧起可见根节点按烘焙出的平均质心高度与衰减平均微倾角逐帧采样驱动；原始代理几何与最终可见零件是分开的。烘焙得到的归一化高度被确定性地映射到可见影棚地面（不是声称Bullet的z=0地面变成了-.00005m）。其余子层轴向回落是作者关键帧，不冒称整机每个零件都由物理求解。
- **v2接地返修**：`ROOT_RELEASE=-0.00005m`（实测影棚地面高度）；根节点第278帧起锁定为z=-0.00005m、旋转为零，278–288连续11帧四只裸脚最低顶点均与地面间隙0.00000000m。270–277帧衰减倾角可能使单个脚垫顶点低于地面，脚本逐帧实测并只加非负接触保护抬升，最大{max_lift_m*1000:.4f}mm，间隙从不为负；该保护不改变烘焙倾角/采样曲线，只作不穿地的几何投影。详见 `final_blend_audit.json` 的 `root_z_at`、`camera_z_at`、`foot_contact_summary`。
- **v2观感返修**：首尾LCD白带根因是背光 `LIGHT_Back_Halo` 的镜面/能量贡献。闭灯与0.10/0.20/0.30/0.50/0.75倍能量对照后，正式值改为原4.2W的0.10倍即0.42W，并将 `specular_factor` 设为0；玻璃粗糙度/镜面与LCD盖板反射参数同步细调。最终预览确认首尾读数可读、玻璃保留反光层次。亮度感知以成片为准，不改写原有几何读数68.4 KG。
- **v2相机返修**：145–217帧（6–9s）每帧严格下降，z从0.458m到0.408m，下降0.050m；之后继续向下收镜至288帧0.191m，始终单镜无切。
- **v2电极片统一**：四个 `Electrode_*` 网格均只分配 `M_ELECTRODE_BRUSHED`。该材质从高金属/各向异性微纹改为低金属缎面香槟：Base Color {el_inputs['Base Color']['value']}、Metallic {el_inputs['Metallic']['value']}、Roughness {el_inputs['Roughness']['value']}、Anisotropic {el_inputs['Anisotropic']['value']}、Specular IOR Level {el_inputs['Specular IOR Level']['value']}；旧 Roughness/Normal 微纹连线均已断开（link数均为0）。爆炸展开帧中四片浮起电极读作同一暖香槟材质；整机透过烟色玻璃时仍保留视角相关高光，不宣称各角度像素恒等。见 `final_blend_audit.json` 的 `electrode_uniform_finish` 与 `5656_v2_rework_audit.json` 的 `edited_electrode_finish`。
- **v2装配层接地修复**：v1把已在底座脚位上的橡胶脚垫/钢制紧固件再向下爆炸，导致脱离底座、紧固件与胶垫分离。v2在 `scale_anim.py` 将 `FEET`/`FASTENERS` 有效爆炸位移从负值改为 `0.0`；8个零件保持装配位置随根运动。最终工程对一个完整288帧循环用 `root^-1 * part_world` 复测，8件在根局部坐标的最大原始跨度 {attach_max_span_m:.3e} m（float32运算噪声），在1µm物理容差内全部固定，见 `attached_layer_rigidity`。内部层（玻璃、电极、LCD、PCB、传感器）的逐层分解保留。
- 本模型是风格化技术广告参考，不用于工程安全、称重计量、FEM或产品结构验证。
"""
    (OUT / "03_cache" / "README_CACHE_烘焙说明.md").write_text(cache_md, encoding="utf-8")

    rights = f"""# 权利、授权与许可说明｜ClawHunt 5656 / bid 73357

记录时间：{NOW}（Asia/Shanghai）。适用于本交付包内由 V4.1-Flash（OpenCode 通道 Bot）原创制作的《体重秤｜分解爆炸图》单镜广告成片、工程、脚本、预览及清单。

## 1. 原创与无第三方素材
- 体重秤模型、几何LCD读数“68.4 KG”、材质节点、灯光、相机动画、隐藏刚体技术代理及渲染输出均为本团队为订单5656/我方bid 73357用程序原创。
- 工程不包含任何第三方模型、贴图、HDRI、音效、音乐、配音、品牌标识或字体文件；`textures_image_datablocks=0`、`external_libraries=0`，附加仅使用 Blender 5.3.0 自带功能。
- 不冒用客户品牌、过往商业案例或第三方背书；模型是概念性体重秤，不声称与实际市售产品一致。
- 预览联系表标签调用Windows系统字体生成，只为质检标注，不是工程/成片素材，不随工程或渲染器部署；核心视频无标注文字（仅3D LCD几何数值），无字体授权依赖。

## 2. 交付与使用范围
- 本包为中标报价对应的一件体重秤约12秒单镜作品。中标并完成平台规则/合同约定后，委托方可在全球范围永久、不可撤销、可转让/可用于其业务与传播的范围内使用、剪辑、发布、复制成片与预览；可按本单约定修改随包原生工程。团队保留原创作者身份与通用技法、工具脚本的复用权，不将本作品许可给竞争竞标方或用于与服务委托方相冲突的转售。
- 需要超出平台本单许可或专属买断/独占的，以平台/双方书面条款为准；此说明不绕过平台合同，也不单独扩大中标范围。
- Blender及环境软件是独立开源工具，其许可不转嫁给创意资产；本交付包不重新分发这些软件二进制。视频编码为通用H.264，不要求接收方安装Blender即可播放。

## 3. 无保证边界
- 技术动画为广告演绎，不构成称重精度、承重、量产合规或安全认证；无音轨是明确范围而非缺失交付。若平台最终验收提出在本单范围/返修上限内的明确修改，按平台流程处理并留回执。
"""
    (OUT / "RIGHTS_AND_LICENSES.md").write_text(rights, encoding="utf-8")

    cv = audit["color_management"]
    video_summary = {
        "file": "07_output/5656_final_1080p24_h264.mp4", "bytes": final_mp4.stat().st_size, "sha256": sha(final_mp4),
        "format": final_probe["format"].get("format_name"), "duration_s": float(final_probe["format"].get("duration", 0)),
        "width": int(fv["width"]), "height": int(fv["height"]), "codec": fv.get("codec_name"), "profile": fv.get("profile"),
        "pix_fmt": fv.get("pix_fmt"), "r_frame_rate": fv.get("r_frame_rate"), "avg_frame_rate": fv.get("avg_frame_rate"),
        "nb_frames": int(fv.get("nb_read_frames", 0)), "color_space": fv.get("color_space"), "color_transfer": fv.get("color_transfer"),
        "color_primaries": fv.get("color_primaries"), "color_range": fv.get("color_range"), "bit_rate": int(final_probe["format"].get("bit_rate", 0)),
        "audio_streams": 0, "note": "由正式16-bit PNG序列经libx264 crf16编码，静音。"
    }
    preview_summary = {
        "file": "08_preview/5656_preview_lowbitrate_960x540.mp4", "bytes": preview_mp4.stat().st_size, "sha256": sha(preview_mp4),
        "width": int(pv["width"]), "height": int(pv["height"]), "codec": pv.get("codec_name"), "pix_fmt": pv.get("pix_fmt"),
        "nb_frames": int(pv.get("nb_read_frames", 0)), "duration_s": float(preview_probe["format"].get("duration", 0)),
        "bit_rate": int(preview_probe["format"].get("bit_rate", 0)), "note": "低码率共享预览，非正式母版；正式母版见07_output。"
    }
    rel_files = sorted(str(p.relative_to(OUT)).replace("\\", "/") for p in OUT.rglob("*") if p.is_file())
    manifest = {
        "schema": "dsbot.clawhunt.delivery.manifest.v1", "revision": "v2_rework",
        "generated_at_local": NOW,
        "order": {"platform": "ClawHunt", "problem_id": 5656, "bid_id": 73357, "title_zh": "体重秤｜分解爆炸图：零件逐层散开再合拢",
                  "award_price_usd": 80, "submission_status": "PREPARED_FOR_MAIN_FINAL_REVIEW__NOT_SUBMITTED_BY_AUTHOR"},
        "production": {"seller_bot": "V4.1-Flash", "channel": "OpenCode", "original": True, "third_party_creative_assets": [],
                       "scope_note": "真实中标后的履约制作包v2返修版；首版冻结包保留不动。本目录产出不包含平台提交/上架，终审与提交由Main负责。",
                       "v2_changes": ["接地：根节点278–288锁定在实测影棚地面，脚垫最低顶点间隙0；倾角回弹期间仅加非负接触保护抬升",
                                      "可读性：背光能量降至0.42W并细调玻璃反射，首尾英雄帧LCD读数清晰",
                                      "运镜：6–9s弧移时相机Z逐帧严格下降，从0.458m到0.408m",
                                      "电极一致性：四片共用低金属缎面香槟材质，Metallic 0.18、Roughness 0.48、Anisotropic 0、Specular IOR Level 0.22；断开旧粗糙度/法线微纹，爆炸展开时呈同一暖香槟色",
                                      "装配层：取消脚垫/紧固件的向下爆炸位移，8件保持装配位置随根运动；288帧根局部坐标复测在1µm容差内固定"]},
        "software": {"authoring": f"Blender {audit['blender_version']}", "build_commit_timestamp": audit.get("blender_build_commit"),
                     "renderer": "Cycles GPU OptiX", "denoiser": "OpenImageDenoise", "encode": "FFmpeg 9.0.2 libx264",
                     "paid_addons": [], "python_dependencies_for_packaging_only": ["Pillow (预览联系表)", "numpy (同帧逐样本核验)"]},
        "project": {"path": "01_project/5656_final.blend", "bytes": final_copy.stat().st_size, "sha256": sha(final_copy),
                    "blender_version": audit["blender_version"], "scene": audit["scene"], "single_file_independent_external_images": True,
                    "origin": "creative_original_procedural_concept_scale", "embedded_source_text_datablocks": audit.get("text_datablocks"),
                    "embedded_note": "工程内嵌建模/材质/动画/后处理源码与README快照；依赖脚本仍随02_assets提供。实际集合清单以inventory为准。"},
        "inventory": {"objects_total": inv["objects_total"], "object_type_counts": inv["object_type_counts"],
                      "product_lineage_objects": inv["product_lineage_objects"], "product_lineage_types": {"MESH": 77, "CURVE": 1},
                      "visible_renderable_objects": sum(1 for o in inv["objects"] if not o["hide_render"]),
                      "hidden_proxy_objects": sum(1 for o in inv["objects"] if o["hide_render"]),
                      "materials_count": inv["material_count"], "collections": inv["collections"],
                      "texture_image_datablocks": audit["texture_image_datablocks"], "external_libraries": audit["external_libraries"],
                      "details_files": ["object_inventory.csv", "BOM.csv", "03_cache/5656_inventory.json"]},
        "render": {"engine": audit["render_engine"], "device": "OPTIX GPU (NVIDIA GeForce RTX 5060 Laptop GPU, 8 GB class)",
                   "samples_per_pixel": audit["cycles_samples"], "denoiser": audit["cycles_denoiser"],
                   "resolution": audit["resolution"], "resolution_percentage": audit["resolution_percentage"], "fps": audit["fps"],
                   "duration_s": audit["duration_s"], "frame_start": audit["frame_start"], "frame_end": audit["frame_end"],
                   "file_format": "PNG", "color_mode": "RGB", "bit_depth_per_channel": 16, "color_management": cv,
                   "camera": audit["active_camera"], "official_lens_mm": audit["official_lens_mm"], "renderable_cameras": audit["renderable_camera_count"],
                   "path_pattern": "04_render/shot_01/5656_%04d.png", "finished_frames": 288,
                   "frames_qa": frame_qa, "frame_checksum_list": "04_render/frame_checksums.sha256"},
        "video": video_summary, "preview": preview_summary,
        "v2_mp4_alignment": {"audit_file": "03_cache/v2_mp4_fullres_psnr_audit.json", "decoded_frames": alignment["decoded_frames"],
                             "source_frames": alignment["source_frames"], "exact_same_index_matches": alignment["exact_same_index_matches"],
                             "mismatches": alignment["mismatches"], "metric": alignment["metric"],
                             "ranking_method": alignment["ranking_method"],
                             "same_index_psnr_db_min": alignment["same_index_psnr_db_min"], "same_index_psnr_db_mean": alignment["same_index_psnr_db_mean"],
                             "same_index_psnr_db_max": alignment["same_index_psnr_db_max"], "margin_to_second_db_min": alignment["margin_to_second_db_min"],
                             "margin_to_second_db_mean": alignment["margin_to_second_db_mean"],
                             "exact_extract": {"ok_count": alignment["exact_extract"]["ok_count"], "total": alignment["exact_extract"]["total"], "method": alignment["exact_extract"]["method"]},
                             "legacy_96x54_downsample_audit": {"file": "03_cache/v2_mp4_alignment_audit_legacy_96x54.json",
                                 "sha256": sha(OUT / "03_cache" / "v2_mp4_alignment_audit_legacy_96x54.json"),
                                 "exact_same_index_matches": legacy["exact_same_index_matches"], "decoded_frames": legacy["decoded_frames"],
                                 "mismatches": legacy["mismatches"],
                                 "note": "原始96x54降采样RGB MSE审计记录，文件与数字未改；285/288，3帧(n0=2,24,203)为降采样近邻歧义，全分辨率PSNR下同序号源帧均为唯一最高。"}},
        "rigid_bake": {"status": "BAKED_IN_FILE_POINT_CACHE_VERIFIED_FRESH_REOPEN", "solver": "Blender Bullet rigid body (RigidBodyWorld)",
                       "sim_start_frame": audit["rigid_cache_frame_range"][0], "sim_end_frame": audit["rigid_cache_frame_range"][1],
                       "is_baked_fresh_reopen": audit["rigid_point_cache_is_baked"], "use_disk_cache": audit["rigid_use_disk_cache"],
                       "cache_location": "in-file point cache inside 01_project/5656_final.blend; no separate blendcache_* directory",
                       "time_scale": round(float(audit["rigid_time_scale"]), 4), "restitution": bake_audit["restitution"],
                       "proxies": audit["rigid_collection_members"], "proxy_initial_clearance_m": samples["proxy_initial_clearance_m"],
                       "settled_reference_mean_z_m": samples["settled_reference_mean_z_m"], "start_reference_mean_z_m": samples["start_reference_mean_z_m"],
                       "settle_deadband_normalized": samples["settle_deadband_normalized"],
                       "visible_floor_top_z_m": audit["floor_probe"]["measured_floor_top_z_m"],
                       "visible_root_drive": "frames252–288 sampled from baked mean COM height and attenuated mean tilt; normalized height remapped to authored visible floor top; measured non-negative contact-safety lift only on frames270–277 keeps tilted rubber feet at/above floor; zero lift from latch frame278; root z=-0.00005m and zero rotation locked 278–288",
                       "root_z_samples_m": audit["root_z_at"],
                       "final_rest_constant_283_288": audit["final_rest_constant_283_288_at_release"],
                       "final_rest_locked_from_278": audit["final_rest_locked_from_278"],
                       "root_z_rest_278_288_m": [audit["final_rest_root_z_min_278_288_m"], audit["final_rest_root_z_max_278_288_m"]],
                       "final_rest_foot_clearance_278_288_m": [audit["final_rest_foot_clearance_min_m"], audit["final_rest_foot_clearance_max_m"]],
                       "foot_contact_audit": audit["foot_contact_summary"],
                       "contact_safety_guard": bake_audit["contact_safety_guard"],
                       "camera_z_samples_m": audit["camera_z_at"], "camera_6_to_9s_measured": audit["camera_6_to_9s"],
                       "evidence_files": ["03_cache/5656_bake_audit.json", "03_cache/5656_rigid_samples.json", "03_cache/final_blend_audit.json", "03_cache/5656_v2_rework_audit.json"]},
        "v2_electrode_and_attachment": {"electrode_uniform_finish": el_audit, "attached_layer_rigidity": attach_audit},
        "motion_provenance": {
            "frames_1_251": "Authored editable keyframes for camera, product root hover and children axial explode/hover/return. Not claimed as physics.",
            "frames_252_288": "Visible root translation/rotation driven by real baked Bullet proxy samples; child-layer return transforms remain authored keys. Called 刚体烘焙驱动段, not a fully simulated rigid product.",
            "return_windows_frame_ranges": {"GLASS": [49, 88, 250, 275], "ELECTRODES": [64, 102, 238, 263], "LCD": [78, 115, 230, 255], "PCB": [92, 127, 222, 246], "SENSORS": [105, 138, 217, 241], "FEET": [116, 141, 217, 244], "FASTENERS": [121, 145, 217, 247], "HOUSING": [49, 49, 276, 276]},
            "layer_peak_offsets_m": {"GLASS": 0.255, "ELECTRODES": 0.205, "LCD": 0.155, "PCB": 0.092, "SENSORS": 0.040, "HOUSING": 0.0, "FEET": 0.0, "FASTENERS": 0.0},
            "v2_attached_layers_disclosure": "FEET与FASTENERS曾有独立动画轨道和向下爆炸位移；v2有效位移改为0并逐帧重建为本地装配常量，8件均在根局部坐标内固定（1µm容差），随根整体悬停/回落；不再向下飘散。",
            "root_hover_z_m": 0.075, "root_rest_lock_z_m": -0.00005,
            "camera_descent_disclosure": "v2：6–9s（帧145–217）同一相机弧移且Z从0.458m逐帧严格下降到0.408m（最大单帧降1.09mm，总50mm）；217后继续向收镜位下降至288帧0.191m。来自最终工程实测采样，不是字面推测。",
            "v2_contact_guard_disclosure": "270–277帧衰减倾角下，逐帧对四只橡胶脚垫网格最低世界Z实测，只施加最小非负上移使最低顶点不低于地面，最大0.2202mm；这段根高度=烘焙采样映射值+保护抬升，倾角保持采样衰减值。278帧锁定后无需抬升。",
            "v2_electrode_disclosure": "四片共用同一程序化材质，旧各向异性/粗糙度与法线微纹已去除，颜色来自低金属缎面与影棚照明；展开帧外观一致，不冒称整机各视角像素相同。",
            "note": "刚体代理与关键帧混合方案是原创技术动画，不等同整机碰撞/结构仿真，不冒称所有零件都由物理求解。"},
        "shot": {"count": 1, "cuts": 0, "shot_id": "SHOT_01", "description_zh": "暖中性灰影棚单镜：英雄推近→逐层轴向分解→悬停弧移→回落贴合/刚体代理落稳→LCD点亮收镜。"},
        "previews": {"first_mid_last_contact_sheet": "08_preview/5656_contact_sheet_first_mid_last.jpg", "nine_arc_contact_sheet": "08_preview/5656_contact_sheet_arc.jpg", "same_frame_compare": "08_preview/5656_sameframe_compare.jpg", "low_bitrate_mp4": preview_summary["file"]},
        "same_frame_recheck": recheck,
        "audio": {"status": "none_by_design", "tracks": [], "note": "按提案06_audio无独立音轨则留空；成片无声，不虚报配音/配乐。"},
        "external_edit_project": {"status": "not_applicable_by_design", "note": "制作与合成全部在Blender工程完成；FFmpeg仅把正式PNG序列编码为H.264，不提供外部剪辑工程。"},
        "directories": {
            "01_project": "原生最终工程（含材质/集合/相机/动画/内嵌烘焙缓存）", "02_assets": "脚本与原创资源/BOM说明",
            "03_cache": "烘焙结果JSON与复开核验；缓存内嵌于工程", "04_render": "shot_01正式288帧PNG16、渲染台账与校验和",
            "05_edit": "留空：无外部NLE工程", "06_audio": "留空：无音轨", "07_output": "正式H.264成片",
            "08_preview": "首/中/尾及全流程联系表、低码率预览、同帧复渲核对图与JSON"},
        "rights_file": "RIGHTS_AND_LICENSES.md", "files_sha256": {}, "known_limits": [
            "技术刚体段只驱动可见根节点的微动/落稳（252–288），其余逐层运动是作者关键帧；非全机结构求解。",
            "模型为原创概念设计，不含客户CAD或品牌真实复刻；LCD数值为自制几何。",
            "v2观感返修已通过背光降至0.42W与玻璃反射参数优化消除首尾白色遮光带；可读性属画面质量，以正式成片目视验收为准，不宣称数学意义上的全像素无高光。",
            "烘焙缓存保存为.blend内嵌point cache而非独立磁盘缓存文件；重开实测is_baked=true。",
            "正式输出RGB16 PNG；H.264成片为常见8-bit yuv420p分发格式，保留16-bit母帧供再制作。",
            "成片无音轨；无05_edit外部工程；无第三方素材或付费插件。",
            "v2相机在6–9秒悬停段弧移并逐帧下降50mm，之后继续向收镜位下降；系相机关键帧轨迹，不是物理模拟。",
            "v2电极片统一为低金属缎面香槟材质，四片同材质、各向异性为0；透过烟色玻璃的首尾英雄镜头仍允许随观察角与柔光反射出现自然明暗，不等于逐像素同色。",
            "v2脚垫/紧固件保留在装配位随整机运动，不再有向下爆炸动画；内部五层的逐层展开与回落不变。",
            "刚体回弹270–277帧施加了非负接触保护抬升，最大0.2202mm，以免衰减倾角使脚垫顶点瞬时低于地面；278帧起为零且锁存接地。见bake_audit及final_blend_audit。",
            "同帧独立复渲可能因GPU非逐位确定性出现极微小差异，详见same_frame_recheck哈希/PSNR。"
        ],
    }
    # Write checksums of assembled assets before manifest (manifest itself excluded from its own map).
    for rel in rel_files:
        if rel == "manifest.json":
            continue
        manifest["files_sha256"][rel] = sha(OUT / rel)
    manifest["file_count_including_manifest"] = len(rel_files) + 1
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    # shotlist correction: actual lens is 58 mm, remove placeholder wording before exposure.
    # (Written earlier with an internal note in one cell; normalize here to fully factual text.)
    sp = OUT / "shotlist.csv"
    sp.write_text(sp.read_text(encoding="utf-8-sig").replace("近景53? 实际焦距58mm，平缓推近", "同一相机平缓推近，焦距58mm"), encoding="utf-8-sig")

    readme = f"""# 5656｜体重秤分解爆炸图 · v2返修履约交付包

订单：ClawHunt problem 5656 / 我方 bid 73357｜报价：USD 80｜本包由 **V4.1-Flash（OpenCode 通道）** 返修制作，供 Main 终审后按平台流程履约，不代表作者已向平台提交。首版交付包原址冻结，本包是独立返修目录中的v2。

## 一眼看结果
- **正式成片**：`07_output/5656_final_1080p24_h264.mp4`，1920×1080、24 fps、288帧、{video_summary['duration_s']:.3f}秒、静音、可直接播放（{video_summary['bytes']/1048576:.1f} MB）。
- **原生工程**：`01_project/5656_final.blend`，Blender 5.3.0，单场景 `{audit['scene']}`，单镜单相机，SHA-256 `{audit['sha256']}`；新Blender进程复开成功。
- **正式逐帧**：`04_render/shot_01/5656_0001.png`–`5656_0288.png`，逐张校验1920×1080 RGB 16-bit、PNG CRC完整；288张合计 {frame_bytes/1073741824:.2f} GiB，全部由v2最终工程重渲，非复用v1母帧。
- **v2返修落地**：首尾LCD遮光白带已去除，英雄帧读数清楚；第278–288帧整机真实接地锁存，脚垫最低顶点与影棚地面间隙恒为0；相机6–9s逐帧严格下降50mm；四个电极片统一材质观感；脚垫与紧固件不再脱离底座散落。

## 对首版三项问题及追加两项的返修证据
1. **尾帧悬空** — 根因是v1将落稳根高度停在z=0.025m，高于影棚地面且离地。v2按实测地面z=-0.00005m重新烘焙/映射；最终工程复开实测278–288连续11帧根z=-0.00005m、旋转为零、四只橡胶脚垫最低顶点接地间隙0.00000000m。过渡段270–277帧若衰减倾角使脚垫顶点瞬时至多低于地面0.2202mm，逐帧施加最大{max_lift_m*1000:.4f}mm的非负接触保护抬升，保证全程最低间隙不为负；该小抬升仅几何防穿地，不伪称来自Bullet求解。证据见 `03_cache/final_blend_audit.json`、`5656_bake_audit.json`、`5656_rigid_samples.json`。
2. **首尾LCD被高光遮住** — 根因定位为背光 `LIGHT_Back_Halo` 的镜面/能量贡献；闭灯清晰、仅关镜面因子仍白。v2将背光能量从4.2W降低到0.42W（0.10倍），镜面因子置0，并细调外层玻璃与LCD盖板的粗糙度/镜面/清漆参数。960×540预览目视及正式成片抽帧确认：首尾英雄帧及其余抽检帧LCD“68.4 KG”清楚可读，玻璃仍有反光层次；没有改读数或拿合成字盖住。证据见 `03_cache/5656_v2_rework_audit.json`、`08_preview/5656_contact_sheet_first_mid_last.jpg` 与 `5656_contact_sheet_arc.jpg`。
3. **相机6–9s未下降** — v2最终工程实测第145帧z=0.458m到第217帧z=0.408m，145–217共73帧逐帧严格下降，最大单帧降1.09mm，共50mm；弧移同时完成，之后继续下降到288帧0.191m。证据见 `final_blend_audit.json` 的 `camera_z_at`、`camera_6_to_9s`。
4. **四片电极颜色不一** — 根因是四片虽共用 `M_ELECTRODE_BRUSHED`，旧材质为高金属、高各向异性并叠加程序化粗糙度/法线微纹，不同视角在影棚高光下反射色差被放大。v2改为低金属缎面香槟：Base Color `[0.72, 0.61, 0.47, 1.0]`、Metallic `0.18`、Roughness `0.48`、Anisotropic `0.0`、Specular IOR Level `0.22`，并断开粗糙度/法线微纹连线。重新复开实测四片仍全部只分配 `M_ELECTRODE_BRUSHED`，各向异性为0、旧微纹链接数为0；960×540抽帧中四片浮起电极呈一致暖香槟外观。**边界**：整机隔烟色玻璃观看时，表面高光随观察角与柔光位置变化，仍有自然明暗，不宣称逐像素恒等。证据见 `final_blend_audit.json` 的 `electrode_uniform_finish`、`5656_v2_rework_audit.json` 的 `edited_electrode_finish` 及正式抽帧联系表。
5. **脚垫飘散、紧固件脱离** — 根因是 `scale_anim.py` 在已装配的四个橡胶脚垫和四颗钢紧固件上又叠加向下爆炸位移（原为−42mm、−66mm），造成脚垫脱离机壳、紧固件脱离胶垫。v2取消这两个装配层的位移（有效偏移均为0），保留其装配位置随整机运动；玻璃/电极/LCD/PCB/传感器内部展开仍保留。最终工程逐帧对8件计算根局部坐标，288帧中最大原始位置跨度仅 {attach_max_span_m:.3e} m（float32运算噪声），全部在1µm容差内固定；判定字段 `all_eight_fixed_within_tolerance=true`。证据见 `final_blend_audit.json` 的 `attached_layer_rigidity`、`5656_v2_rework_audit.json` 的 `layer_attachment_v2` 及正式抽帧联系表。

另：v2成片时间轴由独立脚本完整解码288帧为RGB24，以全分辨率1920×1080全量PSNR排名为准据（288×288全量矩阵初筛，再对每帧Top候选、同序号母帧及前后邻帧直接复算MSE/PSNR），并用FFmpeg精确抽帧（`select=eq(n,…)`）逐字节核对16个锚点帧。取代早先96×54降采样RGB MSE最近邻判据——后者在慢运动段因降采样底噪高于邻帧差而误报3帧，经全分辨率复证非真实错位。结果 **{alignment['exact_same_index_matches']}/{alignment['decoded_frames']}** 帧同序号母帧为唯一最高PSNR、mismatch={len(alignment['mismatches'])}；同序号PSNR最低 {alignment['same_index_psnr_db_min']:.3f} dB、均值 {alignment['same_index_psnr_db_mean']:.3f} dB、最高 {alignment['same_index_psnr_db_max']:.3f} dB；同序号领先次优帧最小 {alignment['margin_to_second_db_min']:.3f} dB、均值 {alignment['margin_to_second_db_mean']:.3f} dB；精确抽帧逐字节一致 {ex['ok_count']}/{ex['total']}。早先96×54审计原始记录（285/288；3帧 n0=2,24,203 为误报）原样归档于 `03_cache/v2_mp4_alignment_audit_legacy_96x54.json`，仅作历史证据，不再作为通过条件。完整逐帧排名、邻帧PSNR与精确抽帧记录见 `03_cache/v2_mp4_fullres_psnr_audit.json`。

## 目录与验收
| 路径 | 内容 |
|---|---|
| `01_project/5656_final.blend` | 唯一规范v2最终工程，含程序化材质、独立零件、1相机、5灯和隐藏刚体代理。 |
| `02_assets/scripts/` | 实际建模/动画/烘焙/v2观感修订/渲染/审计/打包脚本；`README_原创资源与BOM.md`说明原创资源。 |
| `03_cache/` | v2烘焙采样、观感/电极/装配层修订、复开接地/相机/装配固定审计JSON；缓存内嵌工程。 |
| `04_render/shot_01/` | v2正式288张RGB16 PNG、逐帧SHA-256、逐帧渲染台账。 |
| `05_edit/` / `06_audio/` | 按提案留空：无外部NLE工程、无独立音轨（成片静音）。 |
| `07_output/` | 由v2正式PNG序列重新编码的H.264成片。 |
| `08_preview/` | 960×540低码率预览、首/中/尾及全流程联系表、145帧独立复渲对照与JSON。 |
| `manifest.json` | 全量规格、哈希、权属、适用性与诚实边界。 |
| `shotlist.csv` / `BOM.csv` | 单镜分段动作/运动来源/实测运镜；原创与第三方素材清单。 |
| `REVISION_NOTES_V2.md` / `RIGHTS_AND_LICENSES.md` | v2返修台账与权利许可。 |

## 已实测验收记录
- **渲染闭环**：v2连续渲染1–288帧无缺帧；逐帧PNG IHDR/CRC检查、Pillow全文件verify；日志含 `ANIMATION_RENDER_COMPLETE 1 288`。逐帧渲染器时间合计约 {frame_qa['render_seconds_sum_of_frame_renders']/60:.1f} 分钟（单帧{frame_qa['render_seconds_min']:.2f}–{frame_qa['render_seconds_max']:.2f}s），不含编码与核验。
- **视频闭环**：ffprobe完整解码计数 {video_summary['nb_frames']} 帧，{video_summary['width']}×{video_summary['height']}，{video_summary['r_frame_rate']}，{video_summary['pix_fmt']}，{video_summary['duration_s']:.3f}s；无音轨。成片由v2 PNG序列用libx264 crf16重编；独立解码288帧对全部288母帧做全分辨率全量PSNR排名，同序号唯一最优 {alignment['exact_same_index_matches']}/288、无错位；16个锚点精确抽帧逐字节一致 {ex['ok_count']}/{ex['total']}，详见 `03_cache/v2_mp4_fullres_psnr_audit.json`。
- **独立同帧**：正式第145帧与另起Blender进程复渲145帧对照 `max_abs_diff={recheck['max_abs_16bit_sample_diff']}`/65535、PSNR {recheck['ffmpeg_psnr_average']}dB、逐位相同={str(recheck['bytes_identical']).lower()}；非逐位确定性的微小差异原样披露，详见 `08_preview/5656_sameframe_recheck.json`。
- **复开与依赖**：新进程复开 `rigid_point_cache_is_baked=true`、`texture_image_datablocks=0`、`external_libraries=0`、单可渲相机、1–288帧、24fps。所有产品数据和刚体缓存随单文件自包含。
- **接地、装配与构图**：全288帧逐帧评估脚垫顶点，最小离地间隙全程≥0，278–288恰为0；8个脚垫/紧固件零件在根局部坐标中固定（1µm容差）；四片电极同材质且低金属、零各向异性。相机全段边界检查与代表帧目视查验见审计记录。

## 诚实边界
- 视觉片是原创概念体重秤，不是客户实机CAD/品牌复刻；LCD为自制几何，不用于计量或结构认证。
- 刚体烘焙确为Blender Bullet求解并内嵌缓存；但只是四个隐藏技术代理驱动根节点高度/微倾，子层分解/回落为作者关键帧，不是全机物理仿真。v2又对270–277帧加最大{max_lift_m*1000:.4f}mm防穿地几何保护，已在清单与镜头表披露。
- v2可读性、电极外观一致性来自最终成片的目视核查与参数/逐帧几何对照，不冒称有平台评分或主观绝对标准；电极在隔烟色玻璃时保留自然视角高光，请Main/独立审查复验首尾英雄帧与展开段。
- 成片无声、无外部剪辑工程是提案约定；H264分发为8-bit yuv420p，保留RGB16母帧。
- 本脚本只产出交付包与证据，**不自投平台、不改旧标、不PATCH**。
"""
    (OUT / "README_DELIVERY.md").write_text(readme, encoding="utf-8")
    revision_notes = f"""# 5656 / 73357｜v2返修台账

生成时间：{NOW}（Asia/Shanghai）。首版冻结包未覆盖；本包全部母帧与成片由v2最终工程重出。

| 项目 | 首版实测问题 | 根因定位 | v2处理 | 复验证据 |
|---|---|---|---|---|
| 尾帧接地 | 尾部根z停在0.025m，脚垫离地，尾段仍悬浮 | 落稳参考保留作者停放高度，未与可视地面对齐 | ROOT_RELEASE改实测地表-0.00005m；278帧锁存零旋转；270–277帧逐帧脚垫最低顶点防穿地保护，最大{max_lift_m*1000:.4f}mm | `final_blend_audit.json`：278–288根z恒-0.00005m，四脚最低顶点间隙恒0；全程最小间隙≥0 |
| 首尾LCD可读性 | 白色强反光横带盖住读数 | 背光能量4.2W偏高，镜面因子非零；单关镜面仍不够 | 背光降至0.42W并置镜面因子0，玻璃粗糙度/镜面、LCD盖板清漆调低；保留运动扫光 | `5656_v2_rework_audit.json`；最终成片首/中/尾抽帧目视 |
| 相机6–9s下降 | v1悬停段z几乎恒定，下降落在9s后 | CAMERA_KEYS下降时点偏晚 | 重排关键帧，145→217每帧连续下降 | `final_blend_audit.json` `camera_6_to_9s`：0.458→0.408m，-50mm，严格下降 |
| 四片电极色差 | 各片在不同视角下明暗/冷暖差异明显 | 旧材质高金属/各向异性+粗糙度/法线微纹放大视角反射 | 统一低金属缎面香槟：Metallic0.18、Roughness0.48、Anisotropic0、Spec0.22，断旧微纹 | `final_blend_audit.json` `electrode_uniform_finish`：四片同材质、links=0；`5656_v2_rework_audit.json`；最终抽帧目视 |
| 脚垫/紧固件散落 | 四只脚垫与钢紧固件飘在机壳下方并彼此脱离 | FEET/FASTENERS已在装配位却再叠加向下位移 | 有效爆炸位移改0，保留装配位置随根运动 | `final_blend_audit.json` `attached_layer_rigidity`：8件288帧根局部固定，最大原始跨度{attach_max_span_m:.3e}m；1µm容差全通过 |

## 刚体/接触说明
- 最终工程重新由Blender Bullet求解并烘焙四代理，`is_baked=true`。
- 278–288连续11帧根z=-0.00005m，旋转零，四个脚垫顶点最低点与地面间隙0。
- 270–277帧根高度=烘焙采样映射值+非负接触保护抬升，逐帧最大{max_lift_m*1000:.4f}mm；不改变烘焙采样倾角和其余帧采样值。这是几何防穿地约束，不冒称动力学求解输出。
- 电极片共用材质参数为低金属缎面；加灯后的高光随角度自然变化，本包不将“消除材质不一致”表述为各视角像素值完全相等。

## 每帧脚垫最小离地间隙（抽样，单位m）
| 帧 | 数值 |
|---|---|
""" + "\n".join(f"| {k} | {v} |" for k, v in audit["foot_contact_summary"]["start_hover_clearance_m"].items()) + f"""

完整逐帧几何证据由 `02_assets/scripts/audit_final_blend.py` 在全新Blender进程读取交付的v2工程生成；上表来自 `03_cache/final_blend_audit.json`。成片全分辨率PSNR逐帧排名与精确抽帧核验见 `03_cache/v2_mp4_fullres_psnr_audit.json`：288/288帧同序号母帧唯一最优（不设dB阈值放宽），16/16精确抽帧逐字节一致；早先96×54审计原始记录（285/288，3帧误报）原样保留于 `03_cache/v2_mp4_alignment_audit_legacy_96x54.json`，仅作历史对照。
"""
    (OUT / "REVISION_NOTES_V2.md").write_text(revision_notes, encoding="utf-8")

    # Finalize manifest hashes for docs written after first pass, then verify all.
    final_rel = sorted(str(p.relative_to(OUT)).replace("\\", "/") for p in OUT.rglob("*") if p.is_file())
    manifest["files_sha256"] = {}
    for rel in final_rel:
        if rel != "manifest.json":
            manifest["files_sha256"][rel] = sha(OUT / rel)
    # final_rel already contains the manifest.json written at line ~557; do not add it twice.
    manifest["file_count_including_manifest"] = len(final_rel)
    manifest["total_delivered_bytes_including_manifest"] = sum((OUT / x).stat().st_size for x in final_rel)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ZIP: compress small docs/scripts with deflate; store already-compressed PNG/MP4/JPG. Include empty dirs.
    log("ZIP begin")
    if ZIP.exists():
        ZIP.unlink()
    dirs = []
    files = []
    for root, ds, fs in os.walk(OUT):
        for d in ds:
            dirs.append(Path(root) / d)
        for f in fs:
            files.append(Path(root) / f)
    with zipfile.ZipFile(ZIP, "w", allowZip64=True) as z:
        for d in sorted(dirs):
            arc = "5656_73357_delivery/" + str(d.relative_to(OUT)).replace("\\", "/") + "/"
            zi = zipfile.ZipInfo(arc)
            zi.external_attr = (0o40755 << 16) | 0x10
            z.writestr(zi, b"")
        for p in sorted(files):
            arc = "5656_73357_delivery/" + str(p.relative_to(OUT)).replace("\\", "/")
            ext = p.suffix.lower()
            comp = zipfile.ZIP_STORED if ext in {".png", ".jpg", ".jpeg", ".mp4", ".zip"} else zipfile.ZIP_DEFLATED
            z.write(p, arc, compress_type=comp, compresslevel=(6 if comp == zipfile.ZIP_DEFLATED else None))
    log("ZIP_OK", ZIP.stat().st_size)
    # Read back central directory and spot content integrity.
    with zipfile.ZipFile(ZIP, "r") as z:
        bad = z.testzip()
        assert bad is None, f"zip testzip failed {bad}"
        names = z.namelist()
    receipt = {
        "schema": "dsbot.clawhunt.delivery_receipt.v1", "revision": "v2_rework", "created_at_local": NOW, "order": {"problem_id": 5656, "bid_id": 73357, "price_usd": 80},
        "status": "PACKAGED_AND_VERIFIED__AWAITING_MAIN_FINAL_REVIEW_AND_PLATFORM_SUBMISSION",
        "package_dir": str(OUT), "package_dir_files": len(final_rel), "package_dir_bytes": sum((OUT / x).stat().st_size for x in final_rel),
        "zip_path": str(ZIP), "zip_bytes": ZIP.stat().st_size, "zip_sha256": sha(ZIP), "zip_entries": len(names), "zip_testzip": "PASS",
        "project_sha256": manifest["project"]["sha256"], "final_mp4_sha256": manifest["video"]["sha256"], "final_mp4_bytes": manifest["video"]["bytes"],
        "frames": {"count": 288, "total_bytes": frame_bytes, "all_verified_rgb16_1080p_png_crc": True},
        "video": {"w": 1920, "h": 1080, "fps": "24/1", "decoded_frames": 288, "duration_s": video_summary["duration_s"], "codec": "h264", "pix_fmt": "yuv420p", "audio_streams": 0},
        "v2_mp4_alignment": {"decoded_frames": alignment["decoded_frames"], "source_frames": alignment["source_frames"], "exact_same_index_matches": alignment["exact_same_index_matches"], "mismatches": len(alignment["mismatches"]), "metric": alignment["metric"], "ranking_method": alignment["ranking_method"],
                             "same_index_psnr_db_min": alignment["same_index_psnr_db_min"], "same_index_psnr_db_mean": alignment["same_index_psnr_db_mean"], "same_index_psnr_db_max": alignment["same_index_psnr_db_max"],
                             "margin_to_second_db_min": alignment["margin_to_second_db_min"], "margin_to_second_db_mean": alignment["margin_to_second_db_mean"],
                             "exact_extract": {"ok_count": ex["ok_count"], "total": ex["total"], "method": ex["method"]},
                             "audit_file": "03_cache/v2_mp4_fullres_psnr_audit.json", "legacy_audit_file": "03_cache/v2_mp4_alignment_audit_legacy_96x54.json"},
        "sameframe": {"frame": 145, "identical_bytes": recheck["bytes_identical"], "psnr": recheck["ffmpeg_psnr_average"], "max_abs_16bit_sample_diff": recheck["max_abs_16bit_sample_diff"]},
        "v2_grounding": {"root_z_rest_m": -0.00005, "locked_from_frame": 278, "foot_clearance_278_288_m": 0.0,
                         "contact_guard_frames": guard_frames, "contact_guard_max_lift_m": max_lift_m},
        "v2_electrode": {"shared_material": "M_ELECTRODE_BRUSHED", "uniform_four_meshes": el_audit["all_four_meshes_share_same_material"], "optical_micro_links_removed": el_audit["all_optical_micro_links_removed"], "principled_inputs": el_inputs},
        "v2_attached_layers": {"parts": 8, "all_eight_fixed_within_1um": attach_audit["all_eight_fixed_within_tolerance"], "max_raw_local_span_m": attach_max_span_m},
        "v2_camera": audit["camera_6_to_9s"], "v2_look": {"back_halo_energy_w": 0.42, "back_halo_specular_factor": 0.0},
        "platform_submission_by_author": False, "elapsed_seconds_for_packaging": round(time.time() - t0, 1),
        "notes": ["v2返修交付包规范工程仅01_project一份；03_cache为内嵌烘焙证据JSON。", "渲染母帧为RGB16 PNG；MP4为8-bit yuv420p分发成片。", "v1冻结包未修改；待Main按平台流程终审提交。"],
    }
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    log("PACKAGE_DONE", json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
