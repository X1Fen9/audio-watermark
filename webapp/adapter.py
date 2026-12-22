# -*- coding: utf-8 -*-
"""前端与算法之间的唯一适配层。

设计原则：webapp/ 之外的代码一行都不改，也不 import src 里的具体实现细节。
你清理 src/ 时只要保证下面这几个符号还在，前端就不会坏：
    audio_watermark: WatermarkParams / AudioWatermarkEmbedder /
                              AudioWatermarkExtractor / text_to_bits / bits_to_text /
                              calculate_snr
    presets:         make_preset / PRESETS
    attacks:         PAPER_ATTACKS / ATTACKS  （形如 [(标签, f(x, sr) -> x)]）
接口一旦改名，只需要改本文件顶部这几行 import。
"""
from __future__ import annotations

import io
import os
import sys
import wave
import math
from math import gcd

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

TARGET_SR = 44100          # 算法内部按 44.1 kHz 设计（帧长、同步码位数都绑在采样率上）
MIN_FRAMES = 2             # 至少两帧才有帧间投票

# ---------------------------------------------------------------- 算法侧 import
_IMPORT_ERROR = None
try:
    from audio_watermark import (            # noqa: E402
        WatermarkParams, AudioWatermarkEmbedder, AudioWatermarkExtractor,
        text_to_bits, bits_to_text, calculate_snr,
    )
    from presets import make_preset, PRESETS       # noqa: E402
    import attacks as attacks_mod             # noqa: E402
except Exception as exc:                                    # pragma: no cover
    _IMPORT_ERROR = "%s: %s" % (type(exc).__name__, exc)
    WatermarkParams = object                              # type: ignore
    AudioWatermarkEmbedder = AudioWatermarkExtractor = object  # type: ignore


def import_status():
    return {"ok": _IMPORT_ERROR is None, "error": _IMPORT_ERROR, "src": SRC}


# ---------------------------------------------------------------- 音频读写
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


def read_wav_bytes(data: bytes):
    """把上传的 WAV 解成 (mono float64, 原始采样率)。只支持 WAV，前端会拦其它格式。"""
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            nch, sampwidth, sr, n = w.getparams()[:4]
            raw = w.readframes(n)
    except wave.Error as exc:
        raise ValueError("无法读取 WAV（%s）。请上传 PCM WAV，或先用 ffmpeg 转成 wav。" % exc)
    x = decode_pcm(raw, sampwidth)
    if nch > 1:
        x = x.reshape(-1, nch).mean(axis=1)
    return np.ascontiguousarray(x, dtype=np.float64), int(sr)


