"""串口配置栏 — 紧凑的顶部工具栏"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QComboBox, QPushButton,
    QLabel, QCheckBox, QFrame
)
import serial

from app.config.serial_config import SerialConfig
from app.serial_comm.port_manager import PortInfo
from app.ui.styles import BTN_OPEN, BTN_CLOSE, STATUS_CONNECTED, STATUS_DISCONNECTED


class SerialConfigBar(QWidget):
    """串口配置栏：端口选择、参数配置、打开/关闭"""

    open_requested = Signal(object)    # SerialConfig
    close_requested = Signal()
    dtr_toggled = Signal(bool)
    rts_toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_open = False
        self._build_ui()
        self.setMaximumHeight(56)

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        # ---- 端口选择 ----
        layout.addWidget(QLabel("端口:"))
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(100)
        self.port_combo.setToolTip("选择串口 / 点击最后一项刷新")
        self.port_combo.activated.connect(self._on_port_combo_activated)
        layout.addWidget(self.port_combo)

        # ---- 波特率 ----
        layout.addWidget(QLabel("波特率:"))
        self.baud_combo = QComboBox()
        self.baud_combo.setEditable(True)
        self.baud_combo.setMinimumWidth(100)
        for br in SerialConfig.default_baudrates():
            self.baud_combo.addItem(str(br))
        self.baud_combo.setCurrentText("115200")
        layout.addWidget(self.baud_combo)

        # ---- 数据位 ----
        layout.addWidget(QLabel("数据位:"))
        self.data_bits_combo = QComboBox()
        self.data_bits_combo.addItems(["8", "7", "6", "5"])
        self.data_bits_combo.setCurrentText("8")
        layout.addWidget(self.data_bits_combo)

        # ---- 停止位 ----
        layout.addWidget(QLabel("停止位:"))
        self.stop_bits_combo = QComboBox()
        self.stop_bits_combo.addItems(["1", "1.5", "2"])
        layout.addWidget(self.stop_bits_combo)

        # ---- 校验位 ----
        layout.addWidget(QLabel("校验:"))
        self.parity_combo = QComboBox()
        self.parity_combo.addItems(["None", "Even", "Odd", "Mark", "Space"])
        layout.addWidget(self.parity_combo)

        # ---- 流控 ----
        layout.addWidget(QLabel("流控:"))
        self.flow_combo = QComboBox()
        self.flow_combo.addItems(["None", "RTS/CTS", "XON/XOFF"])
        layout.addWidget(self.flow_combo)

        # ---- 分隔线 ----
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("color: #313244;")
        layout.addWidget(sep)

        # ---- DTR / RTS ----
        self.dtr_check = QCheckBox("DTR")
        self.dtr_check.toggled.connect(self.dtr_toggled.emit)
        layout.addWidget(self.dtr_check)

        self.rts_check = QCheckBox("RTS")
        self.rts_check.toggled.connect(self.rts_toggled.emit)
        layout.addWidget(self.rts_check)

        # ---- 分隔线 ----
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.VLine)
        sep2.setStyleSheet("color: #313244;")
        layout.addWidget(sep2)

        # ---- 打开/关闭按钮 ----
        self.open_btn = QPushButton("🔌 打开")
        self.open_btn.setObjectName("openBtn")
        self.open_btn.setMinimumWidth(90)
        self.open_btn.clicked.connect(self._on_open_clicked)
        layout.addWidget(self.open_btn)

        # ---- RX/TX 计数 ----
        self.rx_label = QLabel("RX: 0")
        self.tx_label = QLabel("TX: 0")
        self.rx_label.setStyleSheet(f"color: {STATUS_DISCONNECTED}; font-size: 11px;")
        self.tx_label.setStyleSheet(f"color: {STATUS_DISCONNECTED}; font-size: 11px;")
        layout.addWidget(self.rx_label)
        layout.addWidget(self.tx_label)

        layout.addStretch()

    # --- 公共接口 ---

    def update_port_list(self, ports: list[PortInfo]):
        """PortManager.ports_changed 的槽"""
        current = self.port_combo.currentText()
        self.port_combo.clear()
        for p in ports:
            label = f"{p.device} - {p.description}" if p.description else p.device
            self.port_combo.addItem(label, p.device)
        # 尝试恢复选择
        if current:
            idx = self.port_combo.findText(current)
            if idx >= 0:
                self.port_combo.setCurrentIndex(idx)
        self.port_combo.addItem("🔄 刷新")

    def on_port_added(self, info: PortInfo):
        """新设备插入时的提示高亮"""
        pass  # 可扩展：加粗显示、弹出提示

    def on_port_removed(self, device: str):
        """设备移除提示"""
        current_device = self.port_combo.currentData()
        if current_device == device:
            # 当前使用的端口被拔了
            pass

    def _on_port_combo_activated(self, idx: int):
        """端口下拉选择 — 最后一项是刷新"""
        if self.port_combo.itemText(idx) == "🔄 刷新":
            self.port_combo.setCurrentIndex(max(0, idx - 1))

    def get_config(self) -> SerialConfig:
        """从 UI 控件读取当前配置"""
        data_bits_map = SerialConfig.data_bits_map()
        stop_bits_map = SerialConfig.stop_bits_map()
        parity_map = SerialConfig.parity_map()
        flow_map = SerialConfig.flow_control_map()

        device = self.port_combo.currentData() or self.port_combo.currentText().split(" - ")[0]

        flow = self.flow_combo.currentText()
        flow_cfg = flow_map.get(flow, {"xonxoff": False, "rtscts": False, "dsrdtr": False})

        return SerialConfig(
            port=device,
            baudrate=int(self.baud_combo.currentText() or "115200"),
            bytesize=data_bits_map.get(self.data_bits_combo.currentText(), serial.EIGHTBITS),
            parity=parity_map.get(self.parity_combo.currentText(), serial.PARITY_NONE),
            stopbits=stop_bits_map.get(self.stop_bits_combo.currentText(), serial.STOPBITS_ONE),
            xonxoff=flow_cfg["xonxoff"],
            rtscts=flow_cfg["rtscts"],
            dsrdtr=flow_cfg["dsrdtr"],
            dtr=self.dtr_check.isChecked(),
            rts=self.rts_check.isChecked(),
        )

    def set_connected_state(self, connected: bool):
        """更新 UI 的连接状态"""
        self._is_open = connected
        if connected:
            self.open_btn.setText("⏹ 关闭")
            self.open_btn.setObjectName("closeBtn")
        else:
            self.open_btn.setText("🔌 打开")
            self.open_btn.setObjectName("openBtn")
        # 强制刷新样式
        self.open_btn.style().unpolish(self.open_btn)
        self.open_btn.style().polish(self.open_btn)

        # 连接后禁用参数修改
        for w in [self.baud_combo, self.data_bits_combo, self.stop_bits_combo,
                   self.parity_combo, self.flow_combo, self.dtr_check, self.rts_check]:
            w.setEnabled(not connected)
        self.port_combo.setEnabled(not connected)

    def update_counters(self, rx: int, tx: int):
        self.rx_label.setText(f"RX: {self._format_bytes(rx)}")
        self.tx_label.setText(f"TX: {self._format_bytes(tx)}")
        self.rx_label.setStyleSheet(f"color: {STATUS_CONNECTED if self._is_open else STATUS_DISCONNECTED}; font-size: 11px;")
        self.tx_label.setStyleSheet(f"color: {STATUS_CONNECTED if self._is_open else STATUS_DISCONNECTED}; font-size: 11px;")

    def _on_open_clicked(self):
        if self._is_open:
            self.close_requested.emit()
        else:
            self.open_requested.emit(self.get_config())

    @staticmethod
    def _format_bytes(n: int) -> str:
        if n < 1024:
            return str(n)
        elif n < 1048576:
            return f"{n / 1024:.1f}K"
        else:
            return f"{n / 1048576:.1f}M"
