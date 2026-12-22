"""
抗翻录攻击音频水印算法 —— 核心实现（嵌入 / 提取 / 评价指标）

复现论文:
    A novel audio watermarking algorithm against recapturing attack
    Multimedia Tools and Applications (2023) 82:18599-18616

依赖: 仅 numpy。DCT / DWT / 滤波全部自实现（运行环境无 scipy / pywt）。

算法概要（对应论文 §3 与 §4）:
    1. 音频按固定时长切帧，每帧再等分为 M = M1 + M2 个子片段；
    2. 前 M1 = 44 个子片段各嵌 1 bit 同步码（m 序列），做法是调整该子片段
       D 级 Haar 小波【近似系数】前后两半之和的大小关系（式3/4/5）；
    3. 后 M2 = 56 个子片段各嵌 1 bit 版权信息。每个子片段再等分成 3 个子段，
       分别计算 FDPS 特征（式1），量化中间子段的特征，使其相对两侧特征
       的“位于区间内 / 位于区间外”关系对应比特 0 / 1（式6/7/8）；
    4. 提取时在音频上滑动搜索同步码定位水印起点（匹配阈值 T，式10 统计检出率），
       再逐段读取版权比特并统计误码率（式11）。

与论文原文的参数偏离（均在代码中标注理由）:
    * 式(6) 的 lambda2：作者答疑确认 0 < lambda2 < 1 的理解正确，lambda2 = 0.5
      （区间正中，裕量最大）；5.2 节的 1.09 是绘图时与 lambda1 混淆的笔误。
    * 式(7) 的 lambda3 = 0.09 与 F 同量纲，是【绝对】偏移量，只加在
      max(F1,F3) 的上侧；作者明确“只要能达到约束目标，其他实现方式也可行”。
      但 0.09 在本文实现的 sqrt 口径（F≈0.2）下会把中间子段抬得过高：12 s
      语音实测 SNR 只有 7.4~8.0 dB，违反论文自己 SNR>20 dB 的要求。故默认按
      SNR>20 校准到 0.002；想复现论文原始数值可设 WM_LAMBDA3=0.09（接受 SNR
      大幅下降）。若改用无根号口径，lambda3 必须按平方关系换算，不能直接套用。
    * 式(2) 的指数：作者核对后确认原文排版漏掉了 (QF/F) 的平方项。式(1) 取
      F = sqrt(mean(log2(d^2+lambda)))，反解应为 (QF/F)^2；本实现默认 sqrt 口径，
      并在 fdps_quantize / embed_msg_bit 中统一按平方指数迭代。
    * 式(4)(5) 在 SC1 与 SC2 异号时比例因子为负, 会把系数整体反相。
      本实现优先按论文思路缩放一半的近似系数，异号时退化为改缩放另一半，
      再退化时给该半段加一个极小的直流偏置。
"""

from __future__ import annotations

import os
import wave
from dataclasses import dataclass

import numpy as np

# ==========================================================================
# 一、基础变换（DCT / Haar 小波）
# ==========================================================================


def dwt_haar(x, level=2):
    """D 级 Haar 小波分解。

    返回 (近似系数 a, [d_level, ..., d_1])，采用正交归一化 (1/sqrt(2))，
    因此与论文中 “近似系数” 的符号与相对大小一致。
    """
    a = np.asarray(x, dtype=np.float64).copy()
    details = []
    for _ in range(level):
        if a.size % 2:                       # 长度奇数时补一个样本，逆变换后截断
            a = np.concatenate([a, a[-1:]])
        even, odd = a[0::2], a[1::2]
        details.append((even - odd) / np.sqrt(2.0))   # 细节系数
        a = (even + odd) / np.sqrt(2.0)               # 近似系数
    return a, details


def idwt_haar(a, details, target_len=None):
    """dwt_haar 的逆变换。"""
    for d in reversed(details):
        even = (a + d) / np.sqrt(2.0)
        odd = (a - d) / np.sqrt(2.0)
        out = np.empty(2 * d.size)
        out[0::2] = even
        out[1::2] = odd
        a = out
    if target_len is not None:
        a = a[: int(target_len)]
    return a


_DCT_MATRIX_CACHE = {}


def dct_matrix(n):
    """正交 DCT-II 矩阵（行 = 频率索引 k），缓存复用。"""
    m = _DCT_MATRIX_CACHE.get(n)
    if m is None:
        k = np.arange(n).reshape(-1, 1)          # 频率
        t = np.arange(n).reshape(1, -1)          # 时间
        m = np.cos(np.pi * (2 * t + 1) * k / (2.0 * n)) * np.sqrt(2.0 / n)
        m[0, :] = np.sqrt(1.0 / n)
        m.flags.writeable = False
        _DCT_MATRIX_CACHE[n] = m
    return m


def dct(x):
    return dct_matrix(len(x)) @ np.asarray(x, dtype=np.float64)


# ==========================================================================
# 二、FDPS 特征（论文式 1 / 式 2）
# ==========================================================================

FDPS_LAMBDA = 1.02
# FDPS_GAIN 是 DCT 前的额外增益，默认 1.0：read_audio 先把 16-bit PCM /32768
# 到 [-1,1]，embed/extract 再把整段归一到 RMS=0.1，DCT 直接在这个浮点尺度上算。
# 论文 λ=1.02 的绝对尺度没有完全说明；试过 gain=32768 把特征推到“能量主导”的
# 对数区，20 dB 加噪下 BER 0.54，故保持 gain=1 的“λ 主导”区。Fig.5 的 F∈[0.01,0.06]
# 与本实现 F≈0.2 不在同一绝对尺度，比较时只看相对关系。
FDPS_GAIN = float(os.environ.get("WM_FDPS_GAIN", "1.0"))

# 式(1) 口径：作者答疑确认原文 F = sqrt((1/L) * sum log2(|d|^2+lambda)) 是有根号的，
# 式(2) 排版时漏掉了 (QF/F) 的平方。故默认启用 sqrt 口径，式(2) 指数用 (QF/F)^2。
# 置 WM_FDPS_SQRT=0 可退回旧的“无根号 + 线性指数”口径做 A/B；两种口径数学等价，
# 但 F 的量级差一个平方关系，所有阈值/lambda3 都不能混用。
USE_SQRT_FDPS = os.environ.get("WM_FDPS_SQRT", "1") == "1"


def _fdps_reduce(log2_mean):
    """把 (1/L)*sum log2(|d|^2+lambda) 压成标量特征：默认开方（论文式1）。"""
    return float(np.sqrt(log2_mean)) if USE_SQRT_FDPS else log2_mean


def _fdps_exponent(target, f):
    """式(2) 的幂指数：sqrt 口径为 (QF/F)^2，无根号口径为 QF/F。"""
    ratio = target / max(f, 1e-9)
    return ratio * ratio if USE_SQRT_FDPS else ratio


# FDPS 特征不是幅度不变的：整体增益 c 会让 F 从 log2(λ+E) 变成 log2(λ+c²E)，
# 在 λ 主导时 F 的组间差距按 c² 压缩，提取侧就判不出原来的大小关系。
# 因此同一套特征必须放在“统一的幅度参考”上算：嵌入端与提取端都先把整段音频
# 归一到 REF_RMS，处理完再还原原响度。这样幅度 ×0.5 / ×2.0 这类攻击自动免疫。
REF_RMS = 0.1


def rms_normalize(x):
    """把整段音频缩放到固定 RMS，返回 (归一化后的信号, 还原原响度所需的倍数)。"""
    x = np.asarray(x, dtype=np.float64)
    rms = float(np.sqrt(np.mean(x * x) + 1e-30))
    scale = REF_RMS / rms
    return x * scale, 1.0 / scale

def fdps_feature(seg, lam=FDPS_LAMBDA, gain=FDPS_GAIN):
    """式(1): F = sqrt((1/L) * sum_l log2(|d(l)|^2 + lambda))，d 为 DCT 系数。

    默认 sqrt 口径；WM_FDPS_SQRT=0 时退化为无根号的 (1/L)*sum log2(...)。
    """
    d = dct(seg) * gain
    return _fdps_reduce(float(np.mean(np.log2(d * d + lam))))


