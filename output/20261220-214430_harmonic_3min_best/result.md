# 音频水印测试报告

- 测试时间：2026-12-20 22:08:43
- 原音频：`test_audio/harmonic_3min.wav`
- 输入：180.00 s / 44100 Hz / 单声道
- 预设：`best`
- 帧数：45
- 载荷：`UESTC23`（56 bit）
- 水印音频：`output/20261220-214430_harmonic_3min_best/harmonic_3min_wm.wav`

## 嵌入与盲检测

| 项目 | 结果 |
|---|---|
| 嵌入 SNR | 19.43 dB |
| 嵌入耗时 | 4.90 s |
| 同步检出率 P | 1.00 |
| BER | 0.0000 |
| 起点 | 0 |
| 有效帧数 | 45 |
| 解出文本 | `UESTC23` |
| 检测耗时 | 20.90 s |

## 攻击结果

| 攻击 | P | BER | 起点 | 帧数 | 耗时(s) | 攻击音频 |
|---|---|---|---|---|---|---|
| 无攻击 | 1.00 | 0.0000 | 0 | 45 | 20.36 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_无攻击.wav` |
| 低通 8kHz | 1.00 | 0.0000 | 0 | 45 | 25.62 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_低通 8kHz.wav` |
| MP3 64kbps(近似) | 1.00 | 0.0000 | 0 | 45 | 41.38 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_MP3 64kbps(近似).wav` |
| MP3 128kbps(近似) | 1.00 | 0.0000 | 0 | 45 | 45.15 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_MP3 128kbps(近似).wav` |
| AAC 128kbps(近似) | 1.00 | 0.0000 | 0 | 45 | 44.70 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_AAC 128kbps(近似).wav` |
| 抖动 1/10 | 1.00 | 0.0000 | 0 | 45 | 16.56 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_抖动 1-10.wav` |
| 抖动 1/100 | 1.00 | 0.0000 | 0 | 45 | 9.25 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_抖动 1-100.wav` |
| 抖动 1/1000 | 1.00 | 0.0000 | 0 | 45 | 8.59 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_抖动 1-1000.wav` |
| 时间缩放 80% | 1.00 | 0.0000 | 0 | 45 | 15.94 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_时间缩放 80%.wav` |
| 时间缩放 90% | 1.00 | 0.0000 | 0 | 45 | 22.17 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_时间缩放 90%.wav` |
| 时间缩放 110% | 1.00 | 0.0000 | 0 | 45 | 21.04 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_时间缩放 110%.wav` |
| 时间缩放 120% | 1.00 | 0.0000 | 0 | 45 | 25.34 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_时间缩放 120%.wav` |
| 音高缩放 80% | 0.57 | 0.1786 | 118 | 44 | 151.36 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_音高缩放 80%.wav` |
| 音高缩放 90% | 0.86 | 0.0000 | 28 | 44 | 29.40 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_音高缩放 90%.wav` |
| 音高缩放 110% | 0.82 | 0.0179 | 0 | 45 | 28.56 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_音高缩放 110%.wav` |
| 音高缩放 120% | 0.75 | 0.0536 | 44 | 44 | 140.18 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_音高缩放 120%.wav` |
| 模拟翻录 SNR25dB | 0.51 | 0.4821 | 529551 | 41 | 65.96 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_模拟翻录 SNR25dB.wav` |
| 加噪 SNR20dB | 1.00 | 0.0000 | 0 | 45 | 20.42 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_加噪 SNR20dB.wav` |
| 加噪 SNR15dB | 1.00 | 0.0000 | 0 | 45 | 18.44 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_加噪 SNR15dB.wav` |
| 低通 4kHz | 1.00 | 0.0000 | 0 | 45 | 20.49 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_低通 4kHz.wav` |
| 带通 300-3400Hz | 0.98 | 0.0000 | 3 | 44 | 20.75 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_带通 300-3400Hz.wav` |
| 幅度 ×0.5 | 1.00 | 0.0000 | 0 | 45 | 18.79 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_幅度 ×0.5.wav` |
| 幅度 ×2.0 | 1.00 | 0.0000 | 0 | 45 | 17.42 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_幅度 ×2.0.wav` |
| 重定量化 8bit | 1.00 | 0.0000 | 0 | 45 | 18.72 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_重定量化 8bit.wav` |
| 重采样 22.05k | 1.00 | 0.0000 | 0 | 45 | 17.56 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_重采样 22.05k.wav` |
| 抖动删点 | 1.00 | 0.0000 | 0 | 45 | 18.64 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_抖动删点.wav` |
| 时间缩放 0.33% | 1.00 | 0.0000 | 0 | 45 | 19.15 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_时间缩放 0.33%.wav` |
| 真变速 80%(不恢复时长) | 0.17 | 0.5714 | 887842 | 40 | 143.61 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_真变速 80%(不恢复时长).wav` |
| 变速不变调 80% | 0.15 | 0.3929 | 1087912 | 39 | 136.32 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_变速不变调 80%.wav` |
| 变速不变调 120% | 0.30 | 0.5714 | 2766949 | 10 | 85.07 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_变速不变调 120%.wav` |
| 回声 80ms | 1.00 | 0.0000 | 10 | 44 | 17.63 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_回声 80ms.wav` |
| 混响 T60=0.25s | 0.37 | 0.6250 | 529562 | 41 | 121.96 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_混响 T60=0.25s.wav` |
| 裁剪 1s | 1.00 | 0.0000 | 132300 | 44 | 18.10 | `output/20261220-214430_harmonic_3min_best/attack/harmonic_3min_裁剪 1s.wav` |

- 攻击音频目录：`output/20261220-214430_harmonic_3min_best/attack`
- 完全通过：25/33
- 平均 BER：0.0877
