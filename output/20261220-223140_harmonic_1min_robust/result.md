# 音频水印测试报告

- 测试时间：2026-12-20 22:44:50
- 原音频：`test_audio/harmonic_1min.wav`
- 输入：60.00 s / 44100 Hz / 单声道
- 预设：`robust`
- 帧数：15
- 载荷：`UESTC23`（56 bit）
- 水印音频：`output/20261220-223140_harmonic_1min_robust/harmonic_1min_wm.wav`

## 嵌入与盲检测

| 项目 | 结果 |
|---|---|
| 嵌入 SNR | 16.06 dB |
| 嵌入耗时 | 1.50 s |
| 同步检出率 P | 1.00 |
| BER | 0.0000 |
| 起点 | 0 |
| 有效帧数 | 15 |
| 解出文本 | `UESTC23` |
| 检测耗时 | 11.41 s |

## 攻击结果

| 攻击 | P | BER | 起点 | 帧数 | 耗时(s) | 攻击音频 |
|---|---|---|---|---|---|---|
| 无攻击 | 1.00 | 0.0000 | 0 | 15 | 10.24 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_无攻击.wav` |
| 低通 8kHz | 1.00 | 0.0000 | 0 | 15 | 7.72 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_低通 8kHz.wav` |
| MP3 64kbps(近似) | 1.00 | 0.0000 | 0 | 15 | 17.28 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_MP3 64kbps(近似).wav` |
| MP3 128kbps(近似) | 1.00 | 0.0000 | 0 | 15 | 20.02 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_MP3 128kbps(近似).wav` |
| AAC 128kbps(近似) | 1.00 | 0.0000 | 0 | 15 | 19.29 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_AAC 128kbps(近似).wav` |
| 抖动 1/10 | 1.00 | 0.0000 | 0 | 15 | 11.75 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_抖动 1-10.wav` |
| 抖动 1/100 | 1.00 | 0.0000 | 0 | 15 | 11.26 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_抖动 1-100.wav` |
| 抖动 1/1000 | 1.00 | 0.0000 | 0 | 15 | 11.59 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_抖动 1-1000.wav` |
| 时间缩放 80% | 1.00 | 0.0000 | 0 | 15 | 11.45 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_时间缩放 80%.wav` |
| 时间缩放 90% | 1.00 | 0.0000 | 0 | 15 | 11.60 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_时间缩放 90%.wav` |
| 时间缩放 110% | 1.00 | 0.0000 | 0 | 15 | 11.03 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_时间缩放 110%.wav` |
| 时间缩放 120% | 1.00 | 0.0000 | 0 | 15 | 11.06 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_时间缩放 120%.wav` |
| 音高缩放 80% | 0.79 | 0.1071 | 14 | 14 | 72.05 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_音高缩放 80%.wav` |
| 音高缩放 90% | 0.79 | 0.0000 | 23 | 14 | 12.00 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_音高缩放 90%.wav` |
| 音高缩放 110% | 0.79 | 0.0000 | 69 | 14 | 70.60 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_音高缩放 110%.wav` |
| 音高缩放 120% | 0.79 | 0.1786 | 112 | 14 | 77.83 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_音高缩放 120%.wav` |
| 模拟翻录 SNR25dB | 0.50 | 0.3571 | 254 | 14 | 17.93 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_模拟翻录 SNR25dB.wav` |
| 加噪 SNR20dB | 1.00 | 0.0000 | 0 | 15 | 11.07 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_加噪 SNR20dB.wav` |
| 加噪 SNR15dB | 1.00 | 0.0000 | 0 | 15 | 11.30 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_加噪 SNR15dB.wav` |
| 低通 4kHz | 1.00 | 0.0000 | 0 | 15 | 12.13 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_低通 4kHz.wav` |
| 带通 300-3400Hz | 1.00 | 0.0000 | 3 | 14 | 12.16 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_带通 300-3400Hz.wav` |
| 幅度 ×0.5 | 1.00 | 0.0000 | 0 | 15 | 11.05 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_幅度 ×0.5.wav` |
| 幅度 ×2.0 | 1.00 | 0.0000 | 0 | 15 | 11.12 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_幅度 ×2.0.wav` |
| 重定量化 8bit | 1.00 | 0.0000 | 0 | 15 | 10.06 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_重定量化 8bit.wav` |
| 重采样 22.05k | 1.00 | 0.0000 | 0 | 15 | 7.16 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_重采样 22.05k.wav` |
| 抖动删点 | 1.00 | 0.0000 | 0 | 15 | 7.06 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_抖动删点.wav` |
| 时间缩放 0.33% | 1.00 | 0.0000 | 0 | 15 | 7.02 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_时间缩放 0.33%.wav` |
| 真变速 80%(不恢复时长) | 1.00 | 0.0000 | 0 | 15 | 46.31 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_真变速 80%(不恢复时长).wav` |
| 变速不变调 80% | 0.20 | 0.5357 | 1474351 | 10 | 73.52 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_变速不变调 80%.wav` |
| 变速不变调 120% | 0.15 | 0.5357 | 546755 | 13 | 61.00 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_变速不变调 120%.wav` |
| 回声 80ms | 0.50 | 0.5179 | 1756252 | 4 | 38.99 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_回声 80ms.wav` |
| 混响 T60=0.25s | 0.36 | 0.5179 | 267 | 14 | 47.13 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_混响 T60=0.25s.wav` |
| 裁剪 1s | 1.00 | 0.0000 | 132300 | 14 | 5.01 | `output/20261220-223140_harmonic_1min_robust/attack/harmonic_1min_裁剪 1s.wav` |

- 攻击音频目录：`output/20261220-223140_harmonic_1min_robust/attack`
- 完全通过：26/33
- 平均 BER：0.0833