def fdps_quantize(seg, target_feature, lam=FDPS_LAMBDA, iters=4, gain=FDPS_GAIN):
    """按式(2) 把 seg 的 FDPS 特征量化到 target_feature 附近。

    式(2): qd(l) = sign(d(l)) * sqrt( (|d(l)|^2 + lambda)^((QF/F)^2) - lambda )

    指数是 (QF/F)^2 而不是 QF/F：式(1) 的 F 开过根号，作者确认原文排版漏了平方。
    由于式(2) 只是把“平均对数”按比例缩放，一次映射不能精确命中目标，
    这里迭代若干次（每次用当前实际特征重新算指数）尽量收敛到 |F'-QF| < 1e-6；
    近零系数被裁剪时可能停在 1e-3 量级，迭代本身不改变算法形式，只是让
    式(6)(7) 指定的 QF 尽量被写到信号里。
    """
    mtx = dct_matrix(len(seg))
    cur = np.asarray(seg, dtype=np.float64).copy()
    f = fdps_feature(cur, lam, gain)
    for _ in range(int(iters)):
        if abs(f - target_feature) < 1e-9:
            break
        ratio = _fdps_exponent(target_feature, f) if abs(f) > 1e-9 else 1.0
        d = (mtx @ cur) * gain
        base = d * d + lam
        # base >= lambda > 0, 但当 ratio 偏离 1 时 base^ratio 可能小于 lambda,
        # 开方前必须裁剪到 0, 否则出现 NaN（旧实现的 RuntimeWarning 即此原因）;
        # 系数在 16-bit 幅度域下 |d|^2 远大于 lambda, 该裁剪几乎不触发。
        g = np.maximum(np.power(base, ratio) - lam, 0.0)
        cur = mtx.T @ (np.sign(d) * np.sqrt(g) / gain)
        f = fdps_feature(cur, lam, gain)
    return cur, f


# ==========================================================================
# 三、参数
# ==========================================================================


@dataclass
class WatermarkParams:
    # 音频与分段（对应论文 §5.1 的实验设定）
    sr: int = 44100
    frame_seconds: float = 4.0
    sync_len: int = 44                    # M1：同步码比特数
    # 实际使用的同步码位数（0 = 用满 sync_len）。同步码是 m 序列，取前 k 位仍然是伪随机的；
    # 少用的位对应的子段完全不动，直接省下嵌入失真。k 变小后判决门限按 k/sync_len 等比缩。
    sync_code_len: int = int(os.environ.get("WM_SYNC_CODE_LEN", "0"))
    msg_len: int = 56                     # M2：版权信息比特数
    # D 级 DWT 的级数。论文全文只写 “D 级”，作者答疑也未给具体数值，
    # 只举例说明“1024 点先 2 阶分成 512/512，再对 512 做 1 阶得到 256+256”。
    # 这里仍取 D = 1，但依据要写清楚：
    #   1) 式(3) 的求和上限 N/(2M) = 882 等于 D=1 近似系数的全长，但算法
    #      把近似系数再分前后两半（各 441）比较，882 不能当“每半上限”；
    #      作者答疑未直接给 D，只举例 1024→512/512→256+256；
    #   2) 整除性：1764/2 = 882，882/2 = 441，D=1 可干净对半；
    #      D=2 得到 441（奇数），对半切必须丢掉/补齐 1 个系数；
    #   3) 实测 D=1 与 D=2 的 SNR 差 0.01 dB、同步码平均汉明距离完全相同，
    #      D=1 无损失。
    dwt_level: int = 1                    # 1764 -> 882（近似） -> 441 + 441（前后两半）

    # FDPS
    lam_fdps: float = FDPS_LAMBDA

    # 同步码量化（替代式4/5 的比例因子，见文件头说明）
    # 0.94 是论文值，但只给出 6% 的相对裕量；变调（尤其 120%）后同步相关峰会被抹平，
    # 盲搜会锁到错误起点（实测 P 掉到 0.2、BER 0.68）。压到 0.80 后 60 s 谐波上
    # 三个种子 × 音高 80%/120% 共 6 个场景全部精确锁到 s=0、BER=0，代价 SNR −2 dB。
    sync_lambda1: float = float(os.environ.get("WM_SYNC_LAMBDA1", "0.94"))  # 论文式(4)(5) 的 lambda1，用作前后两半的强度差
    msg_band: tuple = (200.0, 4000.0)     # 版权位 FDPS 统计所用的子带（Hz）
    sync_max_scale: float = 2.5           # 缩放倍数上限，防止突变

    # ---- 改进实验开关（默认全关 → 与论文口径逐位一致）----
    # 主动扩裕量：把 F2 到判决边界的距离推到 msg_margin（与 F 同量纲）。
    #   bit0: F1/F3 相对 F2 对称推开 ±M（F2 停在区间正中，裕量最大）；
    #   bit1: 只把 F2 推到边界外 M（不动 F1/F3，改动量最小）。
    # 0 = 关闭，走原来的“关系对了就不动”逻辑。判决裕量小是音高/翻录失败的根因
    # （time3 的 |F1-F3| 中位只有 1e-3 量级），这个开关直接把裕量做成可调量。
    msg_margin: float = float(os.environ.get("WM_MSG_MARGIN", "0.0"))
    msg_gain_cap: float = float(os.environ.get("WM_MSG_GAIN_CAP", "0.35"))

    # 版权位特征量化（见文件头对 lambda2 / lambda3 的说明）
    pos_between: float = 0.5              # bit0: F2 = Fmin + pos_between * (Fmax - Fmin)
    # bit1 的绝对偏移量，与 F 同量纲；论文写 0.09，作者确认它是绝对量。
    # 但 0.09 在本文的 sqrt 口径（F≈0.2）下会把中间子段抬得过高：12 s 语音
    # 实测 SNR 只有 7.4~8.0 dB，直接违反论文自己 SNR>20 dB 的要求。作者也明确
    # “只要能达到约束目标，其他实现方式可行”，故默认按 SNR>20 校准到 0.002；
    # 想复现论文原始数值可设 WM_LAMBDA3=0.09（需接受 SNR 大幅下降）。
    lambda3: float = float(os.environ.get("WM_LAMBDA3", "0.002"))
    # 兼容旧脚本：无根号口径或 lambda3 <= 0 时退回“相对 gap 的裕量”旧口径。
    pos_outside: float = 0.2
    # 论文式(6)(7) 的第二行是“已经满足则保持原值”。本实现照此只在“关系不对”或
    # “虽然对但离边界太近”时才量化：bit0 要求 F2 落在区间内且距两端至少
    # pos_keep0 * gap，bit1 要求 F2 高出上边界至少 lambda3（sqrt 口径）。
    # 阈值放宽 → 改动更少、SNR 更高；收紧 → 裕量更大、更抗攻击。
    pos_keep0: float = 0.25

    # 同步码搜索（论文 §4.3.1）
    # 论文给 T = 21，但 44 位里容 21 位错等于把门限设在硬币中点：
    # P(Bin(44,0.5) <= 21) = 0.44，实测随机起点 40.9% 会“命中”，没有鉴别力。
    # 这里收紧到 12（单点误检 1.8e-3，连续三帧误检 6e-9），并配合“最早命中 + 连续帧校验”。
    sync_threshold: int = 12
    sync_frames_required: int = 3         # 定位时要求连续几帧都达标
    # 采样级对位精修（见 refine_offset 的说明）
    refine_align: bool = True             # 是否在同步码定位后做采样级精修
    refine_window: int = 120              # 精修搜索半宽（采样点）；实测锁点只比真网格早 9–28 点
    refine_band: float = 0.02             # 量化痕迹软判据的宽度：1 − |min(e1/e2, e2/e1) − λ1| / band
    sync_split: bool = os.environ.get("WM_SYNC_SPLIT", "0") == "1"
    refine_score_min: float = 0.45        # 峰值不低于此数才认（混响等水面平的情形不动）
    refine_score_gain: float = 0.05       # 且相对原位置至少改善这么多
    # 精修要用“跨帧统计”才能把极小点压到真网格上，实测 2–3 帧的短片段反而会被带偏
    # （12 s 真实音频上裁剪案例精修后 BER 0.57）。少于该帧数时不做精修。
    refine_min_frames: int = 6
    refine_frames: bool = True          # 逐帧微调（吸收帧间漂移，见 refine_frame_offsets）
    frame_refine_window: int = 96

    # 缩放因子估计（论文没有这一步，但不做就完全扛不住时间缩放）
    # 同步块在 attacked 信号里的间距 = 帧长 / 速度，所以量出相邻同步块的间距就能
    # 反推它被拉伸/压缩了多少；把信号重采样回原速再提取，帧网格重新对齐。
    scale_estimate: bool = True
    scale_min_change: float = 0.002       # 速度偏差小于 0.2% 视为没缩放（避免无谓重采样）
    # 同步码在锁点处“满血”时不必做缩放估计：任何 ≥0.2% 的真实变速都会把 44 位
    # 同步码打散（实测 0.33% 变速时逐帧汉明最小 7、中位 21），所以 ham 很小时
    # 估计必然返回 1.0，白花 ~4 倍时间。这一守卫只影响耗时，不影响任何判决。
    scale_skip_ham: int = 2


    @property
    def bits_per_frame(self):
        return self.sync_len + self.msg_len

    @property
    def frame_len(self):
        return int(round(self.sr * self.frame_seconds))

    @property
    def sub_len(self):
        return self.frame_len // self.bits_per_frame

    @property
    def sub_sub_len(self):
        return self.sub_len // 3


# ==========================================================================
# 四、辅助函数
# ==========================================================================


