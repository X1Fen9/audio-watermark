# 音频水印测试报告

- 测试时间：2026-12-20 22:39:59
- 原音频：`test_audio/harmonic_1min.wav`
- 输入：60.00 s / 44100 Hz / 单声道
- 预设：`lean`
- 帧数：15
- 载荷：`UESTC23`（56 bit）
- 水印音频：`output/20261220-223140_harmonic_1min_lean/harmonic_1min_wm.wav`

## 嵌入与盲检测

| 项目 | 结果 |
|---|---|
| 嵌入 SNR | 20.76 dB |
| 嵌入耗时 | 1.58 s |
| 同步检出率 P | 1.00 |
| BER | 0.0000 |
| 起点 | 0 |
| 有效帧数 | 15 |
| 解出文本 | `UESTC23` |
| 检测耗时 | 6.42 s |

## 攻击结果

| 攻击 | P | BER | 起点 | 帧数 | 耗时(s) | 攻击音频 |
|---|---|---|---|---|---|---|
| 无攻击 | 1.00 | 0.0000 | 0 | 15 | 6.12 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_无攻击.wav` |
| 低通 8kHz | 1.00 | 0.0000 | 0 | 15 | 7.44 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_低通 8kHz.wav` |
| MP3 64kbps(近似) | 1.00 | 0.0000 | 0 | 15 | 11.91 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_MP3 64kbps(近似).wav` |
| MP3 128kbps(近似) | 1.00 | 0.0000 | 0 | 15 | 14.33 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_MP3 128kbps(近似).wav` |
| AAC 128kbps(近似) | 1.00 | 0.0000 | 0 | 15 | 14.02 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_AAC 128kbps(近似).wav` |
| 抖动 1/10 | 1.00 | 0.0000 | 0 | 15 | 6.58 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_抖动 1-10.wav` |
| 抖动 1/100 | 1.00 | 0.0000 | 0 | 15 | 2.94 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_抖动 1-100.wav` |
| 抖动 1/1000 | 1.00 | 0.0000 | 0 | 15 | 2.90 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_抖动 1-1000.wav` |
| 时间缩放 80% | 1.00 | 0.0000 | 0 | 15 | 4.25 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_时间缩放 80%.wav` |
| 时间缩放 90% | 1.00 | 0.0000 | 0 | 15 | 6.59 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_时间缩放 90%.wav` |
| 时间缩放 110% | 1.00 | 0.0000 | 0 | 15 | 6.48 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_时间缩放 110%.wav` |
| 时间缩放 120% | 1.00 | 0.0000 | 0 | 15 | 6.62 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_时间缩放 120%.wav` |
| 音高缩放 80% | 0.79 | 0.4821 | 129 | 14 | 52.65 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_音高缩放 80%.wav` |
| 音高缩放 90% | 0.64 | 0.2500 | 32 | 14 | 15.77 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_音高缩放 90%.wav` |
| 音高缩放 110% | 0.67 | 0.0357 | 0 | 15 | 44.24 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_音高缩放 110%.wav` |
| 音高缩放 120% | 0.71 | 0.3571 | 56 | 14 | 50.57 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_音高缩放 120%.wav` |
| 模拟翻录 SNR25dB | 0.43 | 0.5893 | 352 | 14 | 24.81 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_模拟翻录 SNR25dB.wav` |
| 加噪 SNR20dB | 1.00 | 0.0000 | 0 | 15 | 6.29 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_加噪 SNR20dB.wav` |
| 加噪 SNR15dB | 1.00 | 0.0000 | 0 | 15 | 6.19 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_加噪 SNR15dB.wav` |
| 低通 4kHz | 1.00 | 0.0000 | 0 | 15 | 6.99 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_低通 4kHz.wav` |
| 带通 300-3400Hz | 1.00 | 0.2143 | 127 | 14 | 6.85 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_带通 300-3400Hz.wav` |
| 幅度 ×0.5 | 1.00 | 0.0000 | 0 | 15 | 6.17 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_幅度 ×0.5.wav` |
| 幅度 ×2.0 | 1.00 | 0.0000 | 0 | 15 | 5.61 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_幅度 ×2.0.wav` |
| 重定量化 8bit | 1.00 | 0.0000 | 0 | 15 | 6.49 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_重定量化 8bit.wav` |
| 重采样 22.05k | 1.00 | 0.0000 | 0 | 15 | 5.98 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_重采样 22.05k.wav` |
| 抖动删点 | 1.00 | 0.0000 | 0 | 15 | 6.34 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_抖动删点.wav` |
| 时间缩放 0.33% | 1.00 | 0.0000 | 0 | 15 | 6.22 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_时间缩放 0.33%.wav` |
| 真变速 80%(不恢复时长) | 1.00 | 0.0000 | 0 | 15 | 39.79 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_真变速 80%(不恢复时长).wav` |
| 变速不变调 80% | 0.29 | 0.5000 | 146925 | 17 | 27.43 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_变速不变调 80%.wav` |
| 变速不变调 120% | 0.33 | 0.5000 | 360175 | 6 | 31.22 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_变速不变调 120%.wav` |
| 回声 80ms | 1.00 | 0.1250 | 10 | 14 | 23.20 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_回声 80ms.wav` |
| 混响 T60=0.25s | 0.45 | 0.4464 | 529457 | 11 | 22.10 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_混响 T60=0.25s.wav` |
| 裁剪 1s | 1.00 | 0.0000 | 132300 | 14 | 4.70 | `output/20261220-223140_harmonic_1min_lean/attack/harmonic_1min_裁剪 1s.wav` |

- 攻击音频目录：`output/20261220-223140_harmonic_1min_lean/attack`
- 完全通过：23/33
- 平均 BER：0.1061
