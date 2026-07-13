"""串口枚举与热插拔检测"""

from collections import namedtuple
from typing import List, Optional
import serial.tools.list_ports
from PySide6.QtCore import QObject, QTimer, Signal

# 电赛常用芯片关键词
_COMPETITION_VENDORS = [
    "STMicroelectronics", "TI", "MSP430", "CH340", "CH341",
    "CP210", "FTDI", "Silicon Labs", "STM", "Arduino",
    "DAP", "J-Link", "STLink", "ST-Link", "CMSIS-DAP",
]

PortInfo = namedtuple("PortInfo",
                      ["device", "description", "hwid", "vid", "pid", "manufacturer"])


class PortManager(QObject):
    """定期枚举串口，检测热插拔"""

    ports_changed = Signal(list)   # 完整端口列表变化时发出
    port_added = Signal(object)     # PortInfo
    port_removed = Signal(str)      # device name

    def __init__(self, parent=None, poll_interval_ms: int = 1500):
        super().__init__(parent)
        self._poll_interval = poll_interval_ms
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._known_ports: dict[str, PortInfo] = {}
        self._active_ports: list[PortInfo] = []

    def start(self):
        """开始轮询"""
        self._poll()  # 立即执行一次
        self._timer.start(self._poll_interval)

    def stop(self):
        self._timer.stop()

    def _poll(self):
        try:
            ports = list(serial.tools.list_ports.comports())
        except Exception:
            return

        current: dict[str, PortInfo] = {}
        for p in ports:
            info = PortInfo(
                device=p.device,
                description=p.description or "",
                hwid=p.hwid or "",
                vid=p.vid,
                pid=p.pid,
                manufacturer=p.manufacturer or "",
            )
            current[p.device] = info

        # 检测新增/移除
        old_devices = set(self._known_ports.keys())
        new_devices = set(current.keys())

        added = new_devices - old_devices
        removed = old_devices - new_devices

        for dev in removed:
            self.port_removed.emit(dev)

        for dev in added:
            self.port_added.emit(current[dev])

        self._known_ports = current
        self._active_ports = sorted(current.values(), key=lambda x: x.device)

        if added or removed:
            self.ports_changed.emit(self._active_ports)

    def is_competition_device(self, info: PortInfo) -> bool:
        """判断是否为电赛常见设备"""
        text = (info.description + " " + info.manufacturer).lower()
        for keyword in _COMPETITION_VENDORS:
            if keyword.lower() in text:
                return True
        return False
