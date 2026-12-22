# -*- coding: utf-8 -*-
"""音频内容保护系统 · Web 服务

启动（在项目根目录下）：
    python webapp/run.py                 # 默认 0.0.0.0:8000
    python -m uvicorn webapp.server:app --host 0.0.0.0 --port 8000 --reload

页面：  http://127.0.0.1:8000/
接口：  GET  /api/health          健康检查 / 算法包是否可导入
        GET  /api/meta            预设、攻击表、参数说明
        POST /api/embed           嵌入水印（multipart: file, payload, preset）
        POST /api/detect          检测提取（multipart: file, payload?, preset）
        POST /api/attack          攻击评测（NDJSON 流式，逐条返回）
"""
from __future__ import annotations

import json
import math
import os
import time
import uuid
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import adapter

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
OUTPUT = os.path.join(HERE, "output")
MAX_BYTES = 40 * 1024 * 1024          # 单文件上限 40 MB
MAX_SECONDS = 180.0                   # 超长音频会在 17 项攻击里跑很久
KEEP_SECONDS = 3 * 86400              # 输出文件保留 3 天

os.makedirs(OUTPUT, exist_ok=True)

app = FastAPI(title="音频内容保护系统", version="1.0", docs_url="/api/docs")


def _cleanup():
    now = time.time()
    for name in os.listdir(OUTPUT):
        path = os.path.join(OUTPUT, name)
        try:
            if now - os.path.getmtime(path) > KEEP_SECONDS:
                os.remove(path)
        except OSError:
            pass


@app.on_event("startup")
def _on_startup():
    _cleanup()


def _require_algo():
    st = adapter.import_status()
    if not st["ok"]:
        raise HTTPException(503, "算法包不可用：%s" % st["error"])


