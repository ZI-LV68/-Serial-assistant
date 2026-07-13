"""时域波形视图 — pyqtgraph 实时滚动波形"""

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QSpinBox, QCheckBox, QLabel
)

from app.data.signal_buffer import SignalBuffer
from app.ui.styles import CHANNEL_COLORS


class WaveformView(QWidget):
    """多通道时域波形显示"""

    def __init__(self, signal_buffer: SignalBuffer, parent=None):
        super().__init__(parent)
        self._buffer = signal_buffer
        self._curves: list[pg.PlotDataItem] = []
        self._paused = False
        self._window_size = 1000
        self._auto_scale = True
        self._num_channels = 8
        self._enabled_channels: list[int] = list(range(4))
        self._last_total: int = 0  # 上次的总样本数，用于独立检测增量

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

        clear_btn = QPushButton("🗑 清除")
        clear_btn.clicked.connect(self._on_clear)
        toolbar.addWidget(clear_btn)

        toolbar.addWidget(QLabel("窗口:"))
        self.window_spin = QSpinBox()
        self.window_spin.setRange(100, 50000)
        self.window_spin.setValue(1000)
        self.window_spin.setSingleStep(500)
        self.window_spin.valueChanged.connect(self._on_window_changed)
        toolbar.addWidget(self.window_spin)

        self.auto_scale_check = QCheckBox("自动 Y 轴")
        self.auto_scale_check.setChecked(True)
        self.auto_scale_check.toggled.connect(self._on_auto_scale)
        toolbar.addWidget(self.auto_scale_check)

        auto_btn = QPushButton("🔍 AUTO")
        auto_btn.setToolTip("自动缩放 X/Y 轴以适配当前波形")
        auto_btn.clicked.connect(self._on_auto)
        toolbar.addWidget(auto_btn)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        # ---- pyqtgraph 绘图区域 ----
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("#181825")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setLabel("bottom", "样本点")
        self.plot_widget.setLabel("left", "幅度")
        self.plot_widget.getPlotItem().getAxis("bottom").setPen(pg.mkPen(color="#585B70"))
        self.plot_widget.getPlotItem().getAxis("left").setPen(pg.mkPen(color="#585B70"))
        self.plot_widget.setMouseEnabled(x=True, y=True)
        self.plot_widget.enableAutoRange(axis=pg.ViewBox.XYAxes)
        self._setup_context_menu()

        # 添加图例
        self.plot_widget.addLegend(offset=(-10, 10))

        layout.addWidget(self.plot_widget, stretch=1)

        # ---- 初始曲线 ----
        self.set_channels(self._enabled_channels)

    def set_channels(self, enabled_channels: list[int]):
        """更新启用的通道"""
        self._enabled_channels = enabled_channels
        # 清除现有曲线
        self.plot_widget.clear()
        self.plot_widget.addLegend(offset=(-10, 10))
        self._curves = []

        for idx in enabled_channels:
            color = CHANNEL_COLORS[idx % len(CHANNEL_COLORS)]
            curve = self.plot_widget.plot(
                [], [],
                pen=pg.mkPen(color=color, width=1.5),
                name=f"CH{idx}",
            )
            curve.setDownsampling(auto=True, method='peak')
            self._curves.append((idx, curve))

        # 恢复网格
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)

    def refresh(self):
        """由 PlotRefreshTimer 调用，更新波形显示"""
        if self._paused:
            return

        cur_total = self._buffer.total_samples
        if cur_total == self._last_total:
            return
        self._last_total = cur_total

        y_min, y_max = float("inf"), float("-inf")

        for ch_idx, curve in self._curves:
            y_data = self._buffer.get_channel(ch_idx, self._window_size)
            if len(y_data) == 0:
                continue

            x_data = np.arange(len(y_data), dtype=np.float64)
            curve.setData(x=x_data, y=y_data, skipFiniteCheck=True)

            if self._auto_scale:
                ch_min = np.min(y_data)
                ch_max = np.max(y_data)
                if ch_min < y_min:
                    y_min = ch_min
                if ch_max > y_max:
                    y_max = ch_max

        if self._auto_scale and y_min < y_max:
            margin = max(0.1, (y_max - y_min) * 0.05)
            self.plot_widget.setYRange(y_min - margin, y_max + margin, padding=0)

    # ---- 槽 ----

    def _on_pause(self, checked: bool):
        self._paused = checked

    def _on_clear(self):
        """清空波形显示（不清数据缓冲区，不影响 FFT）"""
        for _, curve in self._curves:
            curve.setData([], [])
        self.plot_widget.enableAutoRange(axis=pg.ViewBox.XYAxes)

    def _on_window_changed(self, value: int):
        self._window_size = value

    def _on_auto_scale(self, checked: bool):
        self._auto_scale = checked

    def _on_auto(self):
        """AUTO 按钮：一次性自动缩放 X/Y 轴适配当前数据"""
        import numpy as np
        y_min, y_max = float("inf"), float("-inf")
        x_max = 0

        for ch_idx, curve in self._curves:
            y_data = self._buffer.get_channel(ch_idx, self._window_size)
            if len(y_data) == 0:
                continue
            ch_min = np.min(y_data)
            ch_max = np.max(y_data)
            if ch_min < y_min:
                y_min = ch_min
            if ch_max > y_max:
                y_max = ch_max
            if len(y_data) > x_max:
                x_max = len(y_data)

        if y_min < y_max:
            margin = max(0.1, (y_max - y_min) * 0.05)
            self.plot_widget.setYRange(y_min - margin, y_max + margin, padding=0)
        if x_max > 0:
            self.plot_widget.setXRange(0, x_max, padding=0.02)

    def restore_state(self, settings: dict):
        self._window_size = settings.get("window_size", 1000)
        self.window_spin.setValue(self._window_size)
        self._auto_scale = settings.get("auto_scale", True)
        self.auto_scale_check.setChecked(self._auto_scale)
        channels_enabled = settings.get("channels_enabled", [True] * 4 + [False] * 4)
        self._enabled_channels = [i for i, e in enumerate(channels_enabled) if e]
        self.set_channels(self._enabled_channels)

    def get_state(self) -> dict:
        enabled = [i in self._enabled_channels for i in range(self._num_channels)]
        return {
            "window_size": self._window_size,
            "channels_enabled": enabled,
            "auto_scale": self._auto_scale,
        }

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
