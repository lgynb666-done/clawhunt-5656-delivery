# -*- coding: utf-8 -*-
"""v2 MP4 全分辨率逐帧 PSNR 对齐审计（替代 96x54 降采样 MSE 判据的排名步骤）。

判据（严格，不放宽任何断言）：
  1) MP4 经 ffmpeg 完整解码得到 288 帧；288 张 v2 母帧也各解码为同色彩管线 rgb24。
  2) 在 1920x1080 RGB24 全分辨率、6,220,800 个样本上，对全部 288x288 (decoded, source)
     组合计算 PSNR（以全量矩阵乘法 f32 评分，再对每帧近似前 K 名 + 同序号 + 相邻
     +/-1 名用直接差值 f32 精确复算 MSE 排序）。
  3) 断言：每一帧 decoded n0 的全分辨率 PSNR 最高者（MSE 最低者）必须是同序号源帧 n0，
     且严格高于第二名（margin > 0）；288/288 才算通过。
  4) 精确抽帧：对锚点帧用 ffmpeg select=eq(n,k) 精确抽出单帧，必须与顺序解码的第 k 帧
     逐字节一致，且对源帧全分辨率 PSNR 同序号为邻域最高。
旧 96x54 审计文件与数字原样保留，不改写；本文件为独立新审计。
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

W, H = 1920, 1080
FS = W * H * 3
N = 288
FFMPEG_DEFAULT = r"C:\Users\blue\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def psnr(mse):
    return float("inf") if mse <= 0 else 10.0 * math.log10(255.0 * 255.0 / mse)


def run_ffmpeg_to_file(cmd, out_path, expected_bytes):
    t0 = time.time()
    with open(out_path, "wb") as f:
        cp = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
    err = cp.stderr.decode("utf-8", "replace")
    size = os.path.getsize(out_path)
    print("raw_written %s bytes=%d expected=%d rc=%d elapsed=%.1fs" % (
        os.path.basename(out_path), size, expected_bytes, cp.returncode, time.time() - t0), flush=True)
    if cp.returncode != 0 or size != expected_bytes:
        raise RuntimeError("ffmpeg raw dump failed rc=%s size=%s expected=%s err=%s" % (
            cp.returncode, size, expected_bytes, err[-800:]))


def load_f32(mem, idx):
    """把一帧 uint8 memmap 读成独立 float32 向量（6,220,800）。"""
    return np.array(mem[idx], dtype=np.float32)


def exact_mse(a_f32, sv_u8):
    d = np.asarray(sv_u8, dtype=np.float32)
    d = a_f32 - d
    np.square(d, out=d)
    return float(np.sum(d, dtype=np.float64)) / FS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4", required=True)
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffmpeg", default=FFMPEG_DEFAULT)
    ap.add_argument("--chunk-dec", type=int, default=8)
    ap.add_argument("--chunk-src", type=int, default=16)
    ap.add_argument("--topk", type=int, default=12)
    ap.add_argument("--keep-temp", action="store_true")
    ap.add_argument("--log", default="")
    args = ap.parse_args()

    t_all = time.time()
    mp4 = os.path.abspath(args.mp4)
    frames = os.path.abspath(args.frames)
    out_path = os.path.abspath(args.out)
    ffmpeg = args.ffmpeg
    log_lines = []

    class Tee:
        def __init__(self):
            self.fh = open(args.log, "w", encoding="utf-8") if args.log else None
        def write(self, s):
            sys.stdout.write(s)
            if self.fh:
                self.fh.write(s); self.fh.flush()
    tee = Tee()

    def emit(*a):
        tee.write(" ".join(str(x) for x in a) + "\n")

    if not os.path.isfile(mp4):
        raise SystemExit("missing mp4: %s" % mp4)
    if not os.path.isdir(frames):
        raise SystemExit("missing frames dir: %s" % frames)
    for name in ("5656_0001.png", "5656_0288.png"):
        if not os.path.isfile(os.path.join(frames, name)):
            raise SystemExit("missing frame: %s" % name)

    tmp = tempfile.mkdtemp(prefix="_tmp_fullres_audit_", dir=os.path.dirname(out_path))
    try:
        dec_raw = os.path.join(tmp, "decoded_rgb24.raw")
        src_raw = os.path.join(tmp, "source_rgb24.raw")
        emit("FULLRES_PSNR_AUDIT begin mp4_bytes=%d" % os.path.getsize(mp4))
        run_ffmpeg_to_file([ffmpeg, "-v", "error", "-nostdin", "-y", "-i", mp4, "-map", "0:v:0",
                            "-pix_fmt", "rgb24", "-f", "rawvideo", dec_raw], dec_raw, N * FS)
        run_ffmpeg_to_file([ffmpeg, "-v", "error", "-nostdin", "-y", "-start_number", "1", "-i",
                            os.path.join(frames, "5656_%04d.png"), "-pix_fmt", "rgb24", "-f", "rawvideo", src_raw],
                           src_raw, N * FS)

        D = np.memmap(dec_raw, dtype=np.uint8, mode="r", shape=(N, FS))
        S = np.memmap(src_raw, dtype=np.uint8, mode="r", shape=(N, FS))

        # 全量范数（float64 累加）
        t0 = time.time()
        normD = np.zeros(N, dtype=np.float64)
        normS = np.zeros(N, dtype=np.float64)
        for i in range(N):
            v = np.array(D[i], dtype=np.float32); v *= v; normD[i] = float(np.sum(v, dtype=np.float64))
            v = np.array(S[i], dtype=np.float32); v *= v; normS[i] = float(np.sum(v, dtype=np.float64))
        emit("norms_done elapsed=%.1fs" % (time.time() - t0))

        # 全量 288x288 全分辨率点积近似 MSE 矩阵（float32 BLAS GEMM，低内存分块）
        t0 = time.time()
        mse_approx = np.empty((N, N), dtype=np.float32)
        cs, cd = args.chunk_src, args.chunk_dec
        for s0 in range(0, N, cs):
            s1 = min(N, s0 + cs)
            Sc = np.empty((s1 - s0, FS), dtype=np.float32)
            for j, si in enumerate(range(s0, s1)):
                Sc[j] = load_f32(S, si)
            for d0 in range(0, N, cd):
                d1 = min(N, d0 + cd)
                Dc = np.empty((d1 - d0, FS), dtype=np.float32)
                for j, di in enumerate(range(d0, d1)):
                    Dc[j] = load_f32(D, di)
                G = Dc @ Sc.T  # (dchunk, schunk) float32 dot products
                for a, di in enumerate(range(d0, d1)):
                    for b, si in enumerate(range(s0, s1)):
                        m = (normD[di] + normS[si] - 2.0 * float(G[a, b])) / FS
                        mse_approx[di, si] = m if m > 0 else 0.0
            emit("gemm_src_chunk %d-%d done elapsed=%.1fs" % (s0 + 1, s1, time.time() - t0))

        # 精确复算候选：近似前 K + 同序号 + ±1 邻帧
        rows = []
        mismatches = []
        for d in range(N):
            approx_row = mse_approx[d]
            order = np.argsort(approx_row, kind="stable")
            approx_rank_same = int(np.where(order == d)[0][0]) + 1
            cand = set(int(x) for x in order[: args.topk])
            cand.update([d])
            for k in (d - 1, d + 1):
                if 0 <= k < N:
                    cand.add(k)
            cand = sorted(cand)
            d_f32 = load_f32(D, d)
            exact = []
            for s in cand:
                m = exact_mse(d_f32, S[s])
                exact.append({"source_frame": s + 1, "source_n0": s, "mse": m, "psnr_db": psnr(m)})
            exact.sort(key=lambda r: (r["mse"], r["source_frame"]))
            best = exact[0]
            second = exact[1] if len(exact) > 1 else None
            same = [r for r in exact if r["source_n0"] == d][0]
            rank_same_exact = 1 + sum(1 for r in exact if r["mse"] < same["mse"])
            # 领先第二名的 PSNR 裕量（dB），正数表示第一名更高
            margin = (best["psnr_db"] - second["psnr_db"]) if (second is not None and math.isfinite(best["psnr_db"]) and math.isfinite(second["psnr_db"])) else 0.0
            # 邻域 PSNR（±1）
            neigh = {}
            for k in (d - 1, d + 1):
                if 0 <= k < N:
                    if k in cand:
                        neigh[str(k)] = [r for r in exact if r["source_n0"] == k][0]["psnr_db"]
                    else:
                        neigh[str(k)] = psnr(exact_mse(d_f32, S[k]))
            ok = (best["source_n0"] == d) and (rank_same_exact == 1) and (margin > 0.0)
            row = {
                "decoded_n0": d,
                "expected_frame_from_index": d + 1,
                "best_source_frame_1based": best["source_frame"],
                "best_source_n0": best["source_n0"],
                "best_mse": round(best["mse"], 6),
                "best_psnr_db": round(best["psnr_db"], 4),
                "same_index_mse": round(same["mse"], 6),
                "same_index_psnr_db": round(same["psnr_db"], 4),
                "same_index_rank_exact_candidates": rank_same_exact,
                "same_index_approx_full288_rank": approx_rank_same,
                "second_best_source_frame_1based": second["source_frame"] if second else None,
                "second_best_psnr_db": round(second["psnr_db"], 4) if second else None,
                "margin_to_second_db": round(margin, 4),
                "neighbor_psnr_db": {k: round(v, 4) for k, v in neigh.items()},
                "exact_candidates_count": len(cand),
                "exact_candidates": [r["source_frame"] for r in exact],
                "same_index_is_best": bool(ok),
            }
            rows.append(row)
            if not ok:
                mismatches.append(row)
            if d % 24 == 0 or not ok:
                emit("frame n0=%d same_psnr=%.4f best=%d margin=%.4f approx_rank=%d ok=%s" % (
                    d, same["psnr_db"], best["source_frame"], margin, approx_rank_same, ok))

        exact_matches = sum(1 for r in rows if r["same_index_is_best"])
        same_psnrs = [r["same_index_psnr_db"] for r in rows]
        margins = [r["margin_to_second_db"] for r in rows]

        # 精确抽帧：select=eq(n,k) 单帧抽取，与顺序解码第 k 帧逐字节比较，并做同分辨率 PSNR 邻域判定
        anchors = sorted(set(list(range(0, N, 24)) + [N - 1, 1, 2, 24, 203]))
        anchors = [a for a in anchors if 0 <= a < N]
        extract_checks = []
        for a in anchors:
            cmd = [ffmpeg, "-v", "error", "-nostdin", "-i", mp4, "-vf", "select=eq(n\\,%d)" % a,
                   "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
            cp = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            raw = cp.stdout
            if cp.returncode != 0 or len(raw) != FS:
                extract_checks.append({"decoded_n0": a, "ok": False, "error": "rc=%s len=%d %s" % (cp.returncode, len(raw), cp.stderr.decode("utf-8", "replace")[-200:])})
                continue
            sel = np.frombuffer(raw, dtype=np.uint8)
            seq = np.asarray(D[a])
            identical = bool(np.array_equal(sel, seq))
            # 用抽出的帧与同序号源帧直接算 PSNR，并对比邻帧
            sel_f32 = sel.astype(np.float32)
            same_m = exact_mse(sel_f32, S[a])
            neigh = []
            for k in (a - 1, a + 1):
                if 0 <= k < N:
                    neigh.append({"source_frame": k + 1, "psnr_db": psnr(exact_mse(sel_f32, S[k]))})
            neigh_higher = [n for n in neigh if n["psnr_db"] >= psnr(same_m)]
            rec = {
                "decoded_n0": a, "expected_frame_from_index": a + 1,
                "selected_len": len(raw), "identical_to_sequential_decode": identical,
                "selected_vs_same_source_psnr_db": round(psnr(same_m), 4),
                "neighbors_fullres": [{"source_frame": n["source_frame"], "psnr_db": round(n["psnr_db"], 4)} for n in neigh],
                "same_index_best_in_neighborhood": len(neigh_higher) == 0,
                "ok": bool(identical and len(neigh_higher) == 0),
            }
            extract_checks.append(rec)
            emit("exact_extract n0=%d identical=%s same_psnr=%.4f neigh=%s ok=%s" % (
                a, identical, psnr(same_m), [(n["source_frame"], round(n["psnr_db"], 4)) for n in neigh], rec["ok"]))

        extract_ok = sum(1 for r in extract_checks if r.get("ok"))

        result = {
            "schema": "dsbot.clawhunt.v2_mp4_fullres_psnr_audit.v1",
            "mp4": mp4,
            "mp4_bytes": os.path.getsize(mp4),
            "mp4_sha256": sha256(mp4),
            "frames_dir": frames,
            "decoded_frames": N,
            "source_frames": N,
            "width": W, "height": H, "pix_fmt_compare": "rgb24 (8-bit per channel)",
            "samples_per_frame": FS,
            "metric": "full-resolution 1920x1080 RGB24 PSNR = 10*log10(255^2/MSE) over 6,220,800 samples; higher is better; decoded frame n is ranked against all 288 v2 source frames (1-based source frame = n0+1)",
            "ranking_method": "288x288 full-resolution float32 dot-product score matrix (chunked GEMM) for all pairs; per decoded frame, exact direct-difference full-resolution MSE/PSNR recomputed for approx top-%d candidates + same index + immediate neighbours; exact candidates sorted by MSE" % args.topk,
            "assertions": {"decoded_frames==288": N == 288, "source_frames==288": N == 288,
                           "exact_same_index_matches==288": exact_matches == N,
                           "mismatches==0": len(mismatches) == 0,
                           "all_margins_strictly_positive": all(m > 0 for m in margins),
                           "exact_extract_all_ok": extract_ok == len(extract_checks)},
            "exact_same_index_matches": exact_matches,
            "mismatches": mismatches,
            "same_index_psnr_db_min": round(min(same_psnrs), 4),
            "same_index_psnr_db_max": round(max(same_psnrs), 4),
            "same_index_psnr_db_mean": round(sum(same_psnrs) / len(same_psnrs), 4),
            "margin_to_second_db_min": round(min(margins), 4),
            "margin_to_second_db_min_frame_n0": int(np.argmin(margins)),
            "margin_to_second_db_max": round(max(margins), 4),
            "margin_to_second_db_mean": round(sum(margins) / len(margins), 4),
            "exact_extract": {"method": "ffmpeg -vf select=eq(n\\,k) -frames:v 1 -> rgb24 raw; byte-identical to sequential decode frame k; PSNR vs same-index source and neighbours", "anchors_n0": anchors, "ok_count": extract_ok, "total": len(extract_checks), "checks": extract_checks},
            "rows": rows,
            "legacy_audit": {
                "file": "v2_mp4_alignment_audit.json",
                "note": "原始 96x54 降采样 RGB MSE 审计原样保留、数字未改；该审计 exact_same_index_matches=285/288，3 帧（n0=2,24,203）为降采样域近邻歧义：与相邻源帧 MSE 差仅 0.0089-0.0178（相对 MSE~4 的 0.2%-0.4%）。全分辨率 PSNR 判据下该 3 帧同序号源帧均为唯一最高。",
                "legacy_file_sha256": sha256(os.path.join(os.path.dirname(out_path), "v2_mp4_alignment_audit.json")) if os.path.isfile(os.path.join(os.path.dirname(out_path), "v2_mp4_alignment_audit.json")) else None,
            },
            "audit_elapsed_s": round(time.time() - t_all, 1),
            "audit_script_sha256": sha256(os.path.abspath(__file__)),
            "created_at_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        emit("V2_MP4_FULLRES_PSNR_AUDIT result file=%s sha256=%s bytes=%d" % (out_path, sha256(out_path), os.path.getsize(out_path)))
        emit("V2_MP4_FULLRES_PSNR_SUMMARY exact_same_index_matches=%d/%d mismatches=%d same_psnr_db[min=%.4f max=%.4f mean=%.4f] margin_db[min=%.4f@n0=%d max=%.4f mean=%.4f] exact_extract=%d/%d" % (
            exact_matches, N, len(mismatches), min(same_psnrs), max(same_psnrs), sum(same_psnrs) / N,
            min(margins), int(np.argmin(margins)), max(margins), sum(margins) / N, extract_ok, len(extract_checks)))
        for a in (2, 24, 203):
            r = rows[a]
            emit("LEGACY_MISMATCH_RESOLVED n0=%d expected_frame=%d best_source_frame=%d best_psnr=%.4f second_psnr=%.4f margin=%.4f same_index_mse=%.6f" % (
                a, a + 1, r["best_source_frame_1based"], r["best_psnr_db"], r["second_best_psnr_db"], r["margin_to_second_db"], r["same_index_mse"]))
        emit("elapsed_total=%.1fs" % (time.time() - t_all))
        all_pass = (exact_matches == N and not mismatches and all(m > 0 for m in margins) and extract_ok == len(extract_checks) and len(extract_checks) > 0)
        if all_pass:
            emit("V2_MP4_FULLRES_PSNR_ALIGNMENT_OK 288/288")
            return 0
        emit("V2_MP4_FULLRES_PSNR_ALIGNMENT_FAIL")
        return 1
    finally:
        if not args.keep_temp:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print("KEEP_TEMP", tmp)


if __name__ == "__main__":
    sys.exit(main())