async def _load(upload: UploadFile):
    data = await upload.read()
    if not data:
        raise HTTPException(400, "空文件")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "文件太大（上限 %d MB）" % (MAX_BYTES // 1024 // 1024))
    try:
        x, sr = await run_in_threadpool(adapter.read_wav_bytes, data)
        x, sr, resampled = await run_in_threadpool(adapter.to_target_sr, x, sr)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if x.size == 0:
        raise HTTPException(400, "音频为空")
    if x.size / sr > MAX_SECONDS:
        raise HTTPException(413, "音频太长（上限 %.0f s）" % MAX_SECONDS)
    return x, sr, resampled, data


def _finite(obj):
    """把 inf/nan 换成 None，保证产出的 JSON 是标准 JSON（JSON.parse 不认 Infinity）。"""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _finite(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_finite(v) for v in obj]
    return obj


def _nd(**payload) -> str:
    return json.dumps(_finite(payload), ensure_ascii=False, allow_nan=False) + "\n"


def _save(name: str, blob: bytes) -> str:
    path = os.path.join(OUTPUT, name)
    with open(path, "wb") as f:
        f.write(blob)
    return "/output/" + quote(name)


def _token() -> str:
    return uuid.uuid4().hex[:12]


@app.get("/api/health")
def health():
    st = adapter.import_status()
    return {"ok": st["ok"], "error": st["error"], "target_sr": adapter.TARGET_SR}


@app.get("/api/meta")
def meta():
    _require_algo()
    presets = []
    for name in adapter.PRESETS:
        info = adapter.describe_params(adapter.params_for(name)[0])
        info["preset"] = name
        presets.append(info)
    return {
        "presets": presets,
        "default_preset": "paper",
        "attacks": [{"id": i, "label": l} for i, l in adapter.attack_table("paper")],
        "limits": {
            "max_mb": MAX_BYTES // 1024 // 1024,
            "max_seconds": MAX_SECONDS,
            "min_seconds": presets[0]["min_seconds"] if presets else 8.0,
        },
    }


@app.post("/api/embed")
async def api_embed(file: UploadFile = File(...), payload: str = Form("UESTC23"),
                    preset: str = Form("paper")):
    _require_algo()
    x, sr, resampled, raw = await _load(file)
    t0 = time.time()
    try:
        res = await run_in_threadpool(adapter.embed, x, payload, preset)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:                      # noqa: BLE001
        raise HTTPException(500, "嵌入失败：%s: %s" % (type(exc).__name__, exc))

    tk = _token()
    stem = os.path.splitext(os.path.basename(file.filename or "audio"))[0][:24] or "audio"
    wm_url = _save("%s_wm_%s.wav" % (tk, stem), adapter.wav_bytes(res["wm"]))
    orig_url = _save("%s_orig_%s.wav" % (tk, stem), adapter.wav_bytes(x))
    return _finite({
        "ok": True,
        "elapsed": round(time.time() - t0, 2),
        "input_sr": sr,
        "resampled": bool(resampled),
        "duration": round(res["duration"], 2),
        "frames": res["frames"],
        "snr": round(res["snr"], 2),
        "payload": res["payload"],
        "msg_bits_str": res["msg_bits_str"],
        "params": res["params"],
        "watermarked_url": wm_url,
        "original_url": orig_url,
        "watermarked_name": "%s_watermarked.wav" % stem,
        "original_name": "%s_original.wav" % stem,
    })


@app.post("/api/detect")
async def api_detect(file: UploadFile = File(...), payload: str = Form(""),
                     preset: str = Form("paper")):
    _require_algo()
    x, sr, resampled, raw = await _load(file)
    t0 = time.time()
    try:
        res = await run_in_threadpool(adapter.detect, x, payload or None, preset)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:                      # noqa: BLE001
        raise HTTPException(500, "检测失败：%s: %s" % (type(exc).__name__, exc))
    res.update({
        "ok": True,
        "elapsed": round(time.time() - t0, 2),
        "input_sr": sr,
        "resampled": bool(resampled),
        "ber": None if res["ber"] is None else round(res["ber"], 4),
        "detection": round(res["detection"], 4),
    })
    return _finite(res)


@app.post("/api/attack")
async def api_attack(file: UploadFile = File(...), payload: str = Form(""),
                     preset: str = Form("paper"), attacks: str = Form("[]")):
    _require_algo()
    try:
        wanted = json.loads(attacks) if attacks else []
        if not isinstance(wanted, list) or not wanted:
            raise ValueError("请至少选择一条攻击")
    except Exception as exc:
        raise HTTPException(400, "attacks 参数有误：%s" % exc)

    x, sr, resampled, raw = await _load(file)
    tk = _token()
    stem = os.path.splitext(os.path.basename(file.filename or "audio"))[0][:24] or "audio"

    def gen():
        yield _nd(type="start", total=len(wanted),
                  duration=round(x.size / float(sr), 2))
        try:
            results, info = adapter.run_attack_suite(
                x, wanted, payload or None, preset, "paper",
                on_result=lambda rec: None)
        except ValueError as exc:
            yield _nd(type="error", message=str(exc))
            return
        for i, rec in enumerate(results, 1):
            audio = rec.pop("_audio", None)
            url = None
            if audio is not None:
                name = "%s_a%02d_%s.wav" % (tk, i, stem)
                url = _save(name, adapter.wav_bytes(audio))
            rec["index"] = i
            rec["url"] = url
            if rec.get("ber") is not None:
                rec["ber"] = round(rec["ber"], 4)
            if rec.get("detection") is not None:
                rec["detection"] = round(rec["detection"], 4)
            if rec.get("snr") is not None:
                rec["snr"] = round(rec["snr"], 2)
            yield _nd(type="result", **rec)
        yield _nd(type="done", params=info)

    return StreamingResponse(gen(), media_type="application/x-ndjson")


@app.get("/output/{name}")
def output(name: str):
    safe = os.path.basename(name)
    path = os.path.join(OUTPUT, safe)
    if not os.path.isfile(path):
        raise HTTPException(404, "文件不存在或已过期")
    return FileResponse(path, media_type="audio/wav", filename=safe)


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))


@app.exception_handler(HTTPException)
async def http_exc(_request, exc: HTTPException):
    return JSONResponse({"ok": False, "error": exc.detail}, status_code=exc.status_code)
