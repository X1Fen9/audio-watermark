# 音频水印测试报告

- 测试时间：2026-12-20 22:24:33
- 原音频：`test_audio/harmonic_3min.wav`
- 输入：180.00 s / 44100 Hz / 单声道
- 预设：`robust`
- 帧数：45
- 载荷：`UESTC23`（56 bit）
- 水印音频：`output/20261220-214430_harmonic_3min_robust/harmonic_3min_wm.wav`

## 嵌入与盲检测

| 项目 | 结果 |
|---|---|
| 嵌入 SNR | 15.77 dB |
| 嵌入耗时 | 4.77 s |
| 同步检出率 P | 1.00 |
| BER | 0.0000 |
| 起点 | 0 |
| 有效帧数 | 45 |
| 解出文本 | `UESTC23` |
| 检测耗时 | 36.96 s |

## 攻击结果

| 攻击 | P | BER | 起点 | 帧数 | 耗时(s) | 攻击音频 |
|---|---|---|---|---|---|---|
| 无攻击 | 1.00 | 0.0000 | 0 | 45 | 35.62 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_无攻击.wav` |
| 低通 8kHz | 1.00 | 0.0000 | 0 | 45 | 24.77 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_低通 8kHz.wav` |
| MP3 64kbps(近似) | 1.00 | 0.0000 | 0 | 45 | 53.86 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_MP3 64kbps(近似).wav` |
| MP3 128kbps(近似) | 1.00 | 0.0000 | 0 | 45 | 59.41 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_MP3 128kbps(近似).wav` |
| AAC 128kbps(近似) | 1.00 | 0.0000 | 0 | 45 | 62.74 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_AAC 128kbps(近似).wav` |
| 抖动 1/10 | 1.00 | 0.0000 | 0 | 45 | 41.32 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_抖动 1-10.wav` |
| 抖动 1/100 | 1.00 | 0.0000 | 0 | 45 | 41.87 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_抖动 1-100.wav` |
| 抖动 1/1000 | 1.00 | 0.0000 | 0 | 45 | 44.17 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_抖动 1-1000.wav` |
| 时间缩放 80% | 1.00 | 0.0000 | 0 | 45 | 46.27 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_时间缩放 80%.wav` |
| 时间缩放 90% | 1.00 | 0.0000 | 0 | 45 | 47.36 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_时间缩放 90%.wav` |
| 时间缩放 110% | 1.00 | 0.0000 | 0 | 45 | 41.00 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_时间缩放 110%.wav` |
| 时间缩放 120% | 1.00 | 0.0000 | 0 | 45 | 40.77 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_时间缩放 120%.wav` |
| 音高缩放 80% | 0.66 | 0.0179 | 44 | 44 | 266.53 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_音高缩放 80%.wav` |
| 音高缩放 90% | 0.80 | 0.0000 | 0 | 45 | 271.58 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_音高缩放 90%.wav` |
| 音高缩放 110% | 0.86 | 0.0000 | 43 | 44 | 232.96 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_音高缩放 110%.wav` |
| 音高缩放 120% | 0.86 | 0.0179 | 13 | 44 | 36.90 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_音高缩放 120%.wav` |
| 模拟翻录 SNR25dB | 0.46 | 0.4643 | 529595 | 41 | 180.73 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_模拟翻录 SNR25dB.wav` |
| 加噪 SNR20dB | 1.00 | 0.0000 | 0 | 45 | 19.79 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_加噪 SNR20dB.wav` |
| 加噪 SNR15dB | 1.00 | 0.0000 | 0 | 45 | 21.63 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_加噪 SNR15dB.wav` |
| 低通 4kHz | 1.00 | 0.0000 | 0 | 45 | 21.82 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_低通 4kHz.wav` |
| 带通 300-3400Hz | 1.00 | 0.0000 | 5 | 44 | 22.00 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_带通 300-3400Hz.wav` |
| 幅度 ×0.5 | 1.00 | 0.0000 | 0 | 45 | 19.88 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_幅度 ×0.5.wav` |
| 幅度 ×2.0 | 1.00 | 0.0000 | 0 | 45 | 19.77 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_幅度 ×2.0.wav` |
| 重定量化 8bit | 1.00 | 0.0000 | 0 | 45 | 20.03 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_重定量化 8bit.wav` |
| 重采样 22.05k | 1.00 | 0.0000 | 0 | 45 | 20.55 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_重采样 22.05k.wav` |
| 抖动删点 | 1.00 | 0.0000 | 0 | 45 | 20.47 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_抖动删点.wav` |
| 时间缩放 0.33% | 1.00 | 0.0000 | 0 | 45 | 19.71 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_时间缩放 0.33%.wav` |
| 真变速 80%(不恢复时长) | 1.00 | 0.0000 | 0 | 45 | 122.77 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_真变速 80%(不恢复时长).wav` |
| 变速不变调 80% | 0.08 | 0.3571 | 1061943 | 39 | 186.30 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_变速不变调 80%.wav` |
| 变速不变调 120% | 0.25 | 0.5714 | 5845409 | 12 | 137.41 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_变速不变调 120%.wav` |
| 回声 80ms | 1.00 | 0.0000 | 0 | 45 | 20.64 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_回声 80ms.wav` |
| 混响 T60=0.25s | 0.27 | 0.4464 | 529596 | 41 | 144.05 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_混响 T60=0.25s.wav` |
| 裁剪 1s | 1.00 | 0.0000 | 132300 | 44 | 15.12 | `output/20261220-214430_harmonic_3min_robust/attack/harmonic_3min_裁剪 1s.wav` |

- 攻击音频目录：`output/20261220-214430_harmonic_3min_robust/attack`
- 完全通过：27/33
- 平均 BER：0.0568
