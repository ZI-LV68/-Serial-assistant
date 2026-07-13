"""接收面板 — 文本/HEX 显示，带时间戳、暂停、保存"""

import time
from datetime import datetime
from PySide6.QtCore import Qt, Signal, QRect
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
    QCheckBox, QPushButton, QLabel, QComboBox, QFileDialog, QMessageBox
)
from PySide6.QtGui import QFont, QTextCursor, QPainter, QColor, QWheelEvent


# 时间戳格式选项
TS_OPTIONS = {
    "关闭": "off",
    "完整 [HH:MM:SS.mmm]": "full",
    "简洁 [SS.mmm]": "short",
}
TS_REVERSE = {v: k for k, v in TS_OPTIONS.items()}


class _LineNumberArea(QWidget):
    """行号侧边栏 — 给定宽度，高度跟随 editor"""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor("#11111B"))

        block = self.editor.firstVisibleBlock()
        block_number = block.blockNumber()
        offset = self.editor.contentOffset()
        top = self.editor.blockBoundingGeometry(block).translated(offset).top()
        bottom = top + self.editor.blockBoundingRect(block).height()

        fm = self.editor.fontMetrics()
        w = self.width() - 6
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                painter.setPen(QColor("#585B70"))
                painter.setFont(self.editor.font())
                painter.drawText(
                    0, int(top), w, fm.height(),
                    Qt.AlignRight | Qt.AlignVCenter, number)
            block = block.next()
            top = bottom
            bottom = top + self.editor.blockBoundingRect(block).height()
            block_number += 1


