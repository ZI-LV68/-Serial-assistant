"""FFT 设置对话框"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QComboBox, QDoubleSpinBox, QSpinBox, QCheckBox,
    QPushButton, QDialogButtonBox, QGroupBox, QLabel,
)


FFT_SIZES = [256, 512, 1024, 2048, 4096, 8192]
WINDOWS = ["Rectangular", "Hann", "Hamming", "Blackman", "Blackman-Harris", "FlatTop"]


class FFTSettingsDialog(QDialog):
    """FFT 参数配置对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("FFT 设置")
        self.setMinimumWidth(360)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        form = QFormLayout()

        self.size_combo = QComboBox()
        self.size_combo.addItems([str(s) for s in FFT_SIZES])
        self.size_combo.setCurrentText("1024")
        form.addRow("FFT 点数:", self.size_combo)

        self.window_combo = QComboBox()
        self.window_combo.addItems(WINDOWS)
        self.window_combo.setCurrentText("Hann")
        form.addRow("窗函数:", self.window_combo)

        self.fs_spin = QDoubleSpinBox()
        self.fs_spin.setRange(1, 10000000)
        self.fs_spin.setValue(1000)
        self.fs_spin.setDecimals(0)
        self.fs_spin.setSuffix(" Hz")
        form.addRow("采样率:", self.fs_spin)

        self.channel_spin = QSpinBox()
        self.channel_spin.setRange(0, 7)
        self.channel_spin.setValue(0)
        self.channel_spin.setPrefix("CH")
        form.addRow("分析通道:", self.channel_spin)

        self.peaks_spin = QSpinBox()
        self.peaks_spin.setRange(1, 50)
        self.peaks_spin.setValue(10)
        form.addRow("最大峰值数:", self.peaks_spin)

        self.db_check = QCheckBox("使用 dB 刻度")
        self.db_check.setChecked(True)
        form.addRow("", self.db_check)

        layout.addLayout(form)

        # 按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_values(self) -> dict:
        return {
            "size": int(self.size_combo.currentText()),
            "window": self.window_combo.currentText(),
            "sample_rate": self.fs_spin.value(),
            "channel": self.channel_spin.value(),
            "max_peaks": self.peaks_spin.value(),
            "y_mode": "dB" if self.db_check.isChecked() else "linear",
        }

    def set_values(self, values: dict):
        self.size_combo.setCurrentText(str(values.get("size", 1024)))
        self.window_combo.setCurrentText(values.get("window", "Hann"))
        self.fs_spin.setValue(values.get("sample_rate", 1000.0))
        self.channel_spin.setValue(values.get("channel", 0))
        self.peaks_spin.setValue(values.get("max_peaks", 10))
        self.db_check.setChecked(values.get("y_mode", "dB") == "dB")
