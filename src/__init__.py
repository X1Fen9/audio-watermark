"""音频水印核心算法模块（论文复现主体，不含实验脚本）。

    audio_watermark.py  DWT/DCT/FDPS + 嵌入 / 提取 / 同步搜索 / 起点精修 / 缩放估计
    attacks.py          攻击集：普通信号处理攻击 + 论文口径攻击 + 翻录/重编码近似
"""

from .audio_watermark import (  # noqa: F401
    AudioWatermarkEmbedder,
    AudioWatermarkExtractor,
    WatermarkParams,
    bits_to_text,
    calculate_ber,
    calculate_detection_rate,
    calculate_snr,
    read_audio,
    text_to_bits,
    write_audio,
)
from .attacks import ATTACKS, PAPER_ATTACKS, clip  # noqa: F401

__all__ = [
    "AudioWatermarkEmbedder", "AudioWatermarkExtractor", "WatermarkParams",
    "calculate_snr", "calculate_ber", "calculate_detection_rate",
    "text_to_bits", "bits_to_text", "read_audio", "write_audio",
    "ATTACKS", "PAPER_ATTACKS", "clip",
]