class ReceivePanel(QWidget):
    """接收数据显示面板"""

    MAX_LINES = 50000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._paused = False
        self._hex_mode = False
        self._ts_mode = "full"  # "off" | "full" | "short"
        self._auto_newline = True
        self._echo_enabled = False
        self._line_count = 0
        self._paused_buffer: list[str] = []
        self._clear_clicks = 0  # 清空确认计数
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # ---- 工具栏 ----
        toolbar = QHBoxLayout()

        self.hex_check = QCheckBox("HEX 显示")
        self.hex_check.toggled.connect(self._on_hex_toggled)
        toolbar.addWidget(self.hex_check)

        toolbar.addWidget(QLabel("时间戳:"))
        self.ts_combo = QComboBox()
        self.ts_combo.addItems(["完整 [HH:MM:SS.mmm]", "简洁 [SS.mmm]", "关闭"])
        self.ts_combo.setCurrentIndex(0)
        self.ts_combo.currentTextChanged.connect(self._on_ts_changed)
        toolbar.addWidget(self.ts_combo)

        self.nl_check = QCheckBox("自动换行")
        self.nl_check.setChecked(True)
        self.nl_check.toggled.connect(self._on_nl_toggled)
        toolbar.addWidget(self.nl_check)

        self.echo_check = QCheckBox("回显")
        self.echo_check.toggled.connect(self._on_echo_toggled)
        toolbar.addWidget(self.echo_check)

        toolbar.addStretch()

        self.pause_btn = QPushButton("⏯ 暂停")
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self._on_pause_toggled)
        toolbar.addWidget(self.pause_btn)

        clear_btn = QPushButton("🗑 清空")
        clear_btn.clicked.connect(self.clear)
        toolbar.addWidget(clear_btn)

        save_btn = QPushButton("💾 保存")
        save_btn.clicked.connect(self._save)
        toolbar.addWidget(save_btn)

        layout.addLayout(toolbar)

        # ---- 文本显示区（行号 + 文本框） ----
        text_container = QHBoxLayout()
        text_container.setSpacing(0)
        text_container.setContentsMargins(0, 0, 0, 0)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setLineWrapMode(QPlainTextEdit.NoWrap)
        font = QFont("Consolas", 11)
        font.setStyleHint(QFont.Monospace)
        font.setFamilies(["Consolas", "Microsoft YaHei", "SimSun"])
        self.text_edit.setFont(font)
        self.text_edit.setMaximumBlockCount(self.MAX_LINES)

        # 行号侧边栏
        self._line_area = _LineNumberArea(self.text_edit)
        self.text_edit.blockCountChanged.connect(self._update_line_area_width)
        self.text_edit.updateRequest.connect(self._update_line_area)
        self._update_line_area_width()

        text_container.addWidget(self._line_area)
        text_container.addWidget(self.text_edit, stretch=1)

        layout.addLayout(text_container)

        # Ctrl+滚轮 缩放字体
        self.text_edit.wheelEvent = self._wheel_event

    # ---- 公共接口 ----

    def append(self, text: str, timestamp_ns: float | None = None):
        """追加接收到的文本"""
        if not text:
            return

        if self._paused:
            self._paused_buffer.append(text)
            return

        self._append_text(text, timestamp_ns)

    def append_echo(self, text: str):
        """追加回显文本（发送的数据）"""
        if self._echo_enabled and not self._paused:
            prefix = self._format_timestamp(None)
            self.text_edit.appendPlainText(f"{prefix}[TX] {text}")

    def clear(self):
        """清空接收区（需双击确认）"""
        self._clear_clicks += 1
        if self._clear_clicks < 2:
            self._status_msg("再次点击清空确认")
            return
        self._clear_clicks = 0
        self.text_edit.clear()
        self._paused_buffer.clear()
        self._line_count = 0
        self._status_msg("已清空")

    def _status_msg(self, msg: str):
        """临时在状态栏或气泡中显示消息（通过 main_window）"""
        w = self.window()
        if w and hasattr(w, 'statusBar'):
            w.statusBar().showMessage(msg, 2000)

    def get_all_text(self) -> str:
        return self.text_edit.toPlainText()

    def restore_state(self, settings: dict):
        self.hex_check.setChecked(settings.get("hex_mode", False))
        ts_mode = settings.get("ts_mode", "full")
        key = TS_REVERSE.get(ts_mode, "完整 [HH:MM:SS.mmm]")
        idx = self.ts_combo.findText(key)
        if idx >= 0:
            self.ts_combo.setCurrentIndex(idx)
        self.nl_check.setChecked(settings.get("auto_newline", True))
        self.echo_check.setChecked(settings.get("echo", False))

    def get_state(self) -> dict:
        return {
            "hex_mode": self.hex_check.isChecked(),
            "ts_mode": self._ts_mode,
            "auto_newline": self.nl_check.isChecked(),
            "echo": self.echo_check.isChecked(),
        }

    # ---- 内部方法 ----

    def _append_text(self, text: str, timestamp_ns: float | None):
        """实际追加文本到控件"""
        prefix = self._format_timestamp(timestamp_ns)

        # 统一换行符：\r\n 和 \r → \n（Qt 只认 \n 为段落分隔符）
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        if self._auto_newline and not text.endswith("\n"):
            text = text + "\n"

        display = prefix + text
        self.text_edit.appendPlainText(display)

    def _format_timestamp(self, timestamp_ns: float | None) -> str:
        """根据当前时间戳模式生成前缀"""
        if self._ts_mode == "off":
            return ""

        if timestamp_ns:
            t = time.localtime(timestamp_ns / 1e9)
            if self._ts_mode == "short":
                # 只显示 秒.毫秒
                return f"[{t.tm_sec:02d}.{(timestamp_ns % 1e9) / 1e6:03.0f}] "
            else:  # full
                ts = time.strftime("%H:%M:%S.", t)
                return f"[{ts}{(timestamp_ns % 1e9) / 1e6:03.0f}] "
        else:
            if self._ts_mode == "short":
                return f"[{datetime.now().strftime('%S.%f')[:-3]}] "
            else:
                return f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] "

    # ---- 槽 ----

    def _on_hex_toggled(self, checked: bool):
        self._hex_mode = checked

    def _on_ts_changed(self, text: str):
        self._ts_mode = TS_OPTIONS.get(text, "full")

    # ---- 行号 ----

    def _update_line_area_width(self):
        digits = max(2, len(str(self.text_edit.blockCount())))
        w = 4 + self.text_edit.fontMetrics().horizontalAdvance('9') * (digits + 1)
        self._line_area.setFixedWidth(w)

    def _update_line_area(self, rect, dy):
        if dy:
            self._line_area.scroll(0, dy)
        else:
            self._line_area.update(0, rect.y(), self._line_area.width(), rect.height())

    # ---- Ctrl+滚轮 字体缩放 ----

    def _wheel_event(self, event: QWheelEvent):
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            font = self.text_edit.font()
            size = font.pointSize()
            if delta > 0 and size < 48:
                font.setPointSize(size + 1)
            elif delta < 0 and size > 6:
                font.setPointSize(size - 1)
            self.text_edit.setFont(font)
            event.accept()
        else:
            QPlainTextEdit.wheelEvent(self.text_edit, event)

    def _on_nl_toggled(self, checked: bool):
        self._auto_newline = checked

    def _on_echo_toggled(self, checked: bool):
        self._echo_enabled = checked

    def _on_pause_toggled(self, checked: bool):
        self._paused = checked
        if not checked and self._paused_buffer:
            # 恢复时转储缓冲区
            for txt in self._paused_buffer:
                self._append_text(txt, None)
            self._paused_buffer.clear()

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "保存接收数据", "received_data.txt",
            "文本文件 (*.txt);;日志文件 (*.log);;所有文件 (*.*)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.text_edit.toPlainText())