def msg_groups(n, sr=44100, band=(200.0, 4000.0)):
    """把一段 DCT 系数按下标交错分成 3 组，分别给出 F1 / F2 / F3。

    两点设计：
    * 交错（i::3）而不是切块：三组覆盖同样的频段、能量分布一致，F1/F3 的差异
      (gap) 才小，翻转 F2 关系的代价才低（连续切块时 gap 中位 0.54，块 SNR 仅 11.9 dB；
      交错后 gap 中位 0.076，块 SNR 23.8 dB）；
    * 只取 200~4000 Hz 子带：式(1) 是对数平均，结果被幅值极小的系数主导，
      直流/高频那些接近 0 的系数一遇到加噪、滤波就会大幅变化，把特征关系冲掉
      （实测全带低通 4 kHz 的 BER 达 0.52，限制到该子带后降到 0.18，失真也更小）。
    """
    i0 = max(1, int(round(band[0] * n / (sr / 2.0))))
    i1 = max(i0 + 6, int(round(band[1] * n / (sr / 2.0))))
    return [np.arange(i0 + i, min(i1, n), 3) for i in range(3)]


def group_fdps(d, idx, lam=FDPS_LAMBDA):
    """在给定 DCT 系数子集上按式(1) 计算 FDPS 特征。"""
    v = d[idx]
    return _fdps_reduce(float(np.mean(np.log2(v * v + lam))))


