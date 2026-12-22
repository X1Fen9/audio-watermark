"""
攻击模拟（评价实验用）

运行环境无 scipy / ffmpeg，所有攻击都用 numpy 自实现：
    加噪 / 增益 / 低通 / 带通 / 重采样 / 重定量化 / 抖动删点 / 时间缩放 /
    混响（翻录空间感）/ 裁剪，以及把上述组合成“模拟翻录”。

每个攻击函数签名统一为 (audio, sr) -> audio，便于批量遍历。
"""

from __future__ import annotations

import numpy as np


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------


def _rms(x):
    return float(np.sqrt(np.mean(np.square(x))) + 1e-12)


def clip(x):
    return np.clip(x, -1.0, 1.0)


def fft_filter(x, sr, lo=None, hi=None, order=4):
    """FFT 域 4 阶巴特沃斯型幅频响应的低通 / 高通 / 带通（零相位）。"""
    x = np.asarray(x, dtype=np.float64)
    spec = np.fft.rfft(x)
    freq = np.fft.rfftfreq(x.size, 1.0 / sr)
    mag = np.ones_like(freq)
    if lo:
        mag *= 1.0 / np.sqrt(1.0 + (lo / np.maximum(freq, 1e-9)) ** (2 * order))
    if hi:
        mag *= 1.0 / np.sqrt(1.0 + (freq / hi) ** (2 * order))
    return np.fft.irfft(spec * mag, x.size)


def requantize(x, bits=16):
    """重定量化（模拟 PCM 位深下降）。"""
    levels = 2 ** (int(bits) - 1)
    return clip(np.round(np.asarray(x, dtype=np.float64) * levels) / levels)


def resample(x, sr, factor=0.5):
    """降采样到 sr*factor 再线性插值回原采样率（模拟重采样 / 低码率编码）。"""
    x = np.asarray(x, dtype=np.float64)
    n_out = max(2, int(x.size * factor))
    idx = np.linspace(0, x.size - 1, n_out)
    low = np.interp(idx, np.arange(x.size), x)
    back = np.linspace(0, low.size - 1, x.size)
    return np.interp(back, np.arange(low.size), low)


# --------------------------------------------------------------------------
# 单个攻击
# --------------------------------------------------------------------------


def attack_noise(x, sr, snr_db=20.0):
    """式(9) 意义上的加噪：按指定 SNR 叠加高斯白噪声。"""
    x = np.asarray(x, dtype=np.float64)
    noise = np.random.default_rng(0).normal(0.0, 1.0, x.size)
    scale = _rms(x) / (10 ** (snr_db / 20.0)) / _rms(noise)
    return clip(x + scale * noise)


def attack_gain(x, sr, factor=0.5):
    """幅度缩放（检验水印的增益不变性）。"""
    return clip(np.asarray(x, dtype=np.float64) * factor)


def attack_lowpass(x, sr, cutoff=4000.0):
    return clip(fft_filter(x, sr, hi=cutoff))


def attack_bandpass(x, sr, lo=300.0, hi=3400.0):
    """电话带宽 / 窄带传输。"""
    return clip(fft_filter(x, sr, lo=lo, hi=hi))


def attack_requantize(x, sr, bits=8):
    return requantize(x, bits)


def attack_resample(x, sr, factor=0.5):
    return clip(resample(x, sr, factor))


def attack_jitter(x, sr, period=5000):
    """随机删/插样本，模拟时钟抖动与丢包（不做重采样对齐）。"""
    x = np.asarray(x, dtype=np.float64)
    rng = np.random.default_rng(1)
    keep = np.ones(x.size, dtype=bool)
    cut = rng.choice(np.arange(period, x.size, period), replace=False)
    keep[cut] = False
    out = x[keep]
    return clip(np.interp(np.arange(x.size), np.arange(out.size), out))


