"""FFT 频谱视图 — pyqtgraph 频域图 + 峰值表"""

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QComboBox, QSpinBox, QDoubleSpinBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QLabel, QCheckBox
)

from app.data.signal_buffer import SignalBuffer
from app.data.fft_engine import FFTEngine


FFT_SIZES = [256, 512, 1024, 2048, 4096, 8192]
WINDOWS = ["Rectangular", "Hann", "Hamming", "Blackman", "Blackman-Harris", "FlatTop"]


class FFTView(QWidget):
    """FFT 频谱分析视图"""

    def __init__(self, signal_buffer: SignalBuffer, fft_engine: FFTEngine, parent=None):
        super().__init__(parent)
        self._buffer = signal_buffer
        self._engine = fft_engine
        self._paused = False
        self._channel = 0
        self._fft_size = 1024
        self._window = "Hann"
        self._sample_rate = 1000.0
        self._y_mode = "dB"   # "linear" | "dB"
        self._max_peaks = 10
        self._samples_since_fft = 0
        self._last_total: int = 0  # 独立追踪新样本增量
        self._passthrough = False  # 直通模式：MCU 已算好 FFT

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        # ---- 工具栏 ----
        toolbar = QHBoxLayout()

        self.pause_btn = QPushButton("⏯ 暂停")
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self._on_pause)
        toolbar.addWidget(self.pause_btn)

        clear_btn = QPushButton("🗑 清空")
        clear_btn.clicked.connect(self._on_clear)
        toolbar.addWidget(clear_btn)

        toolbar.addWidget(QLabel("通道:"))
        self.channel_combo = QComboBox()
        self.channel_combo.addItems([f"CH{i}" for i in range(8)])
        self.channel_combo.currentIndexChanged.connect(self._on_channel_changed)
        toolbar.addWidget(self.channel_combo)

        toolbar.addWidget(QLabel("FFT 点数:"))
        self.size_combo = QComboBox()
        self.size_combo.addItems([str(s) for s in FFT_SIZES])
        self.size_combo.setCurrentText("1024")
        self.size_combo.currentTextChanged.connect(self._on_size_changed)
        toolbar.addWidget(self.size_combo)

        toolbar.addWidget(QLabel("窗函数:"))
        self.window_combo = QComboBox()
        self.window_combo.addItems(WINDOWS)
        self.window_combo.setCurrentText("Hann")
        self.window_combo.currentTextChanged.connect(self._on_window_changed)
        toolbar.addWidget(self.window_combo)

        toolbar.addWidget(QLabel("采样率(Hz):"))
        self.fs_spin = QDoubleSpinBox()
        self.fs_spin.setRange(1, 10000000)
        self.fs_spin.setValue(1000)
        self.fs_spin.setDecimals(0)
        self.fs_spin.valueChanged.connect(self._on_fs_changed)
        toolbar.addWidget(self.fs_spin)

        self.db_check = QCheckBox("dB")
        self.db_check.setChecked(True)
        self.db_check.toggled.connect(self._on_db_toggled)
        toolbar.addWidget(self.db_check)

        self.passthrough_check = QCheckBox("直通")
        self.passthrough_check.setToolTip(
            "直通模式：MCU 端已算好 FFT，CH0 数据直接作为频谱幅度值显示\n"
            "频率轴 = 索引 × (采样率 ÷ FFT点数)")
        self.passthrough_check.toggled.connect(self._on_passthrough_toggled)
        toolbar.addWidget(self.passthrough_check)

        auto_btn = QPushButton("🔍 AUTO")
        auto_btn.setToolTip("自动缩放 X/Y 轴以显示有效频谱范围")
        auto_btn.clicked.connect(self._on_auto)
        toolbar.addWidget(auto_btn)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        # ---- 频谱图 ----
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("#181825")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setLabel("bottom", "频率 (Hz)")
        self._setup_context_menu()
        self.plot_widget.setLabel("left", "幅度 (dB)" if self._y_mode == "dB" else "幅度")
        self.plot_widget.getPlotItem().getAxis("bottom").setPen(pg.mkPen(color="#585B70"))
        self.plot_widget.getPlotItem().getAxis("left").setPen(pg.mkPen(color="#585B70"))

        # 频谱曲线（填充）
        self.spectrum_curve = self.plot_widget.plot(
            [], [],
            pen=pg.mkPen(color="#00D4FF", width=1.5),
            fillLevel=0,
            brush=pg.mkBrush(0, 212, 255, 40),
        )

        # 峰值散点
        self.peak_scatter = pg.ScatterPlotItem(
            [], [], symbol="t", size=12,
            brush=pg.mkBrush(255, 107, 107),
            pen=pg.mkPen(color="#FF6B6B", width=1),
        )
        self.plot_widget.addItem(self.peak_scatter)

        # 峰值标签
        self.peak_labels: list[pg.TextItem] = []

        layout.addWidget(self.plot_widget, stretch=1)

        # ---- 峰值表 ----
        self.peak_table = QTableWidget(0, 3)
        self.peak_table.setHorizontalHeaderLabels(["频率 (Hz)", "幅度", "幅度 (dB)"])
        self.peak_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.peak_table.setMaximumHeight(150)
        self.peak_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.peak_table)

    def refresh(self):
        """由 PlotRefreshTimer 调用 — 独立追踪增量"""
        if self._paused:
            return

        cur_total = self._buffer.total_samples
        new_count = cur_total - self._last_total
        self._last_total = cur_total

        self._samples_since_fft += new_count

        if self._passthrough:
            self._refresh_passthrough()
            return

        # ---- 正常模式：PC 端计算 FFT ----
        if self._samples_since_fft < self._fft_size // 4:
            return
        self._samples_since_fft = 0

        data = self._buffer.get_channel(self._channel, self._fft_size * 2)
        if len(data) < 32:
            return

        if self._y_mode == "dB":
            freq, mag = self._engine.compute_dB(
                data, self._sample_rate, self._window, self._fft_size)
        else:
            freq, mag = self._engine.compute(
                data, self._sample_rate, self._window, self._fft_size)

        self._update_spectrum(freq, mag)

    def _refresh_passthrough(self):
        """直通模式：CH0 数据直接作为频谱幅度"""
        if self._samples_since_fft < 8:
            return
        self._samples_since_fft = 0

        n_bins = self._fft_size // 2  # MCU 端 FFT 输出的频点数
        data = self._buffer.get_channel(self._channel, n_bins * 2)
        if len(data) < 16:
            return

        # 取最新的一帧（n_bins 个点）
        mag = data[-n_bins:] if len(data) > n_bins else data

        # 生成频率轴
        freq_step = self._sample_rate / self._fft_size
        freq = np.arange(len(mag), dtype=np.float64) * freq_step

        # 可选 dB 转换
        if self._y_mode == "dB":
            mag = np.where(mag > 1e-12, 20 * np.log10(mag), -120)

        self._update_spectrum(freq, mag)

    def _update_spectrum(self, freq: np.ndarray, mag: np.ndarray):
        """更新频谱图、峰值、峰值表"""
        if len(freq) == 0:
            return

        self.spectrum_curve.setData(x=freq, y=mag, skipFiniteCheck=True)

        threshold = 0.01 if self._y_mode == "linear" else 0.1
        peaks = self._engine.find_peaks(freq, mag, threshold=threshold,
                                        min_distance=3, max_peaks=self._max_peaks)

        if peaks:
            self.peak_scatter.setData(
                x=[p.frequency for p in peaks],
                y=[p.magnitude for p in peaks])
        else:
            self.peak_scatter.setData(x=[], y=[])

        for label in self.peak_labels:
            self.plot_widget.removeItem(label)
        self.peak_labels = []

        for p in peaks[:6]:
            label = pg.TextItem(
                f"{p.frequency:.1f} Hz", anchor=(0.5, 0), color="#FF6B6B")
            label.setPos(p.frequency, p.magnitude * 1.05)
            self.plot_widget.addItem(label)
            self.peak_labels.append(label)

        self.peak_table.setRowCount(len(peaks))
        for row, p in enumerate(peaks):
            self.peak_table.setItem(row, 0, QTableWidgetItem(f"{p.frequency:.3f}"))
            self.peak_table.setItem(row, 1, QTableWidgetItem(f"{p.magnitude:.6f}"))
            db_val = p.magnitude if self._y_mode == "dB" else (
                20 * np.log10(p.magnitude) if p.magnitude > 1e-12 else -120)
            self.peak_table.setItem(row, 2, QTableWidgetItem(f"{db_val:.2f}"))

    def restore_state(self, settings: dict):
        self._fft_size = settings.get("size", 1024)
        self._window = settings.get("window", "Hann")
        self._sample_rate = settings.get("sample_rate", 1000.0)
        self._channel = settings.get("channel", 0)
        self._max_peaks = settings.get("max_peaks", 10)
        self._y_mode = settings.get("y_mode", "dB")

        self.size_combo.setCurrentText(str(self._fft_size))
        self.window_combo.setCurrentText(self._window)
        self.fs_spin.setValue(self._sample_rate)
        self.channel_combo.setCurrentIndex(self._channel)
        self.db_check.setChecked(self._y_mode == "dB")

    def get_state(self) -> dict:
        return {
            "size": self._fft_size,
            "window": self._window,
            "sample_rate": self._sample_rate,
            "channel": self._channel,
            "max_peaks": self._max_peaks,
            "y_mode": self._y_mode,
        }

    # ---- 槽 ----

    def _on_pause(self, checked: bool):
        self._paused = checked

    def _on_clear(self):
        """清空频谱图和峰值表"""
        self.spectrum_curve.setData([], [])
        self.peak_scatter.setData([], [])
        for label in self.peak_labels:
            self.plot_widget.removeItem(label)
        self.peak_labels = []
        self.peak_table.setRowCount(0)
        self._samples_since_fft = 0

    def _on_channel_changed(self, idx: int):
        self._channel = idx

    def _on_size_changed(self, text: str):
        self._fft_size = int(text)

    def _on_window_changed(self, text: str):
        self._window = text

    def _on_fs_changed(self, value: float):
        self._sample_rate = value

    def _on_db_toggled(self, checked: bool):
        self._y_mode = "dB" if checked else "linear"
        y_label = "幅度 (dB)" if checked else "幅度"
        self.plot_widget.setLabel("left", y_label)

    def _on_passthrough_toggled(self, checked: bool):
        """直通模式切换：禁用 PC 端 FFT 相关控件"""
        self._passthrough = checked
        self._samples_since_fft = 0
        self._last_total = self._buffer.total_samples  # 丢弃历史增量
        self.window_combo.setEnabled(not checked)  # 直通不需要窗函数

    def _on_auto(self):
        """AUTO 按钮：自动缩放 X/Y 轴聚焦有效频谱"""
        import numpy as np

        if self._passthrough:
            n_bins = self._fft_size // 2
            data = self._buffer.get_channel(self._channel, n_bins * 2)
            if len(data) < 16:
                return
            mag = data[-n_bins:] if len(data) > n_bins else data
            freq_step = self._sample_rate / self._fft_size
            freq = np.arange(len(mag), dtype=np.float64) * freq_step
            if self._y_mode == "dB":
                mag = np.where(mag > 1e-12, 20 * np.log10(mag), -120)
        else:
            data = self._buffer.get_channel(self._channel, self._fft_size * 2)
            if len(data) < 32:
                return
            if self._y_mode == "dB":
                freq, mag = self._engine.compute_dB(
                    data, self._sample_rate, self._window, self._fft_size)
            else:
                freq, mag = self._engine.compute(
                    data, self._sample_rate, self._window, self._fft_size)

        if len(freq) == 0 or len(mag) == 0:
            return

        self.plot_widget.setXRange(0, self._sample_rate / 2, padding=0)

        mag_sorted = np.sort(mag)
        noise_floor = mag_sorted[max(0, len(mag_sorted) // 10)] if len(mag_sorted) > 10 else np.min(mag)
        peak = np.max(mag)

        if self._y_mode == "dB":
            y_min = max(-120, noise_floor - 10)
            y_max = peak + 10
        else:
            margin = max(0.001, (peak - noise_floor) * 0.1)
            y_min = max(0, noise_floor - margin)
            y_max = peak + margin * 2

        if y_max > y_min:
            self.plot_widget.setYRange(y_min, y_max, padding=0)

    def _setup_context_menu(self):
        """中文右键菜单（替换 pyqtgraph 英文菜单）"""
        self.plot_widget.getPlotItem().setMenuEnabled(False)
        self.plot_widget.getViewBox().setMenuEnabled(False)
        self.plot_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.plot_widget.customContextMenuRequested.connect(self._show_context_menu)

    def _show_context_menu(self, pos):
        from PySide6.QtWidgets import QMenu
        vb = self.plot_widget.getViewBox()
        menu = QMenu(self)

        act_all = menu.addAction("查看全部")
        act_all.triggered.connect(lambda: vb.autoRange())

        menu.addSeparator()

        x_menu = menu.addMenu("X 轴")
        act_x_auto = x_menu.addAction("自动")
        act_x_auto.setCheckable(True)
        act_x_auto.setChecked(bool(vb.state['autoRange'][0]))
        act_x_auto.triggered.connect(lambda: vb.enableAutoRange(axis=0))
        act_x_man = x_menu.addAction("手动")
        act_x_man.setCheckable(True)
        act_x_man.setChecked(not bool(vb.state['autoRange'][0]))
        act_x_man.triggered.connect(lambda: vb.disableAutoRange(axis=0))

        y_menu = menu.addMenu("Y 轴")
        act_y_auto = y_menu.addAction("自动")
        act_y_auto.setCheckable(True)
        act_y_auto.setChecked(bool(vb.state['autoRange'][1]))
        act_y_auto.triggered.connect(lambda: vb.enableAutoRange(axis=1))
        act_y_man = y_menu.addAction("手动")
        act_y_man.setCheckable(True)
        act_y_man.setChecked(not bool(vb.state['autoRange'][1]))
        act_y_man.triggered.connect(lambda: vb.disableAutoRange(axis=1))

        menu.addSeparator()

        mode_menu = menu.addMenu("鼠标模式")
        act_3btn = mode_menu.addAction("三键模式（平移/缩放）")
        act_3btn.triggered.connect(
            lambda: self.plot_widget.getPlotItem().setMouseEnabled(x=True, y=True))
        act_1btn = mode_menu.addAction("单键模式（仅缩放）")
        act_1btn.triggered.connect(
            lambda: self.plot_widget.setMouseEnabled(x=False, y=False))

        menu.exec(self.plot_widget.mapToGlobal(pos))