def msg_third_len(n):
    """论文口径下 3 个连续时间子段各自的长度（1764 -> 588）。"""
    return max(1, int(n) // 3)


def msg_features(seg, lam=FDPS_LAMBDA):
    """返回 (F1, F2, F3)：子片段切成 3 个连续时间子段，各自 DCT 后按式(1) 算特征。

    这是论文 §4.2 的原口径（时域三分，与频率坐标无关）。整段 DCT 按 i::3 交错分
    3 组（msg_groups 的口径）在变调下会被整体平移，实测更差，故不再作为可选路径；
    msg_groups / group_fdps 仅作为内部对照字段保留。
    """
    seg = np.asarray(seg, dtype=np.float64)
    n3 = msg_third_len(seg.size)
    return tuple(fdps_feature(seg[i * n3:(i + 1) * n3], lam) for i in range(3))


def generate_m_sequence(length=44, degree=6, taps=(6, 5)):
    """用线性反馈移位寄存器 (LFSR) 生成 m 序列并截取/平铺到指定长度。

    严格意义上的 m 序列长度只能是 2^n - 1，论文的 44 位并非完整周期，
    因此这里用 6 级 LFSR（周期 63）产生后平铺截取，与论文“m 序列”的用法等价。
    """
    state = [1] * degree
    seq = []
    for _ in range((1 << degree) - 1):
        seq.append(state[-1])
        fb = 0
        for t in taps:
            fb ^= state[t - 1]
        state = [fb] + state[:-1]
    seq = np.asarray(seq, dtype=np.int8)
    return np.resize(seq, int(length))


def text_to_bits(text, n_bits):
    """把字符串编码成定长比特序列（UTF-8 → 比特，不足补 0，超出截断）。"""
    data = text.encode("utf-8")
    bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
    out = np.zeros(int(n_bits), dtype=np.int8)
    m = min(bits.size, out.size)
    out[:m] = bits[:m]
    return out


def bits_to_text(bits):
    """比特序列 → 字符串（按 8 位分组，丢弃末尾不完整字节）。"""
    b = np.asarray(bits, dtype=np.uint8)
    n = (b.size // 8) * 8
    if n == 0:
        return ""
    return np.packbits(b[:n]).tobytes().decode("utf-8", errors="replace")


# --------------------------------------------------------------------------
# 评价指标（论文式 9 / 10 / 11）
# --------------------------------------------------------------------------


def calculate_snr(original, processed):
    """式(9):  SNR = 10 * lg( sum(a^2) / sum((a - a')^2) )  [dB]"""
    a = np.asarray(original, dtype=np.float64)
    b = np.asarray(processed, dtype=np.float64)
    noise = np.sum((a - b) ** 2)
    if noise <= 1e-20:
        return float("inf")
    return float(10.0 * np.log10(np.sum(a * a) / noise))


def calculate_ber(original_bits, extracted_bits):
    """式(11): BER = (1/M) * sum( w_m XOR w'_m )"""
    a = np.asarray(original_bits, dtype=np.int8)
    b = np.asarray(extracted_bits, dtype=np.int8)
    n = min(a.size, b.size)
    if n == 0:
        return 1.0
    return float(np.count_nonzero(a[:n] != b[:n]) / n)


def calculate_detection_rate(detected, total):
    """式(10): P = Ns' / Ns （同步码检出率）"""
    return float(detected / total) if total else 0.0


# --------------------------------------------------------------------------
# WAV 读写
# --------------------------------------------------------------------------


def read_audio(file_path):
    with wave.open(file_path, "rb") as wav:
        n_channels, sampwidth, framerate, n_frames = wav.getparams()[:4]
        raw = wav.readframes(n_frames)
    if sampwidth != 2:
        raise ValueError("只支持 16-bit WAV")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)
    return data, framerate


def write_audio(file_path, audio, sr):
    data = np.clip(np.asarray(audio, dtype=np.float64), -1.0, 1.0)
    pcm = np.round(data * 32767.0).astype(np.int16)
    with wave.open(file_path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(int(sr))
        wav.writeframes(pcm.tobytes())


# ==========================================================================
# 五、嵌入器
# ==========================================================================


class AudioWatermarkEmbedder:
    def __init__(self, params=None, sync_bits=None):
        self.p = params or WatermarkParams()
        self.sync_bits = (generate_m_sequence(self.p.sync_len)
                          if sync_bits is None else np.asarray(sync_bits, dtype=np.int8))
        expected = self.p.sub_len * (2 ** self.p.dwt_level)
        if self.p.sub_len % 3 != 0:
            raise ValueError(
                "子片段长度 %d 不能被 3 整除，无法划出 3 个子段；"
                "请调整 frame_seconds / 比特数" % self.p.sub_len)
        assert self.p.sub_len % (2 ** self.p.dwt_level) == 0, expected

    # ---------------- 同步码：式(3)(4)(5) ----------------
    def embed_sync_bit(self, sub, bit):
        """式(3)(4)(5): 调整 D 级近似系数前后两半的强弱关系。

        式(3) 原文是 SC = Σ|ac_l|（绝对值求和，恒正），所以 SC 不会因正负相消而塌陷，
        式(4)(5) 的 SC①/SC② 比值稳定在 1 附近，λ1 = 0.94 正好给出“略低于另一半”。
        与原文一致：两式都只把“过强”的那一半压下来（乘 < 1 的因子，只降不升）——
        式(4) 压前一半到 λ1·SC②，式(5) 压后一半到 λ1·SC①。
        唯一放宽：bit 1 的触发条件由原文的“SC① < SC②”收紧为“e2 > λ1·e1”（裕量不足即改），
        好让判决边界两侧都留出 (1-λ1) 的相对裕量；动作仍是压后一半，不放大任何一半。
        """
        a, details = dwt_haar(sub, self.p.dwt_level)
        half = a.size // 2
        e1 = float(np.sum(np.abs(a[:half])))
        e2 = float(np.sum(np.abs(a[half:2 * half])))
        lam1 = self.p.sync_lambda1              # 论文 lambda1 = 0.94

        split = bool(getattr(self.p, "sync_split", False))
        if int(bit) == 0:                       # 式(4): 需要 e1 <= lambda1 * e2 < e2
            target = lam1 * e2
            if e1 > target:                     # 过强的是前一半 → 压前一半（可选：抬后一半）
                if e1 <= 1e-20:
                    # 前一半近乎静音：没有可缩的量，直接给常量把 |ac| 之和撑起来
                    a[:half] = target / half
                elif split:
                    a[:half], a[half:2 * half] = self._split_scale(
                        a[:half], a[half:2 * half], e1, e2, lam1)
                else:
                    factor = float(np.clip(target / e1,
                                           1.0 / self.p.sync_max_scale, 1.0))
                    a[:half] = a[:half] * factor
        else:                                   # 式(5): 需要 e2 <= lambda1 * e1 < e1
            target = lam1 * e1
            if e2 > target:                     # 过强的是后一半 → 压后一半（可选：抬前一半）
                if split:
                    a[half:2 * half], a[:half] = self._split_scale(
                        a[half:2 * half], a[:half], e2, e1, lam1)
                else:
                    factor = float(np.clip(target / max(e2, 1e-20),
                                           1.0 / self.p.sync_max_scale, 1.0))
                    a[half:2 * half] = a[half:2 * half] * factor
        return idwt_haar(a, details, target_len=sub.size)

    def _split_scale(self, strong, weak, es, ew, lam1):
        """把 r 从 ew/es 拉到 lam1，代价 (Δ|a|)² 在强/弱两半上做拉格朗日最优分摊。

        约束 (1−b)·es = lam1·(1+a)·ew，最小化 a² + b²（a 抬弱半、b 压强半，均取正）。
        解得 b = (1 − lam1·q)/(1 + lam1²q²)，a = lam1·q·b，q = ew/es。
        上限仍受 sync_max_scale 约束（强半最多压到 1/max_scale，弱半最多放大 max_scale 倍）。
        """
        q = float(ew) / max(float(es), 1e-20)
        s = 1.0 - lam1 * q
        if s <= 0.0:
            return strong, weak
        den = 1.0 + lam1 * lam1 * q * q
        b = s / den                       # 强半的压缩比例
        aa = lam1 * q * b                 # 弱半的放大量
        cap = float(self.p.sync_max_scale)
        f_strong = 1.0 - b
        f_weak = 1.0 + aa
        f_strong = max(f_strong, 1.0 / cap)
        # 强半被上限卡住时，弱半补足所需比值：强/弱 = lam1 → 弱 = 强 / lam1
        need = float(es) * f_strong / (lam1 * max(float(ew), 1e-20))
        f_weak = min(max(need, 1.0), cap)
        return strong * f_strong, weak * f_weak

    # ---------------- 版权位：式(6)(7)(8) ----------------
    def embed_msg_bit(self, sub, bit):
        """式(6)(7)(8): 用三段 FDPS 特征的大小关系承载 1 bit。

        msg_margin=0 走论文原口径（只把 F2 挪到“刚够越过判定边界”，见
        _embed_msg_bit_time3）；msg_margin>0 走主动扩裕量（见 _embed_msg_bit_feat）。
        曾经还有一条“整段 DCT 按 i::3 交错分 3 组（freq3）”的备选，它的分组绑死在
        频率轴上，变调/频率搬移时三组特征整体平移，实测音高 80%/110% 都劣于时域
        三分，已删除，只保留这一个口径。
        """
        if float(self.p.msg_margin) > 0.0:
            return self._embed_msg_bit_feat(sub, bit)
        return self._embed_msg_bit_time3(sub, bit)

    @staticmethod
    def _solve_gain(d, target, cap, lam=FDPS_LAMBDA):
        """二分求整段增益 g，使该段的 FDPS 特征等于 target。

        λ 主导区里 d² << λ，F ≈ sqrt(mean(d²)/λ) 是 g 的单调增函数，二分必然收敛；
        比式(2) 的幂映射更直接：幂映射要迭代十几轮才收敛到 1e-6，而且会改变系数
        的相对形状，这里只做整体缩放（等价于改该段的响度），失真是可控的。
        """
        d = np.asarray(d, dtype=np.float64)
        lo, hi = 1.0 - cap, 1.0 + cap

        def F(g):
            v = d * g
            return _fdps_reduce(float(np.mean(np.log2(v * v + lam))))

        if F(lo) >= target:
            return lo
        if F(hi) <= target:
            return hi
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if F(mid) < target:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def _embed_msg_bit_feat(self, sub, bit):
        """按 msg_margin 指定的目标改造 F1/F2/F3（lean/robust 预设走这条路径）。

        bit0: 把 F1/F3 相对 F2 对称推到 f2 ∓ M，F2 停在区间正中，判决裕量最大；
        bit1: 只把 F2 推到 fmax+M 或 fmin-M（不动 F1/F3，改动量最小）。
        为什么不用“给 gap 设下限”造裕量：目标点会被推到真实区间之外，而读取端比的仍是
        真实的 F2 与 F1/F3，干净信号 BER 立刻崩到 0.64（实测）；只能真的把 F1/F3 推开。
        """
        n3 = msg_third_len(sub.size)
        if n3 <= 0 or sub.size < 3 * n3:
            return sub.copy()
        cap = max(0.0, float(self.p.msg_gain_cap))
        M = float(self.p.msg_margin)
        lam = float(self.p.lam_fdps)
        mtx = dct_matrix(n3)
        ds = [(mtx @ sub[i * n3:(i + 1) * n3]) * FDPS_GAIN for i in range(3)]
        f = [fdps_feature(sub[i * n3:(i + 1) * n3], lam) for i in range(3)]
        f1, f2, f3 = f
        fmin, fmax = min(f1, f3), max(f1, f3)
        if int(bit) == 0:
            tgt = [f2 - M, f2, f2 + M]
        else:
            up = (fmax + M) - f2
            dn = f2 - (fmin - M)
            tgt = [f1, (fmax + M) if up <= dn else (fmin - M), f3]
        out = sub.copy()
        for i in range(3):
            if abs(tgt[i] - f[i]) <= 1e-9:
                continue
            g = self._solve_gain(ds[i], tgt[i], cap, lam)
            if g == 1.0:
                continue
            out[i * n3:(i + 1) * n3] = mtx.T @ (ds[i] * g / FDPS_GAIN)
        return out

    def _embed_msg_bit_time3(self, sub, bit):
        """论文 §4.2 的原口径：子片段切成 3 个连续时间子段，量化中间那段的 FDPS 特征。

        与 freq3 口径相比，这里的三组特征来自“时域的相邻三段”，与频率坐标无关，
        因此频率搬移（变调）不会把三组的相对大小关系整体搅乱。
        代价是相邻时间子段之间 gap 更小（sqrt 口径中位约 1e-3），翻转关系
        需要的相对改动反而更小，但真实裕量也小，小扰动更容易翻位。
        """
        sub = np.asarray(sub, dtype=np.float64)
        n3 = msg_third_len(sub.size)
        if n3 <= 0 or sub.size < 3 * n3:
            return sub.copy()
        out = sub.copy()
        f1, f2, f3 = [fdps_feature(sub[i * n3:(i + 1) * n3]) for i in range(3)]

        fmin, fmax = min(f1, f3), max(f1, f3)
        gap = fmax - fmin
        if int(bit) == 0:
            # 式(6): QF = min(F1,F3) + 0.5*|F1-F3|，落在区间正中。
            keep = self.p.pos_keep0 * gap
            lo_i, hi_i = fmin + keep, fmax - keep
            if lo_i <= f2 <= hi_i:
                return out
            target = fmin + self.p.pos_between * (fmax - fmin)
        else:
            # 式(7): 绝对偏移 lambda3，取上下两侧中离当前 F2 更近的一侧。
            if USE_SQRT_FDPS and self.p.lambda3 > 0:
                lo_o, hi_o = fmin - self.p.lambda3, fmax + self.p.lambda3
            else:
                keep = self.p.pos_outside * gap
                lo_o, hi_o = fmin - keep, fmax + keep
            if f2 <= lo_o or f2 >= hi_o:
                return out
            target = lo_o if (f2 - lo_o) <= (hi_o - f2) else hi_o
        if abs(target - f2) < 1e-9:
            return out
        # 式(2) 把中间子段的特征搬到 target（对该子段的全部 DCT 系数做幂映射）。
        # 这里必须“搬到位再验一遍”：time3 的 gap 常只有 1e-4 量级，而式(2) 的幂映射
        # 迭代 6 次只能收敛到 5e-5（实测），残差足以把 F2 顶出区间 —— 表现为干净音频上
        # 每帧固定错 1~2 位、且全是“该读 0 却读成 1”。故迭代提到 20 次并做回代校验。
        def _ok(f):
            # 验收标准就用提取端的判决式 (f2-f1)*(f2-f3) > 0，不要用 keep 裕量——
            # 落在区间内、只是没到 keep 深度的解其实读得对，用严格裕量会把它们误判为失败。
            if int(bit) == 0:
                return fmin < f < fmax
            # 提取端判决是 (f2-f1)*(f2-f3) > 0，恰好等于边界时读成 0，
            # 所以 bit1 的验收必须是严格大于，不能把 f == fmax 当成通过。
            return f < fmin or f > fmax

        # 迭代 20 次把残差压到 1e-6 量级（6 次只有 5e-5，而 time3 的 gap 常只有 1e-4）。
        # 仍不达标时只做一次“往区间深处挪 gap/5”的补救，不允许把目标往区间外推 ——
        # 试过按残差外推，目标会发散、把子片段改坏（SNR 掉 20 dB 以上）。
        base = sub[n3:2 * n3]
        side_out = -1 if target < fmin else 1
        best = None
        for k in range(2):
            chunk, _f = fdps_quantize(base, target, iters=20)
            got = fdps_feature(chunk)
            if _ok(got):
                best = chunk
                break
            if best is None:
                best = base            # 第一轮失败就先按“原样不动”兜底
            if k == 0:
                step = 0.2 * gap
                target = target + step if got < target else target - step
                if int(bit) == 0:      # bit0 的目标必须留在 (fmin, fmax) 内
                    eps = max(1e-9, 0.05 * gap)
                    target = min(max(target, fmin + eps), fmax - eps)
                else:                  # bit1 的目标必须继续留在原来那一侧的外面
                    margin = (0.5 * self.p.lambda3
                              if USE_SQRT_FDPS and self.p.lambda3 > 0
                              else 0.5 * self.p.pos_outside * gap)
                    if side_out < 0:
                        target = min(target, fmin - margin)
                    else:
                        target = max(target, fmax + margin)
        out[n3:2 * n3] = best
        return out

    # ---------------- 整段嵌入 ----------------
    def embed(self, audio, msg_bits):
        audio = np.asarray(audio, dtype=np.float64)
        msg_bits = np.asarray(msg_bits, dtype=np.int8)
        if msg_bits.size != self.p.msg_len:
            raise ValueError("版权比特数应为 %d，实际 %d" % (self.p.msg_len, msg_bits.size))

        audio, restore = rms_normalize(audio)   # 统一幅度参考（见 REF_RMS 说明）
        out = audio.copy()
        n_frames = audio.size // self.p.frame_len
        if n_frames == 0:
            raise ValueError("音频太短，至少需要 %.1f 秒" % self.p.frame_seconds)

        sync_k = int(self.p.sync_code_len or self.p.sync_len)
        for k in range(n_frames):
            base = k * self.p.frame_len
            frame = out[base:base + self.p.frame_len]
            for i in range(sync_k):
                s = i * self.p.sub_len
                frame[s:s + self.p.sub_len] = self.embed_sync_bit(
                    frame[s:s + self.p.sub_len], int(self.sync_bits[i]))
            for j in range(self.p.msg_len):
                i = self.p.sync_len + j
                s = i * self.p.sub_len
                frame[s:s + self.p.sub_len] = self.embed_msg_bit(
                    frame[s:s + self.p.sub_len], int(msg_bits[j]))
            out[base:base + self.p.frame_len] = frame
        return out * restore


# ==========================================================================
# 六、提取器
# ==========================================================================


class AudioWatermarkExtractor:
    def __init__(self, params=None, sync_bits=None):
        self.p = params or WatermarkParams()
        self.sync_bits = (generate_m_sequence(self.p.sync_len)
                          if sync_bits is None else np.asarray(sync_bits, dtype=np.int8))

    # ---------------- 同步码比特读取（向量化） ----------------
    def _sync_bits_at(self, sig, start):
        """从 sig[start:] 读出 sync_len 个同步比特。

        子片段做 D 级 Haar 后近似系数 = 连续 2^D 个样本之和（差常数因子），
        所以可以直接 reshape + sum 一次算出全部比特，无需逐段做 DWT。
        """
        n, L = self._sync_k(), self.p.sub_len
        g = 2 ** self.p.dwt_level
        end = start + n * L
        if start < 0 or end > sig.size:
            return None
        block = sig[start:end].reshape(n, L // g, g).sum(axis=-1)
        half = block.shape[1] // 2
        # 式(3)：SC = Σ|ac_l|（绝对值求和），不是带符号求和
        e1 = np.sum(np.abs(block[:, :half]), axis=1)
        e2 = np.sum(np.abs(block[:, half:2 * half]), axis=1)
        return (e1 >= e2).astype(np.int8)

    def _sync_k(self):
        """实际生效的同步码位数（考虑 sync_code_len 覆盖）。"""
        return int(self.p.sync_code_len or self.p.sync_len)

    def _threshold(self, threshold=None):
        """判决门限按实际码长等比缩放（44 → 12 的原口径）。"""
        T = self.p.sync_threshold if threshold is None else int(threshold)
        k = self._sync_k()
        if k == self.p.sync_len:
            return int(T)
        return max(2, int(round(T * k / float(self.p.sync_len))))

    def _hamming(self, bits, n=None):
        if bits is None:
            return 10 ** 6
        if n is None:
            n = int(np.asarray(bits).size)
        ref = self.sync_bits[:n]
        cur = bits if n is None else bits[:n]
        return int(np.count_nonzero(cur != ref))

    # ---------------- 同步码汉明距离全图（前缀和穷举） ----------------
    def sync_hamming_map(self, sig):
        """一次算出“以每个采样点为起点”时的 M1 位汉明距离（论文 §4.3.1 的全位置滑窗）。

        原理：D 级 Haar 的近似系数只是一个 2^D 点的滑动和；而每位同步比特只比较该
        子片段前后两半的 Σ|ac| —— 二者都是 |·| 的矩形窗求和，用前缀和可 O(1) 得到。
        于是“M1 位 × 全部采样点”被拆成 M1 × 2^D 次向量运算，与音频长度线性相关：
        30 s 音频约 2 s，比逐点循环快两个数量级，也不必做任何跳步剪枝。

        返回长度 = sig.size 的 int16 数组，长度不足以放下整段同步码的位置填 BIG。
        """
        sig = np.asarray(sig, dtype=np.float64)
        n, L = self._sync_k(), self.p.sub_len
        nch = n                                # 带信息的子段数
        g = 2 ** int(self.p.dwt_level)
        seg, half = L // g, (L // g) // 2      # 每子片段的近似系数个数 / 其中一半
        need = nch * L
        big = 10 ** 4
        out = np.full(sig.size, big, dtype=np.int16)
        if sig.size < need or half == 0:
            return out
        for parity in range(g):
            k = (sig.size - parity) // g
            if k <= 0:
                continue
            y = sig[parity:parity + k * g].reshape(k, g).sum(axis=1)
            pre = np.concatenate(([0.0], np.cumsum(np.abs(y))))
            q = np.arange(k - nch * seg + 1)    # 可用起点（y 坐标）
            if q.size <= 0:
                continue
            h = np.zeros(q.size, dtype=np.int16)
            for m in range(n):
                b = q + m * seg
                # 式(3)：SC = Σ|ac_l|（绝对值求和）；式(3) 之后的判据是 SC1 < SC2 取 0
                s1 = pre[b + half] - pre[b]
                s2 = pre[b + 2 * half] - pre[b + half]
                h += (s1 >= s2).astype(np.int8) != self.sync_bits[m]
            out[parity + q * g] = h
        return out

    def find_sync(self, sig, threshold=None, frames_required=3, h=None):
        """定位水印起点，返回 (位置, 汉明距离, 是否检出)。

        与上一版（粗步长 64 + 局部细化、取汉明最小）相比有四点改动：

        1. 用 sync_hamming_map 穷举全部采样点，不跳步、不漏峰；
        2. 阈值默认 12（论文给的是 21）。44 位里错 21 位的随机序列通过概率高达
           P(Bin(44, 0.5) <= 21) = 0.44，几乎没有鉴别力（实测随机起点 40.9% 会“命中”），
           而 T = 12 时单点误检 1.8e-3、连续三帧误检 6e-9；
        3. 取“最早”而不是“汉明最小”的位置 —— 水印从第一个完整帧开始，真峰总在最前，
           上一版取最小会锁到长音频尾部的假位置（实测锁到 55.1 s，只剩 1 帧）；
        4. 要求连续 frames_required 帧（默认 3）都达标；若音频放不下这么多帧，则自动
           退化为能放下的最多帧数，再退化为单点。
        """
        sig = np.asarray(sig, dtype=np.float64)
        T = self._threshold(threshold)
        if h is None:
            h = self.sync_hamming_map(sig)
        if h.size == 0 or int(h.min()) > T:
            return -1, (int(h.min()) if h.size else 10 ** 6), False
        hit = np.flatnonzero(h <= T)
        flen = int(self.p.frame_len)
        # 全局一致性判决：对每个候选起点 p，不只看 p 本身，而是统计整段音频里
        # p + k*帧长（k = 0,1,2,...）这些“后续帧”位置上有多少帧仍然达标。
        # 真起点的后续帧几乎全部达标，假锁只有偶然交错的那两三帧能过，
        # 所以按“达标帧数最多 → 汉明总和最小 → 位置最靠前”排序即可把假锁压下去。
        # （旧版只要求“连续 3 帧达标”，实测在裁剪 1 s 的真实音频上仍会锁到假位置。）
        if hit.size > 20000:  # 病态音频保护：只保留汉明最小的两万个候选
            hit = np.sort(hit[np.argsort(h[hit], kind="stable")[:20000]])
        kmax = int((h.size - 1 - hit[0]) // flen) + 1
        kk = np.arange(kmax, dtype=np.int64)
        idx = hit[:, None] + kk[None, :] * flen
        valid = idx < h.size
        hs = np.where(valid, h[np.minimum(idx, h.size - 1)], 10 ** 6)
        hits = (hs <= T) & valid
        cnt = hits.sum(axis=1)                      # 达标帧数
        tot = np.where(hits, hs, 0).sum(axis=1)     # 达标帧的汉明总和
        best = int(np.lexsort((hit, tot, -cnt))[0])
        p0 = int(hit[best])
        return p0, int(h[p0]), True

    def _count_pass(self, h, start, threshold=None):
        """从 start 起按帧长数一遍，有多少帧的同步码达标（用于比较两个候选起点）。"""
        T = self._threshold(threshold)
        flen = int(self.p.frame_len)
        if start < 0 or start >= h.size:
            return 0
        k = np.arange((h.size - 1 - start) // flen + 1, dtype=np.int64)
        pos = start + k * flen
        return int(np.count_nonzero(h[pos] <= T))

    # ---------------- 缩放因子估计与回速（论文没有这一步） ----------------
    def _sync_blocks(self, h, threshold=None):
        """把“汉明 ≤ T”的位置按帧长切成一个个同步块，返回各块中心与块内最小汉明。"""
        T = self._threshold(threshold)
        flen = int(self.p.frame_len)
        hit = np.flatnonzero(h <= T)
        if hit.size == 0:
            return np.array([]), np.array([])
        # 平台宽约 ±290 点，相邻两个同步块相距约一帧（176400 点），用大于 1/4 帧的
        # 间隔把 hit 切成“块”，每块对应一个同步码所在的平台。
        brk = np.flatnonzero(np.diff(hit) > flen // 4)
        bounds = np.concatenate(([0], brk + 1, [hit.size]))
        centers, hams = [], []
        for i in range(bounds.size - 1):
            part = hit[bounds[i]:bounds[i + 1]]
            hh = h[part]
            k_min = int(hh.min())
            # 用该块内汉明最小的那几个位置的中位数当块中心（平台是单侧偏的，取均值会有偏）
            keep = part[hh <= min(T, k_min + 2)]
            centers.append(float(np.median(keep)))
            hams.append(k_min)
        return np.asarray(centers), np.asarray(hams)

    def _hamming_at_positions(self, sig, positions):
        """只算指定位置的 M1 位汉明距离（扫速/打分时反复调用，不能算全图）。"""
        sig = np.asarray(sig, dtype=np.float64)
        n, L = self._sync_k(), self.p.sub_len
        g = 2 ** int(self.p.dwt_level)
        seg = L // g
        half = seg // 2
        big = 10 ** 4
        positions = np.asarray(positions, dtype=np.int64)
        out = np.full(positions.size, big, dtype=np.int16)
        if seg <= 0 or half <= 0 or sig.size < n * L:
            return out
        for parity in range(g):
            sel = (positions % g) == parity
            if not sel.any():
                continue
            p_sel = positions[sel]
            k = (sig.size - parity) // g
            if k <= 0:
                continue
            y = sig[parity:parity + k * g].reshape(k, g).sum(axis=1)
            pre = np.concatenate(([0.0], np.cumsum(np.abs(y))))
            q = (p_sel - parity) // g
            ok = (q >= 0) & (q + n * seg <= k)
            qc = np.clip(q, 0, max(0, k - n * seg))
            h = np.zeros(p_sel.size, dtype=np.int16)
            for m in range(n):
                b = qc + m * seg
                s1 = pre[b + half] - pre[b]
                s2 = pre[b + 2 * half] - pre[b + half]
                h += (s1 >= s2).astype(np.int8) != self.sync_bits[m]
            out[sel] = np.where(ok, h, big)
        return out

    def _speed_from_centers(self, centers):
        """由同步块中心求速度：块序号对位置做最小二乘，取斜率当间距。"""
        flen = int(self.p.frame_len)
        centers = np.asarray(centers, dtype=np.float64)
        if centers.size < 2:
            return None
        d = np.diff(centers)
        d = d[(d > 0.5 * flen) & (d < 2.0 * flen)]      # 速度 0.5x–2x
        if d.size == 0:
            return None
        spacing = float(np.median(d))
        k = np.round((centers - centers[0]) / spacing)   # 块序号（可能跳帧）
        if np.unique(k).size >= 2:
            A = np.vstack([k, np.ones_like(k)]).T
            slope = float(np.linalg.lstsq(A, centers, rcond=None)[0][0])
            if slope > 0.5 * flen:
                spacing = slope
        return flen / spacing

    def _probe_grid(self, n_probe):
        """扫速/打分用的候选起点网格（覆盖前两帧，步长 64 个采样点）。"""
        flen = int(self.p.frame_len)
        span = self.p.sync_len * self.p.sub_len
        hi_pos = max(flen, min(2 * flen, n_probe - span))
        return np.arange(0, hi_pos, 64, dtype=np.int64)

    def _speed_score(self, probe, positions, speed):
        """给一个候选速度打分：回速后 44 位同步码的最小汉明距离（对齐时约为 0）。"""
        span = self.p.sync_len * self.p.sub_len
        y = self.rescale_speed(probe, speed)
        if y.size < span:
            return 10 ** 6
        return int(self._hamming_at_positions(y, positions).min())

    def _scale_by_sweep(self, sig, probe_seconds=8.0, lo=0.75, hi=1.25,
                        coarse=0.005, fine=0.0005):
        """扫速：把前 8 s 按候选速度回速，取“44 位同步码读得最干净”的那个速度。"""
        sig = np.asarray(sig, dtype=np.float64)
        n_probe = min(sig.size, int(probe_seconds * self.p.sr))
        probe = sig[:n_probe]
        positions = self._probe_grid(n_probe)
        grid = np.arange(lo, hi + 1e-9, coarse)
        scores = [self._speed_score(probe, positions, s) for s in grid]
        best_score = int(min(scores))
        # 同步汉明的“0 平台”宽约 ±290 个采样点，1e-3 量级的速度差在 8 s 探头里
        # 根本区分不出来 —— 最小值往往连成一片。取平台中点（而不是第一个最小），
        # 否则永远偏到平台左沿（实测 0.8 倍速会被估成 0.7965）。
        plate = np.flatnonzero(np.asarray(scores) == best_score)
        i = int(plate[plate.size // 2])
        best_speed = float(grid[i])
        for s in np.arange(max(lo, grid[i] - coarse), min(hi, grid[i] + coarse) + 1e-9, fine):
            sc = self._speed_score(probe, positions, s)
            if sc < best_score:
                best_score, best_speed = int(sc), float(s)
        return best_speed, best_score, {"probe_seconds": probe_seconds,
                                        "coarse": coarse, "n_grid": int(grid.size)}

    def estimate_scale(self, sig, threshold=None, h=None, need_sweep=False):
        """估计信号被时间缩放了多少（论文没有这一步）。三级：

        1) 块法：缩放不大时同步码在未回速的状态下仍然达标，“汉明 ≤ T 的平台”
           依然按 帧长/速度 排列 —— 用块中心位置对块序号做最小二乘取斜率
           （跨度几百万采样点，比相邻差的中位数准两个数量级）；
        2) 扫速：±10% 以上时同步块内部已经漂掉、未回速哪里都不达标，间距无从谈起，
           只能把前 8 s 按候选速度回速，看 44 位同步码能不能读出来（对齐时汉明 0），
           先 0.5% 粗扫、再 0.05% 细化；
        3) 迭代校正：前两步都只到 1e-4 量级，而版权位要求残差 < 6e-6（10 帧内漂移
           控制在 10 个采样点内）。所以把信号按当前速度回速、再跑一次块法，把残差
           乘进速度里，重复到残差 < 3e-6 或三轮为止。

        返回 (speed, info)；速度不可信时返回 1.0（宁可不改，也不要改错）。
        """
        sig = np.asarray(sig, dtype=np.float64)
        T = self._threshold(threshold)
        if h is None:
            h = self.sync_hamming_map(sig)
        centers, _ = self._sync_blocks(h, T)
        info = {"n_blocks": int(centers.size), "method": "blocks"}
        speed_b = self._speed_from_centers(centers)
        cands = []
        if speed_b is not None and abs(speed_b - 1.0) >= self.p.scale_min_change:
            cands.append(float(speed_b))
            info["blocks_speed"] = float(speed_b)
        # 只要“可能要回速”，就把扫速也跑一遍，两条候选一起用前 8 s 的同步码打分
        if need_sweep or cands:
            sp, sc, det = self._scale_by_sweep(sig)
            info.update(det)
            info["sweep_speed"] = float(sp)
            info["sweep_score"] = int(sc)
            if abs(sp - 1.0) >= self.p.scale_min_change and sc <= T:
                cands.append(float(sp))
        if not cands:
            return 1.0, info
        # 候选打分：用整段音频的“达标帧数 + 起点汉明”，不能用前 8 s 探头的汉明 ——
        # 同步汉明的 0 平台宽约 ±290 个采样点，1e-3 量级的速度差在 8 s 内根本看不出来，
        # 实测会把 1.1 倍速判给块法的 1.0938。速度差一点，尾部帧就会漂出平台，
        # 达标帧数立刻掉下来，这个指标才有分辨率。
        cand_list = []
        for s in cands:
            if any(abs(s - t) < 5e-5 for t in cand_list):
                continue
            cand_list.append(float(s))
        best = None
        for s in cand_list:
            cnt, ham, st = self._eval_speed(sig, s, T)
            info.setdefault("candidates", []).append(
                {"speed": float(s), "count": int(cnt), "hamming": int(ham)})
            key = (cnt, -ham)
            if best is None or key > best[0]:
                best = (key, float(s), int(cnt), int(ham), int(st))
        _, speed, cnt0, ham0s, st0 = best
        info.update({"speed": float(speed), "count_at_speed": cnt0, "ham_at_speed": ham0s})
        if cnt0 < 1:                # 回速后同步码仍读不出来 → 放弃补偿
            info["rejected"] = "候选速度下同步码仍不达标"
            return 1.0, info
        # 由粗到细的爬山：候选只到 5e-4–1e-3，而版权位要求残差 < 6e-6。
        # 目标函数换成“整条帧网格上的同步汉明之和” —— 达标帧数是整数、台阶太宽，
        # 而漂移会让尾部帧的汉明一路抬高，这个量对残差最灵敏且单调。
        # 速度每变一点，帧网格的第 k 帧就平移 k·帧长·相对误差，尾部帧最先坏掉。
        n_all = max(0, (int(round(sig.size * speed)) - st0) // int(self.p.frame_len))
        if n_all >= 3 and cnt0 < n_all:
            cur = speed
            base = self._grid_hamming_sum(sig, cur, st0, n_all)
            for span, step in ((4e-4, 8e-5), (8e-5, 1.6e-5), (1.6e-5, 3.2e-6)):
                best_s, best_v = cur, base
                for d in np.arange(-span, span + step / 2, step):
                    if abs(d) < 1e-12:
                        continue
                    v = self._grid_hamming_sum(sig, cur * (1.0 + float(d)), st0, n_all)
                    if v < best_v:
                        best_s, best_v = cur * (1.0 + float(d)), v
                if best_v < base:
                    cur, base = best_s, best_v
            if abs(cur - speed) > 1e-12:
                cnt3, ham3, _st3 = self._eval_speed(sig, cur, T)
                info["ladder_speed"] = float(cur)
                info["ladder_count"] = int(cnt3)
                if (cnt3, -ham3) > (cnt0, -ham0s):
                    speed, cnt0, ham0s = float(cur), int(cnt3), int(ham3)
                    info["count_at_speed"], info["ham_at_speed"] = cnt0, ham0s
        # 残差校正：回速后块法应当给出“约等于 1”的残差。若偏差超过 1%，说明块法
        # 本身已不可信（回速信号里平台很稀疏），必须丢弃，否则会把正确速度乘成
        # 0.6 之类的垃圾值。校正结果同样按“达标帧数”择优，不改善就撤回。
        for it in range(2):
            y = self.rescale_speed(sig, speed)
            h2 = self.sync_hamming_map(y)
            c2, _ = self._sync_blocks(h2, T)
            sp2 = self._speed_from_centers(c2)
            if sp2 is None or abs(sp2 - 1.0) > 0.01 or abs(sp2 - 1.0) < 3e-6:
                break
            cand_s = speed * float(sp2)
            cnt2, ham2, _st2 = self._eval_speed(sig, cand_s, T)
            info["residual"] = float(sp2 - 1.0)
            info["iter"] = it + 1
            if (cnt2, -ham2) > (cnt0, -ham0s):
                speed, cnt0, ham0s = cand_s, int(cnt2), int(ham2)
                info["count_at_speed"], info["ham_at_speed"] = cnt0, ham0s
            else:
                break
        info["speed"] = float(speed)
        return float(speed), info

    def _grid_hamming_sum(self, sig, speed, start, n_frames):
        """整条帧网格上的同步汉明之和（速度误差造成的漂移会让这个量单调变大）。"""
        flen, span = int(self.p.frame_len), self.p.sync_len * self.p.sub_len
        if abs(speed - 1.0) > 1e-12:
            y = self.rescale_speed(sig, speed)
        else:
            y = np.asarray(sig, dtype=np.float64)
        if start < 0 or start + span > y.size:
            return 10 ** 9
        pos = start + np.arange(int(n_frames), dtype=np.int64) * flen
        pos = pos[pos + span <= y.size]
        if pos.size < 2:
            return 10 ** 9
        return int(np.sum(self._hamming_at_positions(y, pos)))

    def _eval_speed(self, sig, speed, threshold=None):
        """把一个候选速度真按它回速，返回 (达标帧数, 起点汉明, 起点)。"""
        if abs(speed - 1.0) > 1e-12:
            y = self.rescale_speed(sig, speed)
        else:
            y = np.asarray(sig, dtype=np.float64)
        y, _ = rms_normalize(y)
        h = self.sync_hamming_map(y)
        st, ham, ok = self.find_sync(y, h=h)
        cnt = self._count_pass(h, st, threshold) if ok else 0
        return cnt, int(ham), int(st)

    @staticmethod
    def rescale_speed(sig, speed):
        """把按 speed 变速过的信号拉回原速（speed > 1 表示原信号被加快了）。"""
        sig = np.asarray(sig, dtype=np.float64)
        n_out = int(round(sig.size * float(speed)))
        if n_out <= 1:
            return sig.copy()
        idx = np.arange(n_out) / float(speed)
        idx = np.clip(idx, 0.0, sig.size - 1)
        return np.interp(idx, np.arange(sig.size), sig)

    # ---------------- 采样级对位精修 ----------------
    def _sync_trace_score(self, sig, start, n_frames=14, band=None, pre=None):
        """同步码“量化痕迹”的密度：被式(4)(5) 改写过的子段满足 e1/e2 = λ1（或 1/λ1）。

        嵌入端只在“关系不对”时才把前半乘一个因子，改完必有
        min(e1/e2, e2/e1) = λ1 = 0.94 —— 对齐正确时这些子段精确贴在 λ1 上，
        错开几个采样点就散开。所以“落在 λ1 附近的比例”是只有对位正确才出现的
        尖峰（实测：裁剪 1 s 的真网格 +28 处得分 0.72，相邻 ±1 点 0.69，错 4 点 0.60，
        错 20 点才降到 0.39；无攻击的真网格 0 处 0.73，+4 就掉到 0.27）。
        """
        p = self.p
        sub, flen, slen = p.sub_len, p.frame_len, p.sync_len
        band = float(self.p.refine_band if band is None else band)
        start = int(start)
        if start < 0 or start + slen * sub > sig.size:
            return 0.0
        nfr = int(min(n_frames, (sig.size - start) // flen))
        if nfr < 1:
            return 0.0
        if pre is None:                     # 调用方应缓存前缀和，否则每次 cumsum 整个文件
            pre = np.concatenate(([0.0], np.cumsum(np.abs(sig))))
        half = sub // 2
        k = np.arange(nfr)[:, None]
        j = np.arange(slen)[None, :]
        s = start + k * flen + j * sub
        s = s[s + sub <= sig.size]
        if s.size == 0:
            return 0.0
        e1 = pre[s + half] - pre[s]
        e2 = pre[s + sub] - pre[s + half]
        r = np.minimum(e1 / np.maximum(e2, 1e-20), e2 / np.maximum(e1, 1e-20))
        # 软判据：离 λ1 越近得分越高。硬计数在峰顶连着好几格都一样（+26…+29），
        # 选不出真正的 0 点；软判据的峰正好压在真网格上（实测 +28 得分 0.718，
        # 相邻 ±1 点 0.694/0.690，BER 由 0.23–0.38 变成 0.0000）。
        return float(np.mean(np.clip(1.0 - np.abs(r - p.sync_lambda1) / band, 0.0, None)))

    def refine_offset(self, sig, start, window=None, n_frames=None):
        """用“同步码量化痕迹”把起点精修到采样级，返回 (位置, 新判据, 原判据, 是否移动)。

        为什么需要：式(3) 的 Σ|ac| 两半比较对几个采样点的错位不敏感，“同步汉明 = 0”
        的位置连成宽约 ±290 的平台，find_sync 取最早命中必然落在平台左沿；而版权位
        对 1–2 个采样点的错位都敏感（实测错 9 点 BER 0.55、正好对齐 0.00）。

        判据不是“同步汉明”（平台上全为 0，没有梯度），也不用“逐窗最小裕量”：
        实测在 220 Hz 纯音素材上，裕量的极小点跑到 −120（错得离谱的位置），
        因为错位窗口反而能凑出更小的特征间隙。改用“量化痕迹”后峰值锐利且唯一。
        """
        window = int(self.p.refine_window if window is None else window)
        start = int(start)
        sub, flen, slen = self.p.sub_len, self.p.frame_len, self.p.sync_len
        rows = max(1, (sig.size - start) // flen)
        if rows < int(self.p.refine_min_frames):
            return start, float("nan"), float("nan"), False
        nfr = max(4, min(14, rows)) if n_frames is None else int(n_frames)
        need = slen * sub + 2 * flen

        def ok(pos):
            return pos >= 0 and pos + need <= sig.size

        pre = np.concatenate(([0.0], np.cumsum(np.abs(sig))))
        base = self._sync_trace_score(sig, start, nfr, pre=pre)
        best, best_sc = start, base
        for o in range(-window, window + 1):
            pos = start + o
            if o == 0 or not ok(pos):
                continue
            sc = self._sync_trace_score(sig, pos, nfr, pre=pre)
            if sc > best_sc:
                best, best_sc = pos, sc
        # 尖峰要够高、且相对原位置有明显改善，才认这个结果（混响/翻录下水面是平的）
        if (best != start
                and best_sc >= float(self.p.refine_score_min)
                and best_sc >= base + float(self.p.refine_score_gain)):
            return best, best_sc, base, True
        return start, base, base, False

    def refine_frame_offsets(self, sig, start, n_frames, window=None):
        """逐帧把起点精修到采样级，返回每帧的起点数组。

        为什么还需要逐帧：整段共用一个速度只消掉“平均漂移”，速度残差 1e-4 时
        每帧还会错开十几个采样点、十几帧累积上百个点，而版权位对 1–2 个采样点的
        错位都敏感。论文 §4.3.1 本来就是对每帧独立滑窗搜索，这里用一个更省的
        等价做法：先用同步码定下整条网格，再逐帧用“量化痕迹”小范围微调（±window）。
        """
        window = int(self.p.frame_refine_window if window is None else window)
        flen, span = int(self.p.frame_len), self.p.sync_len * self.p.sub_len
        out = np.empty(int(n_frames), dtype=np.int64)
        pre = np.concatenate(([0.0], np.cumsum(np.abs(sig))))
        for k in range(int(n_frames)):
            pos0 = int(start) + k * flen
            out[k] = pos0
            if pos0 < 0 or pos0 + span > sig.size:
                continue
            base = self._sync_trace_score(sig, pos0, 1, pre=pre)
            best, best_sc = pos0, base
            for o in range(-window, window + 1):
                pos = pos0 + o
                if o == 0 or pos < 0 or pos + span > sig.size:
                    continue
                sc = self._sync_trace_score(sig, pos, 1, pre=pre)
                if sc > best_sc:
                    best, best_sc = pos, sc
            if (best != pos0
                    and best_sc >= float(self.p.refine_score_min)
                    and best_sc >= base + float(self.p.refine_score_gain)):
                out[k] = int(best)
        return out

    # ---------------- 版权位读取：式(8) ----------------
    def read_msg_bit_pair(self, sub):
        """返回 (比特, 判决裕量)；裕量 = min(|F2-F1|, |F2-F3|)，软表决的权重来源。"""
        f1, f2, f3 = msg_features(sub, self.p.lam_fdps)
        # 式(8): SW = sign(F2-F1) * sign(F2-F3);  SW<0 -> 0, SW>0 -> 1
        bit = 1 if (f2 - f1) * (f2 - f3) > 0 else 0
        return bit, min(abs(f2 - f1), abs(f2 - f3))

    def read_msg(self, sig, start):
        bits = np.zeros(self.p.msg_len, dtype=np.int8)
        for j in range(self.p.msg_len):
            i = self.p.sync_len + j
            s = start + i * self.p.sub_len
            sub = sig[s:s + self.p.sub_len]
            if sub.size < self.p.sub_len:
                return bits
            bits[j] = self.read_msg_bit_pair(sub)[0]
        return bits

    # ---------------- 整段提取 ----------------
    def extract(self, audio, msg_bits=None, vote=True, start_hint=None):
        """先在整段音频上搜索同步码定位水印起点（论文 §4.3.1），
        再按帧长逐一核对后续各帧并读取版权比特（论文 §4.3.2）。

        start_hint 给定时跳过盲搜索、直接使用该起点（评测里用来把“同步定位失败”
        和“版权位读错”分开统计，即对齐后的 P / BER）。

        返回 dict:
            bits       : 最终版权比特（多帧多数表决）
            ber        : 相对 msg_bits 的误码率（未提供 msg_bits 时为 None）
            detection  : 式(10) 的同步码检出率 P
            start      : 水印起点（盲搜索得到，或用 start_hint）
            sync_ok    : 起点处 44 位同步码是否达标
            frames     : 每帧明细（起点 / 汉明距离 / 是否检出 / 该帧比特 / 该帧 BER）
        """
        audio = np.asarray(audio, dtype=np.float64)
        audio, _ = rms_normalize(audio)         # 与嵌入端同一幅度参考
        ref = None if msg_bits is None else np.asarray(msg_bits, dtype=np.int8)
        span = self.p.sync_len * self.p.sub_len

        refine_info = None
        scale_info = None
        if start_hint is None:
            h_map = self.sync_hamming_map(audio)
            need = getattr(self.p, "sync_frames_required", 3)
            start, ham0, ok0 = self.find_sync(audio, frames_required=need, h=h_map)
            # 时间缩放会把整条帧网格拉长/压缩：先量出缩放因子、把信号拉回原速再定位。
            # 候选速度一定要“试过再采纳”：回速后若同步码反而更差，说明估错了，不动。
            n_all = (audio.size - start) // self.p.frame_len
            clean = (ok0 and ham0 <= getattr(self.p, "scale_skip_ham", 2)
                     and self._count_pass(h_map, start) >= n_all)
            if getattr(self.p, "scale_estimate", True) and not clean:
                speed, s_info = self.estimate_scale(
                    audio, h=h_map,
                    need_sweep=(not ok0) or (ham0 > self._threshold() // 2))
                s_info = s_info or {"speed": 1.0}
                s_info["applied"] = False
                if abs(speed - 1.0) >= self.p.scale_min_change:
                    cand = self.rescale_speed(audio, speed)
                    cand, _ = rms_normalize(cand)
                    h_c = self.sync_hamming_map(cand)
                    st_c, ham_c, ok_c = self.find_sync(cand, frames_required=need, h=h_c)
                    better = ((ok_c and not ok0)
                              or (ok_c == ok0 and ham_c < ham0 - 1)
                              or (ok_c and ok0
                                  and self._count_pass(h_c, st_c) > self._count_pass(h_map, start)))
                    s_info.update({"ham_after": int(ham_c), "ham_before": int(ham0)})
                    if better:
                        s_info["applied"] = True
                        audio, h_map, start, ham0, ok0 = cand, h_c, st_c, ham_c, ok_c
                    else:
                        s_info["rejected"] = True
                scale_info = s_info
            elif getattr(self.p, "scale_estimate", True):
                scale_info = {"speed": 1.0, "applied": False, "skipped": "同步码满血"}
            # 同步码定位只到“平台”，再往前精修到采样级（见 refine_offset）
            if ok0 and getattr(self.p, "refine_align", True):
                p_ref, sc_new, sc_old, moved = self.refine_offset(audio, start)
                if np.isnan(sc_new):
                    refine_info = {"skipped": "帧数不足 %d" % self.p.refine_min_frames}
                else:
                    refine_info = {"from": int(start), "to": int(p_ref),
                                   "delta": int(p_ref) - int(start),
                                   "score": sc_new, "score_lock": sc_old, "moved": bool(moved)}
                # 精修不得让"达标帧数"变差：逐窗最小裕量在版权位大面积出错时会变平，
                # 单靠它可能把起点带到同步码根本不成立的位置（实测裁剪案例被带到 −72 点，
                # P 从 1.00 掉到 0.00）。这里用同步码作硬约束：变差就退回。
                if moved and (self._count_pass(h_map, int(p_ref))
                              < self._count_pass(h_map, int(start))):
                    refine_info["reverted"] = True
                    refine_info["revert_to"] = int(start)
                elif moved:
                    start = int(p_ref)
                    ham0 = self._hamming(self._sync_bits_at(audio, start))
        else:
            start = int(start_hint)
            ham0 = self._hamming(self._sync_bits_at(audio, start))
            ok0 = ham0 <= self._threshold()
        # start_hint 是评测给的“真值起点”，即使该处同步码不达标也要照常逐帧统计
        n_frames = (audio.size - start) // self.p.frame_len if (start_hint is not None or ok0) else 0

        # 逐帧微调：把帧间残余漂移吸收掉（见 refine_frame_offsets）
        frame_pos = None
        if (start_hint is None and ok0 and n_frames >= 2
                and getattr(self.p, "refine_frames", True)):
            frame_pos = self.refine_frame_offsets(audio, start, n_frames)
            if refine_info is not None and frame_pos is not None:
                refine_info["frame_shift_median"] = float(
                    np.median(frame_pos - (start + np.arange(n_frames) * self.p.frame_len)))

        frames = []
        all_bits = []
        for k in range(n_frames):
            pos = int(frame_pos[k]) if frame_pos is not None else start + k * self.p.frame_len
            if pos + span > audio.size:
                break
            ham = self._hamming(self._sync_bits_at(audio, pos))
            ok = ham <= self._threshold()
            item = {"frame": k, "sync_pos": pos, "hamming": ham, "detected": bool(ok)}
            if frame_pos is not None and pos != start + k * self.p.frame_len:
                item["grid_pos"] = start + k * self.p.frame_len
            if ok:
                bits = self.read_msg(audio, pos)
                all_bits.append(bits)
                item["bits"] = bits
                item["ber"] = None if ref is None else calculate_ber(ref, bits)
            frames.append(item)
        n_frames = len(frames)

        detection = calculate_detection_rate(len(all_bits), n_frames)
        if all_bits:
            stacked = np.vstack(all_bits)
            if vote:
                bits = (stacked.mean(axis=0) >= 0.5).astype(np.int8)
            else:
                bits = stacked[0]
        else:
            bits = np.zeros(self.p.msg_len, dtype=np.int8)

        return {
            "bits": bits,
            "ber": None if ref is None else calculate_ber(ref, bits),
            "detection": detection,
            "start": start,
            "sync_ok": bool(ok0),
            "sync_hamming": ham0,
            "sync_threshold_used": self._threshold(),
            "sync_code_len_used": self._sync_k(),
            "refine": refine_info,
            "scale": scale_info,
            "frames": frames,
            "n_frames": n_frames,
        }
