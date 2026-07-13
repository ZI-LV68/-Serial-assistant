"""FFT 计算引擎 — numpy 频谱分析 + 峰值检测"""

from collections import namedtuple
from typing import List, Tuple, Optional
import numpy as np

PeakInfo = namedtuple("PeakInfo", ["frequency", "magnitude", "index"])

# 窗函数映射
_WINDOWS = {
    "Rectangular": None,
    "Hann": np.hanning,
    "Hamming": np.hamming,
    "Blackman": np.blackman,
    "Blackman-Harris": lambda n: np.blackman(n),  # 近似
    "FlatTop": lambda n: np.blackman(n),          # 近似
}


class FFTEngine:
    """FFT 频谱分析引擎，支持多种窗函数和峰值检测"""

    def __init__(self):
        # 预分配缓存
        self._window_cache: dict = {}
        self._input_buffer: Optional[np.ndarray] = None
        self._windowed: Optional[np.ndarray] = None

    def compute(self, samples: np.ndarray, fs: float,
                window: str = "Hann", fft_size: int = 1024) -> Tuple[np.ndarray, np.ndarray]:
        """
        计算 FFT 幅度谱。

        Args:
            samples: 时域采样数据 (1D)
            fs: 采样率 (Hz)
            window: 窗函数名称
            fft_size: FFT 点数

        Returns:
            (freq_bins, magnitude_spectrum) — 频率轴和幅度谱
        """
        if len(samples) == 0:
            return np.array([]), np.array([])

        # 取最近 fft_size 个样本
        if len(samples) > fft_size:
            samples = samples[-fft_size:]
        else:
            # 零填充到 fft_size
            padded = np.zeros(fft_size, dtype=np.float64)
            padded[:len(samples)] = samples
            samples = padded

        # 应用窗函数
        window_func = _WINDOWS.get(window)
        if window_func is not None:
            # 使用缓存避免重复创建窗
            cache_key = (window, fft_size)
            if cache_key not in self._window_cache:
                self._window_cache[cache_key] = window_func(fft_size)
            w = self._window_cache[cache_key]
            samples = samples * w

        # 执行 FFT
        spectrum = np.fft.rfft(samples)

        # 幅度归一化
        mag = np.abs(spectrum)
        # 直流分量不翻倍
        mag[0] = mag[0] / fft_size
        mag[1:] = 2.0 * mag[1:] / fft_size

        # 频率轴
        freq = np.fft.rfftfreq(fft_size, 1.0 / fs)

        return freq, mag

    def compute_dB(self, samples: np.ndarray, fs: float,
                   window: str = "Hann", fft_size: int = 1024,
                   ref: float = 1.0) -> Tuple[np.ndarray, np.ndarray]:
        """计算 dB 幅度谱"""
        freq, mag = self.compute(samples, fs, window, fft_size)
        # 避免 log(0)
        mag_db = np.where(mag > 1e-12, 20 * np.log10(mag / ref), -120)
        return freq, mag_db

    def find_peaks(self, freq: np.ndarray, mag: np.ndarray,
                   threshold: float = 0.01, min_distance: int = 2,
                   max_peaks: int = 10) -> List[PeakInfo]:
        """
        检测频谱峰值。

        Args:
            freq: 频率轴
            mag: 幅度谱
            threshold: 最小幅度阈值（相对于最大值）
            min_distance: 峰值最小间隔（索引数）
            max_peaks: 最多返回的峰值数

        Returns:
            按幅度降序排列的峰值列表
        """
        if len(mag) < 3:
            return []

        # 局部最大值检测
        peaks = []
        max_mag = np.max(mag)
        if max_mag < 1e-12:
            return []

        abs_threshold = threshold * max_mag

        for i in range(1, len(mag) - 1):
            if mag[i] > mag[i - 1] and mag[i] > mag[i + 1] and mag[i] >= abs_threshold:
                peaks.append(PeakInfo(
                    frequency=float(freq[i]),
                    magnitude=float(mag[i]),
                    index=i
                ))

        # 按最小间距过滤
        filtered = []
        for p in sorted(peaks, key=lambda x: x.magnitude, reverse=True):
            too_close = False
            for f in filtered:
                if abs(p.index - f.index) <= min_distance:
                    too_close = True
                    break
            if not too_close:
                filtered.append(p)
            if len(filtered) >= max_peaks:
                break

        return sorted(filtered, key=lambda x: x.magnitude, reverse=True)
