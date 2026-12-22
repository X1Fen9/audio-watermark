# -*- coding: utf-8 -*-
"""接口自测：python webapp/selftest.py <音频.wav> [--base http://127.0.0.1:8000] [--all]

不依赖 requests，只用标准库拼 multipart，方便在只有裸 Python 的机器上验证服务。
"""
from __future__ import annotations

import json
import mimetypes
import os
import sys
import time
import urllib.request
import uuid

BASE = "http://127.0.0.1:8000"
AUDIO = None


def post(path, fields, files):
    boundary = "----awm" + uuid.uuid4().hex
    body = bytearray()
    for key, val in fields.items():
        body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                 % (boundary, key, val)).encode("utf-8")
    for key, (fname, data) in files.items():
        ctype = mimetypes.guess_type(fname)[0] or "application/octet-stream"
        body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\n"
                 "Content-Type: %s\r\n\r\n" % (boundary, key, fname, ctype)).encode("utf-8")
        body += data + b"\r\n"
    body += ("--%s--\r\n" % boundary).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=bytes(body), method="POST",
                                 headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
    return urllib.request.urlopen(req, timeout=900)


def get_json(path):
    with urllib.request.urlopen(BASE + path, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    global BASE, AUDIO
    argv = sys.argv[1:]
    if "--base" in argv:
        i = argv.index("--base")
        if i + 1 >= len(argv):
            raise SystemExit("--base 需要一个 URL")
        BASE = argv[i + 1]
        del argv[i:i + 2]
    positional = [a for a in argv if not a.startswith("--")]
    if positional:
        AUDIO = positional[0]
    if not AUDIO:
        raise SystemExit("请指定音频文件：python webapp/selftest.py <音频.wav> [--base URL] [--all]")
    if not os.path.isfile(AUDIO):
        raise SystemExit("音频文件不存在：%s" % AUDIO)

    with open(AUDIO, "rb") as f:
        raw = f.read()
    fname = os.path.basename(AUDIO)
    payload = "UESTC23"

    print("[1/4] health:", get_json("/api/health"))
    meta = get_json("/api/meta")
    print("[2/4] meta: presets=%s, attacks=%d, min_seconds=%s"
          % ([p["preset"] for p in meta["presets"]], len(meta["attacks"]), meta["limits"]["min_seconds"]))

    t0 = time.time()
    r = post("/api/embed", {"payload": payload, "preset": "paper"}, {"file": (fname, raw)})
    emb = json.loads(r.read().decode("utf-8"))
    assert emb.get("ok"), emb
    print("[3/4] embed: snr=%.2f dB, frames=%d, %.2fs -> %s"
          % (emb["snr"], emb["frames"], emb["elapsed"], emb["watermarked_url"]))

    with urllib.request.urlopen(BASE + emb["watermarked_url"], timeout=120) as fh:
        wm = fh.read()
    r = post("/api/detect", {"payload": payload, "preset": "paper"}, {"file": ("wm.wav", wm)})
    det = json.loads(r.read().decode("utf-8"))
    print("        detect: P=%.2f BER=%.3f start=%d frames=%d text=%r (%.2fs)"
          % (det["detection"], det["ber"], det["start"], det["n_frames"], det["text"], det["elapsed"]))

    if "--all" in sys.argv:
        labels = [a["label"] for a in meta["attacks"]]
    else:
        labels = ["无攻击", "MP3 128kbps(近似)", "时间缩放 110%"]
    print("[4/4] attack:", " / ".join(labels))
    r = post("/api/attack", {"payload": payload, "preset": "paper",
                             "attacks": json.dumps(labels, ensure_ascii=False)},
             {"file": ("wm.wav", wm)})
    bers = []
    for line in r:
        msg = json.loads(line.decode("utf-8"))
        if msg.get("type") == "result":
            bers.append(msg.get("ber") or 0.0)
            print("        %-22s BER=%.3f P=%.2f" % (msg["attack"], msg["ber"], msg["detection"]))
        elif msg.get("type") == "error":
            print("        ERROR:", msg["message"])
    if bers:
        print("        完全通过 %d/%d，平均 BER %.4f"
              % (sum(1 for b in bers if b == 0), len(bers), sum(bers) / len(bers)))
    print("总耗时 %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