def to_target_sr(x: np.ndarray, sr: int):
    """统一重采样到 44.1 kHz；算法里的帧长、同步码位数都按这个采样率算。"""
    if sr == TARGET_SR:
        return x, TARGET_SR, False
    from scipy.signal import resample_poly
    g = gcd(int(sr), TARGET_SR)
    y = resample_poly(x, TARGET_SR // g, int(sr) // g)
    return np.ascontiguousarray(y, dtype=np.float64), TARGET_SR, True


def wav_bytes(x: np.ndarray, sr: int = TARGET_SR) -> bytes:
    buf = io.BytesIO()
    pcm = np.round(np.clip(np.asarray(x, dtype=np.float64), -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


# ---------------------------------------------------------------- 参数与能力
def params_for(preset: str = "paper"):
    """取一档预设；未知名字回落到 paper，不让前端因为 typo 崩掉。"""
    name = (preset or "paper").strip().lower()
    if name not in PRESETS:
        name = "paper"
    return make_preset(name), name


def describe_params(p) -> dict:
    sync_code_len = int(getattr(p, "sync_code_len", 0) or p.sync_len)
    return {
        "preset": None,
        "sr": int(p.sr),
        "frame_seconds": float(p.frame_seconds),
        "sync_len": int(p.sync_len),
        "sync_code_len": sync_code_len,
        "msg_len": int(p.msg_len),
        "bits_per_frame": int(p.bits_per_frame),
        "capacity_bps": round(float(p.bits_per_frame) / float(p.frame_seconds), 2),
        "min_seconds": round(float(p.frame_seconds) * MIN_FRAMES, 2),
        "msg_margin": float(getattr(p, "msg_margin", 0.0)),
        "sync_lambda1": float(getattr(p, "sync_lambda1", 0.94)),
    }


# ---------------------------------------------------------------- 攻击表
def attack_table(kind: str = "paper"):
    """返回 [(id, 中文标签)]，id 就是前端勾选时传回来的键。"""
    table = getattr(attacks_mod, "PAPER_ATTACKS" if kind == "paper" else "ATTACKS", None)
    if not table:
        table = getattr(attacks_mod, "ATTACKS", []) or []
    return [(str(label), str(label)) for label, _ in table]


def _attack_fn(label: str, kind: str = "paper"):
    table = getattr(attacks_mod, "PAPER_ATTACKS" if kind == "paper" else "ATTACKS", None) or \
        getattr(attacks_mod, "ATTACKS", []) or []
    for name, fn in table:
        if str(name) == label:
            return fn
    raise KeyError("未知攻击：%s" % label)


# ---------------------------------------------------------------- 主流程
def _check_length(x: np.ndarray, p):
    min_len = int(float(p.frame_seconds) * MIN_FRAMES * p.sr)
    if x.size < min_len:
        raise ValueError(
            "音频太短：%.2f s，至少需要 %.1f s（%d 帧 × %.1f s，帧间投票才有效）"
            % (x.size / float(p.sr), MIN_FRAMES * float(p.frame_seconds),
               MIN_FRAMES, float(p.frame_seconds)))


def embed(x: np.ndarray, payload: str, preset: str = "paper"):
    p, preset_name = params_for(preset)
    _check_length(x, p)
    msg_bits = text_to_bits(payload or "", p.msg_len)
    embedder = AudioWatermarkEmbedder(p)
    wm = embedder.embed(x, msg_bits)
    info = describe_params(p)
    info["preset"] = preset_name
    return {
        "wm": np.asarray(wm, dtype=np.float64),
        "msg_bits": [int(b) for b in msg_bits],
        "msg_bits_str": "".join(str(int(b)) for b in msg_bits),
        "payload": payload or "",
        "snr": float(calculate_snr(x, wm)),
        "params": info,
        "frames": int(x.size // (int(p.frame_seconds) * int(p.sr))),
        "duration": float(x.size) / float(p.sr),
    }


def detect(x: np.ndarray, payload: str | None = None, preset: str = "paper"):
    p, preset_name = params_for(preset)
    _check_length(x, p)
    ref = text_to_bits(payload, p.msg_len) if payload else None
    extractor = AudioWatermarkExtractor(p)
    r = extractor.extract(x, ref, vote=True)
    bits = [int(b) for b in r["bits"]]
    info = describe_params(p)
    info["preset"] = preset_name
    ber = r.get("ber")
    frames = []
    for f in (r.get("frames") or [])[:60]:
        frames.append({
            "frame": int(f.get("frame", 0)),
            "pos": int(f.get("sync_pos", 0)),
            "hamming": int(f.get("hamming", 0)),
            "detected": bool(f.get("detected", False)),
            "ber": (None if f.get("ber") is None else float(f["ber"])),
        })
    return {
        "bits": bits,
        "bits_str": "".join(str(b) for b in bits),
        "text": bits_to_text(bits),
        "ber": None if ber is None else float(ber),
        "detection": float(r.get("detection", 0.0)),
        "start": int(r.get("start", 0)),
        "sync_ok": bool(r.get("sync_ok", False)),
        "sync_hamming": int(r.get("sync_hamming", 0)),
        "sync_threshold_used": int(r.get("sync_threshold_used", 0)),
        "sync_code_len_used": int(r.get("sync_code_len_used", 0)),
        "n_frames": int(r.get("n_frames", 0)),
        "frames": frames,
        "duration": float(x.size) / float(p.sr),
        "params": info,
        "ref_bits_str": None if ref is None else "".join(str(int(b)) for b in ref),
    }


def attack_one(x: np.ndarray, label: str, kind: str = "paper") -> np.ndarray:
    y = _attack_fn(label, kind)(np.asarray(x, dtype=np.float64), TARGET_SR)
    return np.ascontiguousarray(np.asarray(y, dtype=np.float64))


def run_attack_suite(x: np.ndarray, labels, payload: str | None, preset: str = "paper",
                     kind: str = "paper", on_result=None):
    """对已加水印的音频逐条施加攻击并检测，回调 on_result(dict) 便于流式返回。"""
    p, preset_name = params_for(preset)
    ref = text_to_bits(payload, p.msg_len) if payload else None
    extractor = AudioWatermarkExtractor(p)
    snr_in = None
    out = []
    for label in labels:
        rec = {"attack": label}
        try:
            y = attack_one(x, label, kind=kind)
            if snr_in is None:
                snr_in = float(calculate_snr(x, y)) if y.size == x.size else None
            r = extractor.extract(y, ref, vote=True)
            ber = r.get("ber")
            rec.update({
                "ok": True,
                "ber": None if ber is None else float(ber),
                "detection": float(r.get("detection", 0.0)),
                "sync_ok": bool(r.get("sync_ok", False)),
                "sync_hamming": int(r.get("sync_hamming", 0)),
                "sync_threshold_used": int(r.get("sync_threshold_used", 0)),
                "start": int(r.get("start", 0)),
                "n_frames": int(r.get("n_frames", 0)),
                "duration": float(y.size) / float(p.sr),
                "text": bits_to_text([int(b) for b in r["bits"]]),
                "snr": None if snr_in is None or not math.isfinite(snr_in) else float(snr_in),
            })
            rec["_audio"] = y
        except Exception as exc:                      # 单条攻击失败不影响整表
            rec.update({"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)})
        out.append(rec)
        if on_result is not None:
            on_result(rec)
    info = describe_params(p)
    info["preset"] = preset_name
    return out, info
