"""关于对话框"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton
from PySide6.QtGui import QFont


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("关于")
        self.setFixedSize(360, 310)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(6)

        title = QLabel("电赛串口调试助手")
        title.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #4ECDC4; background: transparent;")
        layout.addWidget(title)

        version = QLabel("v1.0.0")
        version.setAlignment(Qt.AlignCenter)
        version.setStyleSheet("color: #A6ADC8; background: transparent;")
        layout.addWidget(version)

        desc = QLabel("专为电子设计竞赛打造的串口调试工具\n"
                      "支持波形显示 · FFT 频谱分析 · 数据记录")
        desc.setAlignment(Qt.AlignCenter)
        desc.setStyleSheet("color: #CDD6F4; background: transparent; font-size: 12px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        layout.addSpacing(8)

        author = QLabel("作者：ZILV")
        author.setAlignment(Qt.AlignCenter)
        author.setStyleSheet("color: #CDD6F4; background: transparent; font-size: 13px; font-weight: bold;")
        layout.addWidget(author)

        contact = QLabel("QQ：2720994003")
        contact.setAlignment(Qt.AlignCenter)
        contact.setStyleSheet("color: #74C7EC; background: transparent; font-size: 12px;")
        contact.setOpenExternalLinks(False)
        layout.addWidget(contact)

        layout.addSpacing(4)

        tech = QLabel("Python + PySide6 + pyqtgraph + pyserial")
        tech.setAlignment(Qt.AlignCenter)
        tech.setStyleSheet("color: #6C7086; background: transparent; font-size: 11px;")
        layout.addWidget(tech)

        close_btn = QPushButton("确定")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignCenter)
