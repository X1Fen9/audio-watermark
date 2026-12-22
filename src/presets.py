# -*- coding: utf-8 -*-
"""五档参数预设：论文口径 / 折中 / 强鲁棒 / 轻量改进 / 最佳。

命名里的数字来自 15 组变化谐波测试（三音频平均，blind 盲搜）：
paper / balanced / robust / lean / best 的平均 SNR 分别为 21.89 / 17.32 / 15.89 / 20.62 / 19.79 dB，
平均通过项分别为 21.3 / 24.7 / 25.3 / 23.3 / 23.7（共 33 项），
平均 BER 分别为 0.1382 / 0.0933 / 0.0808 / 0.1151 / 0.1063；完整汇总见 docs/实验结果汇总.md。

用法：
    from presets import make_preset
    p = make_preset("balanced")          # 等价于 WatermarkParams(msg_margin=0.005, sync_lambda1=0.80)
    p = make_preset("lean")              # 推荐档：SNR 21.5 dB
    p = make_preset("robust", frame_seconds=4.0)

为什么要分两处扩裕量：
  - msg_margin（版权位）：把三段 FDPS 的相对关系推开，解决“判决裕量只有 1e-3”的问题；
  - sync_lambda1（同步位）：0.94 只给 6% 相对裕量，变调 120% 后相关峰被抹平，
    盲搜会锁到错误起点（P 掉到 0.2、BER 0.68）。压到 0.80 才能稳定落在 s=0；
    中间值 0.90/0.92 虽然 P=1.00，但落点偏 70~108 采样，BER 反而 0.10~0.30
    ，所以同步裕量要一步给够，不能只给一半。
"""
from audio_watermark import WatermarkParams

_LEAN = dict(msg_margin=0.004, sync_lambda1=0.84, sync_split=True, sync_code_len=22)

PRESETS = {
    "paper":    dict(msg_margin=0.0,   sync_lambda1=0.94),   # 逐位复现论文
    # 上一轮的折中档（只扩两处裕量，未做能量分摊/短码）
    "balanced": dict(msg_margin=0.005, sync_lambda1=0.80),
    "robust":   dict(msg_margin=0.008, sync_lambda1=0.80),   # 强鲁棒档：平均通过 25.3/33
    # 本轮推荐：同样的判决裕量，靠“双向分摊同步”+“22 位短同步码”把 SNR 拉回 20 dB 以上
    # 三音频平均 SNR 20.62 dB、平均通过 23.3/33；预算更紧时用它替代 balanced。
    "lean":     dict(_LEAN),
    # M 加到 0.005：平均 SNR 19.79 dB、平均通过 23.7/33
    "best": dict(_LEAN, msg_margin=0.005),
}


def make_preset(name="balanced", **overrides):
    """按名字取一档参数，overrides 可继续覆盖任意 WatermarkParams 字段。"""
    key = str(name).strip().lower()
    if key not in PRESETS:
        raise KeyError("未知预设 %r，可选：%s" % (name, ", ".join(PRESETS)))
    kw = dict(PRESETS[key])
    kw.update(overrides)
    return WatermarkParams(**kw)