def attack_time_scale(x, sr, speed=(1.0 + 147.0 / 44100.0)):
    """变速后重采样回原始时长（论文/作者确认的实验步骤）。

    先按 speed 把内容变速到 n/speed，再插值回 x.size，保证固定帧长分帧时
    帧网格不漂移；不再像旧实现那样在尾部补零（补零会造成静音/断裂，人为
    放大 BER）。

    重要限制：如果“变速”和“回速”都用纯重采样，理想插值下两步互为逆运算，
    结果是恒等变换，只剩插值误差；所以这一行主要检验重采样/帧对齐，不能
    代表真实的时长变化。真正的时长变化见 attack_time_scale_full，变速不变调
    见 attack_time_stretch。
    speed > 1 表示加快（内容变短后再拉回），speed < 1 表示放慢。
    """
    x = np.asarray(x, dtype=np.float64)
    n_mid = max(2, int(round(x.size / float(speed))))
    idx = np.arange(n_mid) * float(speed)
    idx = np.clip(idx, 0.0, x.size - 1)
    mid = np.interp(idx, np.arange(x.size), x)
    back = np.linspace(0.0, n_mid - 1.0, x.size)
    out = np.interp(back, np.arange(n_mid), mid)
    return clip(out)


def attack_echo(x, sr, delay_ms=80.0, gain=0.35):
    """单次延迟回声，模拟房间反射 / 二次翻录的早期反射。"""
    x = np.asarray(x, dtype=np.float64)
    d = int(sr * delay_ms / 1000.0)
    out = x.copy()
    out[d:] += gain * x[:-d]
    return clip(out / max(1.0, 1.0 + gain))


def attack_reverb(x, sr, t60=0.25):
    """用指数衰减白噪声冲激响应做卷积混响。"""
    x = np.asarray(x, dtype=np.float64)
    n = int(sr * t60)
    rng = np.random.default_rng(2)
    ir = rng.normal(0, 1, n) * np.exp(-6.9 * np.arange(n) / max(1, n))
    ir[0] = 1.0
    ir /= np.abs(ir).sum() / 8.0
    # 用 FFT 做卷积：60 s 音频 0.25 s 混响从 238 s 降到 1 s 以内（结果与 np.convolve 一致）
    n_fft = 1 << int(np.ceil(np.log2(x.size + ir.size - 1)))
    y = np.fft.irfft(np.fft.rfft(x, n_fft) * np.fft.rfft(ir, n_fft), n_fft)[: x.size]
    return clip(y / max(1.0, _rms(y) / _rms(x)))


def attack_crop(x, sr, seconds=1.0):
    """裁掉开头若干秒（破坏帧对齐，是论文方法的薄弱点）。"""
    return np.asarray(x, dtype=np.float64)[int(sr * seconds):].copy()


def attack_recapture(x, sr, snr_db=25.0):
    """模拟“外放 + 录音”（翻录）：扬声器低切、房间混响、录音底噪、重定量化。"""
    y = fft_filter(x, sr, lo=120.0, hi=min(16000.0, sr / 2 - 100))
    y = attack_reverb(clip(y), sr, t60=0.2)
    y = attack_noise(y, sr, snr_db=snr_db)
    return requantize(y, 16)


def attack_reverb_phys(x, sr, t60=0.25, wet=0.6):
    """物理归一化的卷积混响：Σir²=1（能量保持）+ 干湿混合。

    与 attack_reverb 的差别只有两处，但差 20 dB 量级：
    1) IR 归一化用 L2（Σir²=1）而不是 L1（Σ|ir|=8）。原版把噪声尾巴的
       L1 做到直达声的 7 倍，卷积后整体电平掉 22 dB，湿声反而主导——
       这不是“房间混响”，而是“把干声埋进 22 dB 的噪声尾”。
    2) 输出按 (x + wet*y)/(1+wet) 做干湿混合，wet=0.6 对应 DRR≈4.4 dB，
       接近 1 m 距离的室内录音。
    """
    x = np.asarray(x, dtype=np.float64)
    n = int(sr * t60)
    rng = np.random.default_rng(2)
    ir = rng.normal(0, 1, n) * np.exp(-6.9 * np.arange(n) / max(1, n))
    ir[0] = 1.0
    ir /= np.sqrt(np.sum(ir * ir))
    n_fft = 1 << int(np.ceil(np.log2(x.size + ir.size - 1)))
    y = np.fft.irfft(np.fft.rfft(x, n_fft) * np.fft.rfft(ir, n_fft), n_fft)[: x.size]
    return clip((x + float(wet) * y) / (1.0 + float(wet)))


