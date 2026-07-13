"""发送面板 — 文本/HEX 输入，定时发送，文件发送，发送历史"""

import os
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
    QCheckBox, QPushButton, QComboBox, QSpinBox,
    QLabel, QFileDialog, QMessageBox
)
from PySide6.QtGui import QFont

from app.data.data_parser import DataParser


NEWLINE_OPTIONS = {
    "\\r\\n (CRLF)": b"\r\n",
    "\\r (CR)": b"\r",
    "\\n (LF)": b"\n",
    "None": b"",
}


class SendPanel(QWidget):
    """发送面板"""

    send_requested = Signal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hex_mode = False
        self._send_history: list[str] = []
        self._periodic_timer = QTimer(self)
        self._periodic_timer.timeout.connect(self._periodic_send)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # ---- 发送模式工具栏 ----
        mode_bar = QHBoxLayout()

        self.hex_check = QCheckBox("HEX 发送")
        self.hex_check.toggled.connect(self._on_hex_toggled)
        mode_bar.addWidget(self.hex_check)

        mode_bar.addWidget(QLabel("换行:"))
        self.newline_combo = QComboBox()
        self.newline_combo.addItems(list(NEWLINE_OPTIONS.keys()))
        self.newline_combo.setCurrentText("\\r\\n (CRLF)")
        mode_bar.addWidget(self.newline_combo)

        mode_bar.addStretch()
        layout.addLayout(mode_bar)

        # ---- 发送文本区 ----
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText("在此输入要发送的数据...\nHEX 模式: AA BB 0F 1C")
        font = QFont("Cascadia Code", 11)
        font.setStyleHint(QFont.Monospace)
        self.text_edit.setFont(font)
        self.text_edit.setMaximumHeight(160)
        layout.addWidget(self.text_edit)

        # ---- 发送控制栏 ----
        ctrl_bar = QHBoxLayout()

        self.send_btn = QPushButton("📤 发送")
        self.send_btn.setMinimumWidth(80)
        self.send_btn.clicked.connect(self._send_with_feedback)
        ctrl_bar.addWidget(self.send_btn)

        ctrl_bar.addWidget(QLabel("定时(ms):"))
        self.periodic_spin = QSpinBox()
        self.periodic_spin.setRange(0, 60000)
        self.periodic_spin.setValue(0)
        self.periodic_spin.setSuffix(" ms")
        self.periodic_spin.setToolTip("0 = 关闭定时发送")
        self.periodic_spin.valueChanged.connect(self._on_periodic_changed)
        ctrl_bar.addWidget(self.periodic_spin)

        file_btn = QPushButton("📁 发送文件")
        file_btn.clicked.connect(self._send_file)
        ctrl_bar.addWidget(file_btn)

        ctrl_bar.addStretch()

        ctrl_bar.addWidget(QLabel("历史:"))
        self.history_combo = QComboBox()
        self.history_combo.setEditable(True)
        self.history_combo.setMinimumWidth(120)
        self.history_combo.setToolTip("发送历史记录")
        self.history_combo.activated.connect(self._on_history_selected)
        ctrl_bar.addWidget(self.history_combo)

        layout.addLayout(ctrl_bar)

    # ---- 公共接口 ----

    def restore_state(self, settings: dict):
        self.hex_check.setChecked(settings.get("hex_mode", False))
        newline_keys = list(NEWLINE_OPTIONS.keys())
        nl = settings.get("newline_type", "\\r\\n (CRLF)")
        if nl in NEWLINE_OPTIONS:
            self.newline_combo.setCurrentText(nl)
        self.periodic_spin.setValue(settings.get("periodic_ms", 0))
        self._send_history = settings.get("history", [])
        self._update_history_combo()

    def get_state(self) -> dict:
        return {
            "hex_mode": self.hex_check.isChecked(),
            "newline_type": self.newline_combo.currentText(),
            "periodic_ms": self.periodic_spin.value(),
            "history": self._send_history,
        }

    # ---- 内部方法 ----

    def _send(self):
        data = self._get_send_data()
        if not data:
            return
        self.send_requested.emit(data)

        # 添加到历史
        text = self.text_edit.toPlainText()
        if text and (not self._send_history or self._send_history[-1] != text):
            self._send_history.append(text)
            if len(self._send_history) > 20:
                self._send_history = self._send_history[-20:]
            self._update_history_combo()

    def _send_with_feedback(self):
        """发送并闪烁按钮反馈"""
        self._send()
        # 按钮短暂变色
        orig = self.send_btn.styleSheet()
        self.send_btn.setStyleSheet(
            "background-color: #4ECDC4; color: #1E1E2E; font-weight: bold;"
            "border-radius: 4px; padding: 5px 14px;")
        from PySide6.QtCore import QTimer
        QTimer.singleShot(120, lambda: self.send_btn.setStyleSheet(orig))

    def _periodic_send(self):
        if self.periodic_spin.value() > 0:
            self._send()

    def _send_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择要发送的文件", "",
            "所有文件 (*.*);;文本文件 (*.txt);;二进制文件 (*.bin)")
        if not path:
            return

        try:
            with open(path, "rb") as f:
                data = f.read()
            # 大文件分块发送
            chunk_size = 4096
            for i in range(0, len(data), chunk_size):
                chunk = data[i:i + chunk_size]
                self.send_requested.emit(chunk)
        except Exception as e:
            QMessageBox.warning(self, "发送文件", f"读取文件失败: {e}")

    def _get_send_data(self) -> bytes | None:
        text = self.text_edit.toPlainText()
        if not text.strip():
            return None

        if self.hex_check.isChecked():
            data = DataParser.hex_str_to_bytes(text)
        else:
            data = text.encode("utf-8")

        # 追加换行
        nl_key = self.newline_combo.currentText()
        nl = NEWLINE_OPTIONS.get(nl_key, b"\r\n")
        if nl:
            data = data + nl

        return data

    def _on_hex_toggled(self, checked: bool):
        self._hex_mode = checked
        if checked:
            self.text_edit.setPlaceholderText("HEX 格式: AA BB 0F 1C (空格分隔)")
        else:
            self.text_edit.setPlaceholderText("在此输入要发送的数据...")

    def _on_periodic_changed(self, value: int):
        if value > 0:
            self._periodic_timer.start(value)
        else:
            self._periodic_timer.stop()

    def _on_history_selected(self, idx: int):
        if 0 <= idx < len(self._send_history):
            self.text_edit.setPlainText(self._send_history[idx])

    def _update_history_combo(self):
        self.history_combo.clear()
        for h in self._send_history:
            # 截短显示
            short = h[:40] + "..." if len(h) > 40 else h
            self.history_combo.addItem(short)
