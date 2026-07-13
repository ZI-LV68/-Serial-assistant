"""通道配置控件"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QCheckBox, QLabel, QFrame
)
from app.ui.styles import CHANNEL_COLORS


class ChannelConfig(QWidget):
    """通道启/禁用 + 颜色指示器"""

    channels_changed = Signal(list)   # list[bool]

    def __init__(self, parent=None, num_channels: int = 8):
        super().__init__(parent)
        self._num_channels = num_channels
        self._checks: list[QCheckBox] = []
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(8)

        layout.addWidget(QLabel("通道:"))

        for ch in range(self._num_channels):
            color = CHANNEL_COLORS[ch % len(CHANNEL_COLORS)]

            # 颜色指示点
            dot = QLabel("●")
            dot.setStyleSheet(f"color: {color}; font-size: 10px; background: transparent;")

            check = QCheckBox(f"CH{ch}")
            check.setChecked(ch < 4)  # 默认启用前 4 通道
            check.setStyleSheet(f"color: {color}; background: transparent;")
            check.toggled.connect(self._emit_change)
            self._checks.append(check)

            layout.addWidget(dot)
            layout.addWidget(check)

        layout.addStretch()

    def _emit_change(self):
        self.channels_changed.emit([c.isChecked() for c in self._checks])

    def enabled_channels(self) -> list[int]:
        return [i for i, c in enumerate(self._checks) if c.isChecked()]