def attack_recapture_phys(x, sr, snr_db=25.0, wet=0.6):
    """物理版“外放+录音”：扬声器低切 -> 能量归一混响 -> 底噪 -> 16 bit。

    与 attack_recapture 的区别仅在混响归一化（见 attack_reverb_phys）。
    """
    y = fft_filter(x, sr, lo=120.0, hi=min(16000.0, sr / 2 - 100))
    y = attack_reverb_phys(clip(y), sr, t60=0.2, wet=wet)
    y = attack_noise(y, sr, snr_db=snr_db)
    return requantize(y, 16)


# --------------------------------------------------------------------------
# 论文表 3 / 表 4 用到、原版没有的攻击（补齐对照用）
# --------------------------------------------------------------------------


def attack_time_scale_full(x, sr, speed):
    """真正的时间缩放：内容整体加快/放慢，时长随之改变（不恢复原长）。

    与 attack_time_scale 的区别：后者按作者确认的实验步骤把时长插值回原样，
    这里保留真实时长，因此 44 位同步块内部的漂移无法靠“对齐起点”补救，
    只能由提取端估计速度并重采样。作为超出论文协议的压力测试。
    """
    x = np.asarray(x, dtype=np.float64)
    n_out = max(2, int(round(x.size / float(speed))))
    idx = np.arange(n_out) * float(speed)
    idx = np.clip(idx, 0.0, x.size - 1)
    return clip(np.interp(idx, np.arange(x.size), x))


