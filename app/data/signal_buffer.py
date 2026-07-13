"""线程安全环形缓冲区 — 波形 & FFT 数据源"""

import threading
from collections import deque
from typing import Dict, List, Optional
import numpy as np


class SignalBuffer:
    """每通道独立环形缓冲区，线程安全。

    使用单调递增的 total_samples 计数器替代单一消费标志，
    支持多个消费者（波形、FFT）独立追踪新数据。
    """

    def __init__(self, max_points: int = 50000, num_channels: int = 8):
        self._max_points = max_points
        self._num_channels = num_channels
        self._buffers: Dict[int, deque] = {}
        self._lock = threading.Lock()
        self._total_samples: int = 0
        self.clear()

    def clear(self):
        """清空所有通道"""
        with self._lock:
            self._buffers = {ch: deque(maxlen=self._max_points)
                             for ch in range(self._num_channels)}
            self._total_samples = 0

    def append(self, channel_data: Dict[int, List[float]]):
        """追加数据到通道缓冲区，线程安全"""
        if not channel_data:
            return
        with self._lock:
            for ch_idx, values in channel_data.items():
                if ch_idx < self._num_channels:
                    buf = self._buffers.setdefault(
                        ch_idx, deque(maxlen=self._max_points))
                    buf.extend(values)
            first_key = next(iter(channel_data))
            self._total_samples += len(channel_data[first_key])

    def get_channel(self, ch: int, n: int = -1) -> np.ndarray:
        """获取通道数据为 numpy 数组"""
        with self._lock:
            buf = self._buffers.get(ch)
            if buf is None or len(buf) == 0:
                return np.array([], dtype=np.float64)
            if n > 0 and len(buf) > n:
                data = list(buf)[-n:]
            else:
                data = list(buf)
        return np.array(data, dtype=np.float64)

    @property
    def total_samples(self) -> int:
        """单调递增的总样本数，供多消费者各自追踪增量"""
        with self._lock:
            return self._total_samples

    def channel_count(self) -> int:
        with self._lock:
            return len(self._buffers)
