# -*- coding: utf-8 -*-
"""通用命令行测试入口。

用法：
    python src/cli.py <音频.wav> [--preset paper] [--payload UESTC23]
                       [--attacks quick|none|paper|supp|all|标签1,标签2]
                       [--save-wm] [--save-report] [--save-attacks] [--save-all]
    python src/cli.py --list-attacks
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import wave
from math import gcd
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT / "output"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from attacks import ATTACKS, PAPER_ATTACKS  # noqa: E402
from audio_watermark import (  # noqa: E402
    AudioWatermarkEmbedder,
    AudioWatermarkExtractor,
    bits_to_text,
    calculate_snr,
    text_to_bits,
    write_audio,
)
from presets import PRESETS, make_preset  # noqa: E402

MIN_FRAMES = 2
QUICK_ATTACKS = ["无攻击", "MP3 128kbps(近似)", "时间缩放 110%"]
INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(value: str, fallback: str = "audio") -> str:
    text = INVALID_FILENAME_CHARS.sub("-", str(value))
    text = text.strip().rstrip(". ")
    return text or fallback


def decode_pcm(raw: bytes, sampwidth: int) -> np.ndarray:
    if sampwidth == 1:
        return (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    if sampwidth == 2:
        return np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if sampwidth == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        return v.astype(np.float64) / float(1 << 23)
    if sampwidth == 4:
        return np.frombuffer(raw, dtype="<i4").astype(np.float64) / float(1 << 31)
    raise ValueError("不支持的位深：%d 字节/样本" % sampwidth)


def read_wav(path: Path):
    try:
        with wave.open(str(path), "rb") as wav:
            nch, sampwidth, sr, nframes = wav.getparams()[:4]
            raw = wav.readframes(nframes)
    except (wave.Error, OSError) as exc:
        raise ValueError("无法读取 WAV（%s）；请使用 PCM WAV。" % exc) from exc
    x = decode_pcm(raw, sampwidth)
    if nch > 1:
        x = x.reshape(-1, nch).mean(axis=1)
    return np.ascontiguousarray(x, dtype=np.float64), int(sr), int(nch)


def resample_to_target(x: np.ndarray, sr: int, target_sr: int):
    if sr == target_sr:
        return x, False
    try:
        from scipy.signal import resample_poly
    except ImportError as exc:
        raise ValueError("重采样需要 scipy，请先安装 src/requirements.txt。") from exc
    g = gcd(int(sr), int(target_sr))
    y = resample_poly(x, target_sr // g, int(sr) // g)
    return np.ascontiguousarray(y, dtype=np.float64), True


def combined_attacks():
    seen = set()
    out = []
    for label, fn in PAPER_ATTACKS + ATTACKS:
        if label not in seen:
            seen.add(label)
            out.append((label, fn))
    return out


def attack_maps():
    paper = dict(PAPER_ATTACKS)
    everything = dict(combined_attacks())
    everything.update(paper)
    everything.update(dict(ATTACKS))
    return paper, dict(ATTACKS), everything


def select_attacks(spec: str):
    paper_map, supp_map, all_map = attack_maps()
    key = spec.strip().lower()
    if key in ("none", "off", "0"):
        return []
    if key in ("quick", "default"):
        return [(label, all_map[label]) for label in QUICK_ATTACKS]
    if key == "paper":
        return list(PAPER_ATTACKS)
    if key in ("supp", "supplement", "supplementary"):
        return list(ATTACKS)
    if key == "all":
        return combined_attacks()

    raw_labels = [part.strip() for part in spec.replace("，", ",").split(",")]
    chosen = []
    seen = set()
    for label in raw_labels:
        if not label or label in seen:
            continue
        seen.add(label)
        if label in all_map:
            chosen.append((label, all_map[label]))
        elif label in paper_map:
            chosen.append((label, paper_map[label]))
        elif label in supp_map:
            chosen.append((label, supp_map[label]))
        else:
            raise ValueError("未知攻击：%s" % label)
    return chosen


def print_attack_list():
    paper_map, supp_map, all_map = attack_maps()
    print("quick（默认）：")
    for label in QUICK_ATTACKS:
        print("  %s" % label)
    print("\npaper（%d 项论文口径）：" % len(PAPER_ATTACKS))
    for label, _ in PAPER_ATTACKS:
        print("  %s" % label)
    print("\nsupp（%d 项补充攻击）：" % len(ATTACKS))
    for label, _ in ATTACKS:
        print("  %s" % label)
    print("\nall（去重后 %d 项）：" % len(all_map))
    for label, _ in combined_attacks():
        print("  %s" % label)


def make_run_dir(stem: str, preset: str):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = "%s_%s_%s" % (stamp, safe_name(stem), safe_name(preset, "preset"))
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    candidate = OUTPUT_ROOT / base
    suffix = 2
    while candidate.exists():
        candidate = OUTPUT_ROOT / ("%s_%d" % (base, suffix))
        suffix += 1
    candidate.mkdir(parents=True)
    return candidate, stamp


def rel_to_root(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def md_escape(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def build_report(info: dict, det: dict, attack_rows, passed: int, mean_ber, wm_rel, attack_dir_rel):
    lines = [
        "# 音频水印测试报告",
        "",
        "- 测试时间：%s" % info["time"],
        "- 原音频：`%s`" % info["source"],
        "- 输入：%.2f s / %d Hz / %s%s"
        % (info["duration"], info["input_sr"], "多声道" if info["channels"] > 1 else "单声道",
           "（已重采样至 44.1 kHz）" if info["resampled"] else ""),
        "- 预设：`%s`" % info["preset"],
        "- 帧数：%d" % info["frames"],
        "- 载荷：`%s`（%d bit）" % (info["payload"].replace("`", "'"), info["msg_len"]),
        "- 水印音频：%s" % ("`%s`" % wm_rel if wm_rel else "未保存"),
        "",
        "## 嵌入与盲检测",
        "",
        "| 项目 | 结果 |",
        "|---|---|",
        "| 嵌入 SNR | %.2f dB |" % info["snr"],
        "| 嵌入耗时 | %.2f s |" % info["embed_time"],
        "| 同步检出率 P | %.2f |" % det["detection"],
        "| BER | %.4f |" % det["ber"],
        "| 起点 | %d |" % det["start"],
        "| 有效帧数 | %d |" % det["n_frames"],
        "| 解出文本 | `%s` |" % det["text"].replace("`", "'"),
        "| 检测耗时 | %.2f s |" % info["detect_time"],
        "",
        "## 攻击结果",
        "",
    ]
    if not attack_rows:
        lines.append("未运行攻击（`--attacks none`）。")
        return "\n".join(lines) + "\n"

    lines.extend([
        "| 攻击 | P | BER | 起点 | 帧数 | 耗时(s) | 攻击音频 |",
        "|---|---|---|---|---|---|---|",
    ])
    for row in attack_rows:
        if row["ok"]:
            attack_file = "`%s`" % row["file"] if row.get("file") else "-"
            lines.append(
                "| %s | %.2f | %.4f | %d | %d | %.2f | %s |"
                % (md_escape(row["label"]), row["P"], row["ber"], row["start"],
                   row["frames"], row["time"], attack_file)
            )
        else:
            lines.append(
                "| %s | - | - | - | - | %.2f | ERROR: %s |"
                % (md_escape(row["label"]), row["time"], md_escape(row["error"]))
            )
    lines.extend([
        "",
        "- 攻击音频目录：%s" % ("`%s`" % attack_dir_rel if attack_dir_rel else "未保存"),
        "- 完全通过：%d/%d" % (passed, len(attack_rows)),
        "- 平均 BER：%s" % ("%.4f" % mean_ber if mean_ber is not None else "-"),
        "",
    ])
    return "\n".join(lines)


def run_test(args):
    path = Path(args.audio)
    if not path.is_file():
        raise ValueError("音频文件不存在：%s" % path)
    if args.preset not in PRESETS:
        raise ValueError("未知预设：%s" % args.preset)
    if args.save_all:
        args.save_wm = True
        args.save_report = True
        args.save_attacks = True

    p = make_preset(args.preset)
    x, input_sr, nch = read_wav(path)
    x, resampled = resample_to_target(x, input_sr, p.sr)
    if x.size < int(p.frame_seconds * MIN_FRAMES * p.sr):
        raise ValueError("音频太短：至少需要 %.1f s（%d 帧 × %.1f s）"
                         % (p.frame_seconds * MIN_FRAMES, MIN_FRAMES, p.frame_seconds))
    frames = int(x.size // p.frame_len)
    msg_bits = text_to_bits(args.payload, p.msg_len)
    attack_items = select_attacks(args.attacks)

    print("文件: %s" % path)
    print("输入: %.2f s | %d Hz | %s%s"
          % (x.size / p.sr, input_sr, "多声道" if nch > 1 else "单声道",
             " -> 已重采样到 %.1f kHz" % (p.sr / 1000.0) if resampled else ""))
    print("预设: %s | 帧数: %d | 载荷: %r (%d bit)"
          % (args.preset, frames, args.payload, p.msg_len))

    t0 = time.time()
    embedder = AudioWatermarkEmbedder(p)
    wm = embedder.embed(x, msg_bits)
    embed_time = time.time() - t0
    snr = calculate_snr(x, wm)
    print("嵌入: SNR %.2f dB | 耗时 %.2fs" % (snr, embed_time))

    wants_output = args.save_wm or args.save_report or args.save_attacks
    run_dir = None
    wm_rel = None
    attack_dir_rel = None
    if wants_output:
        run_dir, _ = make_run_dir(path.stem, args.preset)
        print("输出目录: %s" % rel_to_root(run_dir))
        if args.save_wm:
            wm_name = "%s_wm.wav" % path.stem
            write_audio(str(run_dir / wm_name), wm, p.sr)
            wm_rel = rel_to_root(run_dir / wm_name)
            print("水印音频: %s" % wm_rel)

    extractor = AudioWatermarkExtractor(p)
    t0 = time.time()
    det = extractor.extract(wm, msg_bits, vote=True)
    detect_time = time.time() - t0
    print("检测: P=%.2f | BER=%.4f | 起点=%d | 帧数=%d | 解出=%r | 耗时 %.2fs"
          % (det["detection"], det["ber"], det["start"], det["n_frames"],
             bits_to_text(det["bits"]), detect_time))

    attack_rows = []
    passed = 0
    bers = []
    if attack_items:
        print("攻击（%d 项）:" % len(attack_items))
        attack_dir = None
        if run_dir is not None and args.save_attacks:
            attack_dir = run_dir / "attack"
            attack_dir.mkdir(parents=True, exist_ok=True)
            attack_dir_rel = rel_to_root(attack_dir)
        for label, attack_fn in attack_items:
            t0 = time.time()
            try:
                attacked = attack_fn(wm, p.sr)
                result = extractor.extract(attacked, msg_bits, vote=True)
                elapsed = time.time() - t0
                file_rel = None
                if attack_dir is not None:
                    attack_name = "%s_%s.wav" % (path.stem, safe_name(label, "attack"))
                    write_audio(str(attack_dir / attack_name), attacked, p.sr)
                    file_rel = rel_to_root(attack_dir / attack_name)
                ber = result["ber"]
                bers.append(ber)
                if ber == 0.0:
                    passed += 1
                attack_rows.append({
                    "ok": True,
                    "label": label,
                    "P": result["detection"],
                    "ber": ber,
                    "start": result["start"],
                    "frames": result["n_frames"],
                    "time": elapsed,
                    "file": file_rel,
                })
                print("  %-22s P=%.2f  BER=%.4f  起点=%d  帧数=%d  (%.2fs)"
                      % (label, result["detection"], ber, result["start"],
                         result["n_frames"], elapsed))
            except Exception as exc:  # noqa: BLE001
                elapsed = time.time() - t0
                attack_rows.append({
                    "ok": False,
                    "label": label,
                    "time": elapsed,
                    "error": "%s: %s" % (type(exc).__name__, exc),
                })
                print("  %-22s ERROR: %s: %s" % (label, type(exc).__name__, exc))
        if bers:
            print("攻击汇总: 完全通过 %d/%d | 平均 BER %.4f"
                  % (passed, len(bers), sum(bers) / len(bers)))
    else:
        print("攻击: 已跳过（--attacks none）")

    if args.save_report and run_dir is not None:
        mean_ber = sum(bers) / len(bers) if bers else None
        info = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": rel_to_root(path.resolve()),
            "duration": x.size / p.sr,
            "input_sr": input_sr,
            "channels": nch,
            "resampled": resampled,
            "preset": args.preset,
            "frames": frames,
            "payload": args.payload,
            "msg_len": p.msg_len,
            "snr": snr,
            "embed_time": embed_time,
            "detect_time": detect_time,
        }
        det_info = {
            "detection": det["detection"],
            "ber": det["ber"],
            "start": det["start"],
            "n_frames": det["n_frames"],
            "text": bits_to_text(det["bits"]),
        }
        report_text = build_report(info, det_info, attack_rows, passed, mean_ber,
                                   wm_rel, attack_dir_rel)
        report_path = run_dir / "result.md"
        report_path.write_text(report_text, encoding="utf-8")
        print("报告: %s" % rel_to_root(report_path))


def build_parser():
    parser = argparse.ArgumentParser(
        description="音频水印通用命令行测试入口（PCM WAV，至少 8 秒）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python src/cli.py test_audio/harmonic_12s.wav\n"
            "  python src/cli.py test_audio/harmonic_1min.wav --preset best --attacks all --save-all\n"
            "  python src/cli.py test_audio/harmonic_12s.wav --save-report\n"
            "  python src/cli.py test_audio/harmonic_12s.wav --attacks \"无攻击,音高缩放 80%\"\n"
            "  python src/cli.py --list-attacks\n"
        ),
    )
    parser.add_argument("audio", nargs="?", help="待测试的 PCM WAV 文件")
    parser.add_argument("--preset", default="paper", choices=list(PRESETS),
                        help="参数预设，默认 paper")
    parser.add_argument("--payload", default="UESTC23",
                        help="嵌入的版权文本，默认 UESTC23")
    parser.add_argument("--attacks", default="quick",
                        help="quick/none/paper/supp/all，或逗号分隔的攻击标签；默认 quick")
    parser.add_argument("--save-wm", action="store_true", help="保存水印音频")
    parser.add_argument("--save-report", action="store_true", help="保存 result.md")
    parser.add_argument("--save-attacks", action="store_true", help="保存每项攻击音频")
    parser.add_argument("--save-all", action="store_true",
                        help="同时保存水印音频、result.md 和攻击音频")
    parser.add_argument("--list-attacks", action="store_true", help="列出可用攻击标签")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.list_attacks:
        print_attack_list()
        return
    if not args.audio:
        parser.error("需要提供音频文件，或使用 --list-attacks")
    try:
        run_test(args)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