def attack_pitch_scale(x, sr, factor, nfft=1024, hop=256):
    """音高缩放：时长不变，频率轴按 factor 搬移（80% = 降低音高）。

    实现是逐帧 rfft → 频点重采样 → irfft 的重叠相加（无相位声码器，
    相位不连贯，听感发"金属声"，但对水印而言正是频率轴错位。）
    """
    x = np.asarray(x, dtype=np.float64)
    win = np.hanning(nfft)
    out = np.zeros(x.size + nfft)
    wsum = np.zeros(x.size + nfft)
    k = np.arange(nfft // 2 + 1)
    src = k / float(factor)
    for start in range(0, x.size, hop):
        seg = x[start:start + nfft]
        if seg.size < nfft:
            seg = np.pad(seg, (0, nfft - seg.size))
        spec = np.fft.rfft(seg * win)
        re = np.interp(src, k, spec.real, left=0.0, right=0.0)
        im = np.interp(src, k, spec.imag, left=0.0, right=0.0)
        out[start:start + nfft] += np.fft.irfft(re + 1j * im, nfft) * win
        wsum[start:start + nfft] += win ** 2
    y = out[: x.size] / np.maximum(wsum[: x.size], 1e-9)
    return clip(y / max(1.0, _rms(y) / _rms(x)))


def attack_time_stretch(x, sr, rate, nfft=2048, hop=512):
    """变速不变调（TSM）：时长按 1/rate 改变，音高基本不变。

    用固定分析帧 + 重叠相加实现（WSOLA 的简化版）：每个输出帧直接从输入
    的 rate 倍位置取一帧原始波形，因此帧内频率不被重采样，音高保持；
    帧间不做相似度搜索，会有轻微相位不连续，但足以作为论文所说的
    “变速不变调”攻击。rate > 1 变快/变短，rate < 1 变慢/变长。
    """
    x = np.asarray(x, dtype=np.float64)
    rate = float(rate)
    n_out = max(2, int(round(x.size / rate)))
    win = np.hanning(nfft)
    out = np.zeros(n_out + nfft)
    wsum = np.zeros(n_out + nfft)
    for start in range(0, n_out, hop):
        src = int(round(start * rate))
        seg = x[src:src + nfft]
        if seg.size < nfft:
            seg = np.pad(seg, (0, nfft - seg.size))
        out[start:start + nfft] += seg * win
        wsum[start:start + nfft] += win * win
    y = out[:n_out] / np.maximum(wsum[:n_out], 1e-9)
    return clip(y / max(1.0, _rms(y) / _rms(x)))


def attack_lossy(x, sr, kbps, nfft=1024, hop=256, nbins=64):
    """有损压缩的近似（替代 MP3 / AAC，环境里没有编码器）。

    做法：STFT → 按对数频率分 64 个频带 → 用"能量注水"把每帧的总比特
    分配到各频带（能量高的频带分到更多比特，类似 MP3 的心理声学分配）→
    每个频带按该比特数量化实部/虚部 → 逆变换重叠相加。
    与真实 MP3/AAC 相比它没有哈斯效应/掩蔽曲线，量化误差分布更"平均"，
    因此同等码率下比真编码器更狠，结果应视为上界而不是等价复现。
    """
    x = np.asarray(x, dtype=np.float64)
    win = np.hanning(nfft)
    out = np.zeros(x.size + nfft)
    wsum = np.zeros(x.size + nfft)
    edges = np.unique(np.round(np.logspace(0, np.log10(nfft // 2 + 1), nbins + 1)).astype(int))
    edges[-1] = nfft // 2 + 1
    bits_total = float(kbps) * 1000.0 * hop / float(sr)   # 每帧可用比特数
    for start in range(0, x.size, hop):
        seg = x[start:start + nfft]
        if seg.size < nfft:
            seg = np.pad(seg, (0, nfft - seg.size))
        spec = np.fft.rfft(seg * win)
        mag2 = np.abs(spec) ** 2
        band_e = np.array([mag2[edges[i]:edges[i + 1]].sum() + 1e-20
                           for i in range(edges.size - 1)])
        band_n = np.diff(edges).astype(float)
        # 注水：b_i = 0.5*log2(E_i/n_i) + c，∑ b_i = bits_total（只保留 b_i > 0 的频带）
        b = np.zeros_like(band_e)
        active = np.ones(band_e.size, dtype=bool)
        c = 0.0
        for _ in range(6):
            half = 0.5 * np.log2(band_e[active] / band_n[active])
            rest = bits_total - b[active].sum()
            c = rest / max(1, int(active.sum()))
            b_new = np.maximum(half + c, 0.0)
            b = np.zeros_like(band_e)
            b[active] = b_new
            new_active = b > 0.05
            if new_active.sum() == active.sum():
                break
            active = new_active if new_active.any() else np.ones_like(active)
        for i in range(edges.size - 1):
            lo, hi = edges[i], edges[i + 1]
            if hi <= lo:
                continue
            if b[i] <= 0.05:
                spec[lo:hi] = 0.0                 # 该频带被判为听不见 → 直接丢掉
                continue
            step = np.sqrt(band_e[i] / max(1.0, band_n[i])) / (2.0 ** b[i])
            sub = spec[lo:hi]
            spec[lo:hi] = (np.round(sub.real / step) + 1j * np.round(sub.imag / step)) * step
        out[start:start + nfft] += np.fft.irfft(spec, nfft) * win
        wsum[start:start + nfft] += win ** 2
    y = out[: x.size] / np.maximum(wsum[: x.size], 1e-9)
    return clip(y / max(1.0, _rms(y) / _rms(x)))

# --------------------------------------------------------------------------
# 攻击集合（名称 -> 可调用）
# --------------------------------------------------------------------------

ATTACKS = [
    ("无攻击", lambda x, sr: np.asarray(x, dtype=np.float64)),
    ("加噪 SNR20dB", lambda x, sr: attack_noise(x, sr, 20.0)),
    ("加噪 SNR15dB", lambda x, sr: attack_noise(x, sr, 15.0)),
    ("低通 4kHz", lambda x, sr: attack_lowpass(x, sr, 4000.0)),
    ("带通 300-3400Hz", lambda x, sr: attack_bandpass(x, sr, 300.0, 3400.0)),
    ("幅度 ×0.5", lambda x, sr: attack_gain(x, sr, 0.5)),
    ("幅度 ×2.0", lambda x, sr: attack_gain(x, sr, 2.0)),
    ("重定量化 8bit", lambda x, sr: attack_requantize(x, sr, 8)),
    ("重采样 22.05k", lambda x, sr: attack_resample(x, sr, 0.5)),
    ("抖动删点", lambda x, sr: attack_jitter(x, sr, 5000)),
    ("时间缩放 0.33%", lambda x, sr: attack_time_scale(x, sr)),
    ("真变速 80%(不恢复时长)", lambda x, sr: attack_time_scale_full(x, sr, 0.8)),
    ("变速不变调 80%", lambda x, sr: attack_time_stretch(x, sr, 0.8)),
    ("变速不变调 120%", lambda x, sr: attack_time_stretch(x, sr, 1.2)),
    ("回声 80ms", lambda x, sr: attack_echo(x, sr, 80.0, 0.35)),
    ("混响 T60=0.25s", lambda x, sr: attack_reverb(x, sr, 0.25)),
    ("模拟翻录 SNR25dB", lambda x, sr: attack_recapture(x, sr, 25.0)),
    ("裁剪 1s", lambda x, sr: attack_crop(x, sr, 1.0)),
]

# --------------------------------------------------------------------------
# 论文表 3 / 表 4 的攻击矩阵（补齐后与原文一致的部分）
# --------------------------------------------------------------------------

PAPER_ATTACKS = [
    ("无攻击", lambda x, sr: np.asarray(x, dtype=np.float64)),
    ("低通 8kHz", lambda x, sr: attack_lowpass(x, sr, 8000.0)),
    ("MP3 64kbps(近似)", lambda x, sr: attack_lossy(x, sr, 64.0)),
    ("MP3 128kbps(近似)", lambda x, sr: attack_lossy(x, sr, 128.0)),
    ("AAC 128kbps(近似)", lambda x, sr: attack_lossy(x, sr, 128.0)),
    ("抖动 1/10", lambda x, sr: attack_jitter(x, sr, 10)),
    ("抖动 1/100", lambda x, sr: attack_jitter(x, sr, 100)),
    ("抖动 1/1000", lambda x, sr: attack_jitter(x, sr, 1000)),
    # 论文/作者确认的口径：变速后先恢复原始时长，再做固定帧长分帧。
    ("时间缩放 80%", lambda x, sr: attack_time_scale(x, sr, 0.8)),
    ("时间缩放 90%", lambda x, sr: attack_time_scale(x, sr, 0.9)),
    ("时间缩放 110%", lambda x, sr: attack_time_scale(x, sr, 1.1)),
    ("时间缩放 120%", lambda x, sr: attack_time_scale(x, sr, 1.2)),
    ("音高缩放 80%", lambda x, sr: attack_pitch_scale(x, sr, 0.8)),
    ("音高缩放 90%", lambda x, sr: attack_pitch_scale(x, sr, 0.9)),
    ("音高缩放 110%", lambda x, sr: attack_pitch_scale(x, sr, 1.1)),
    ("音高缩放 120%", lambda x, sr: attack_pitch_scale(x, sr, 1.2)),
    ("模拟翻录 SNR25dB", lambda x, sr: attack_recapture(x, sr, 25.0)),
]

