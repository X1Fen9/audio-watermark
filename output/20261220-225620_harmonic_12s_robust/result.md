# 音频水印测试报告

- 测试时间：2026-12-20 22:58:33
- 原音频：`test_audio/harmonic_12s.wav`
- 输入：12.00 s / 44100 Hz / 单声道
- 预设：`robust`
- 帧数：3
- 载荷：`UESTC23`（56 bit）
- 水印音频：`output/20261220-225620_harmonic_12s_robust/harmonic_12s_wm.wav`

## 嵌入与盲检测

| 项目 | 结果 |
|---|---|
| 嵌入 SNR | 15.83 dB |
| 嵌入耗时 | 0.33 s |
| 同步检出率 P | 1.00 |
| BER | 0.0000 |
| 起点 | 0 |
| 有效帧数 | 3 |
| 解出文本 | `UESTC23` |
| 检测耗时 | 2.20 s |

## 攻击结果

| 攻击 | P | BER | 起点 | 帧数 | 耗时(s) | 攻击音频 |
|---|---|---|---|---|---|---|
| 无攻击 | 1.00 | 0.0000 | 0 | 3 | 1.93 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_无攻击.wav` |
| 低通 8kHz | 1.00 | 0.0000 | 0 | 3 | 1.33 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_低通 8kHz.wav` |
| MP3 64kbps(近似) | 1.00 | 0.0000 | 0 | 3 | 3.21 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_MP3 64kbps(近似).wav` |
| MP3 128kbps(近似) | 1.00 | 0.0000 | 0 | 3 | 3.21 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_MP3 128kbps(近似).wav` |
| AAC 128kbps(近似) | 1.00 | 0.0000 | 0 | 3 | 3.64 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_AAC 128kbps(近似).wav` |
| 抖动 1/10 | 1.00 | 0.0000 | 0 | 3 | 1.96 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_抖动 1-10.wav` |
| 抖动 1/100 | 1.00 | 0.0000 | 0 | 3 | 1.93 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_抖动 1-100.wav` |
| 抖动 1/1000 | 1.00 | 0.0000 | 0 | 3 | 1.97 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_抖动 1-1000.wav` |
| 时间缩放 80% | 1.00 | 0.0000 | 0 | 3 | 2.01 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_时间缩放 80%.wav` |
| 时间缩放 90% | 1.00 | 0.0000 | 0 | 3 | 2.15 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_时间缩放 90%.wav` |
| 时间缩放 110% | 1.00 | 0.0000 | 0 | 3 | 1.95 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_时间缩放 110%.wav` |
| 时间缩放 120% | 1.00 | 0.0000 | 0 | 3 | 2.02 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_时间缩放 120%.wav` |
| 音高缩放 80% | 1.00 | 0.3036 | 20 | 2 | 2.04 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_音高缩放 80%.wav` |
| 音高缩放 90% | 1.00 | 0.1250 | 42 | 2 | 2.00 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_音高缩放 90%.wav` |
| 音高缩放 110% | 1.00 | 0.1786 | 17 | 2 | 2.11 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_音高缩放 110%.wav` |
| 音高缩放 120% | 1.00 | 0.0893 | 26 | 2 | 2.06 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_音高缩放 120%.wav` |
| 模拟翻录 SNR25dB | 0.50 | 0.5179 | 109048 | 2 | 14.38 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_模拟翻录 SNR25dB.wav` |
| 加噪 SNR20dB | 1.00 | 0.0000 | 0 | 3 | 2.07 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_加噪 SNR20dB.wav` |
| 加噪 SNR15dB | 1.00 | 0.0000 | 0 | 3 | 1.95 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_加噪 SNR15dB.wav` |
| 低通 4kHz | 1.00 | 0.0000 | 0 | 3 | 1.97 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_低通 4kHz.wav` |
| 带通 300-3400Hz | 1.00 | 0.0000 | 0 | 3 | 2.20 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_带通 300-3400Hz.wav` |
| 幅度 ×0.5 | 1.00 | 0.0000 | 0 | 3 | 2.03 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_幅度 ×0.5.wav` |
| 幅度 ×2.0 | 1.00 | 0.0000 | 0 | 3 | 1.81 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_幅度 ×2.0.wav` |
| 重定量化 8bit | 1.00 | 0.0000 | 0 | 3 | 1.83 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_重定量化 8bit.wav` |
| 重采样 22.05k | 1.00 | 0.0000 | 0 | 3 | 1.89 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_重采样 22.05k.wav` |
| 抖动删点 | 1.00 | 0.0000 | 0 | 3 | 1.90 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_抖动删点.wav` |
| 时间缩放 0.33% | 1.00 | 0.0000 | 0 | 3 | 2.02 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_时间缩放 0.33%.wav` |
| 真变速 80%(不恢复时长) | 0.50 | 0.4643 | 80623 | 4 | 22.31 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_真变速 80%(不恢复时长).wav` |
| 变速不变调 80% | 0.33 | 0.6786 | 0 | 3 | 9.86 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_变速不变调 80%.wav` |
| 变速不变调 120% | 1.00 | 0.1964 | 218 | 2 | 7.50 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_变速不变调 120%.wav` |
| 回声 80ms | 1.00 | 0.2321 | 19 | 2 | 11.65 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_回声 80ms.wav` |
| 混响 T60=0.25s | 0.50 | 0.5893 | 108727 | 2 | 7.81 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_混响 T60=0.25s.wav` |
| 裁剪 1s | 1.00 | 0.0000 | 132267 | 2 | 1.05 | `output/20261220-225620_harmonic_12s_robust/attack/harmonic_12s_裁剪 1s.wav` |

- 攻击音频目录：`output/20261220-225620_harmonic_12s_robust/attack`
- 完全通过：23/33
- 平均 BER：0.1023
