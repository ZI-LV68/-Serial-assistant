"""日志控制控件"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QLabel, QFileDialog
)

from app.data.logger import DataLogger


class LogControl(QWidget):
    """日志开始/停止/路径显示"""

    start_requested = Signal(str)   # path
    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._logging = False
        self._path = ""
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)

        self.status_label = QLabel("⏹ 未记录")
        self.status_label.setStyleSheet("color: #888888; font-size: 12px;")
        layout.addWidget(self.status_label)

        self.path_label = QLabel("")
        self.path_label.setStyleSheet("color: #A6ADC8; font-size: 11px;")
        layout.addWidget(self.path_label, stretch=1)

        self.action_btn = QPushButton("▶ 开始记录")
        self.action_btn.clicked.connect(self._toggle)
        layout.addWidget(self.action_btn)

    def _toggle(self):
        if self._logging:
            self.stop_requested.emit()
        else:
            path, _ = QFileDialog.getSaveFileName(
                self, "选择日志保存路径", "serial_log.txt",
                "文本文件 (*.txt);;日志文件 (*.log);;所有文件 (*.*)")
            if path:
                self._path = path
                self.start_requested.emit(path)

    def set_logging_state(self, logging: bool):
        self._logging = logging
        if logging:
            self.status_label.setText("⏺ 记录中")
            self.status_label.setStyleSheet("color: #FF6B6B; font-size: 12px;")
            self.action_btn.setText("⏹ 停止记录")
            self.path_label.setText(self._path)
        else:
            self.status_label.setText("⏹ 未记录")
            self.status_label.setStyleSheet("color: #888888; font-size: 12px;")
            self.action_btn.setText("▶ 开始记录")
