"""串口配置数据类"""

from dataclasses import dataclass, field
from PySide6.QtCore import QSettings
import serial


@dataclass
class SerialConfig:
    """不可变的串口配置值对象"""
    port: str = ""
    baudrate: int = 115200
    bytesize: int = serial.EIGHTBITS
    parity: str = serial.PARITY_NONE
    stopbits: float = serial.STOPBITS_ONE
    xonxoff: bool = False
    rtscts: bool = False
    dsrdtr: bool = False

    # DTR/RTS 控制
    dtr: bool = False
    rts: bool = False

    @staticmethod
    def default_baudrates() -> list[int]:
        return [300, 1200, 2400, 4800, 9600, 19200, 38400, 57600,
                115200, 230400, 460800, 921600, 1000000, 2000000,
                3000000, 4000000]

    @staticmethod
    def data_bits_map() -> dict[str, int]:
        return {"5": serial.FIVEBITS, "6": serial.SIXBITS,
                "7": serial.SEVENBITS, "8": serial.EIGHTBITS}

    @staticmethod
    def stop_bits_map() -> dict[str, float]:
        return {"1": serial.STOPBITS_ONE, "1.5": serial.STOPBITS_ONE_POINT_FIVE,
                "2": serial.STOPBITS_TWO}

    @staticmethod
    def parity_map() -> dict[str, str]:
        return {"None": serial.PARITY_NONE, "Even": serial.PARITY_EVEN,
                "Odd": serial.PARITY_ODD, "Mark": serial.PARITY_MARK,
                "Space": serial.PARITY_SPACE}

    @staticmethod
    def flow_control_map() -> dict[str, dict]:
        return {
            "None": {"xonxoff": False, "rtscts": False, "dsrdtr": False},
            "RTS/CTS": {"xonxoff": False, "rtscts": True, "dsrdtr": False},
            "XON/XOFF": {"xonxoff": True, "rtscts": False, "dsrdtr": False},
        }

    def __str__(self) -> str:
        data_bits_rev = {v: k for k, v in self.data_bits_map().items()}
        parity_rev = {v: k for k, v in self.parity_map().items()}
        stop_rev = {v: k for k, v in self.stop_bits_map().items()}
        return (f"{self.port} @ {self.baudrate}-"
                f"{data_bits_rev.get(self.bytesize, '?')}-"
                f"{parity_rev.get(self.parity, '?')}-"
                f"{stop_rev.get(self.stopbits, '?')}")

    def save(self, settings: QSettings):
        settings.beginGroup("serial")
        settings.setValue("port", self.port)
        settings.setValue("baudrate", self.baudrate)
        settings.setValue("bytesize", self.bytesize)
        settings.setValue("parity", self.parity)
        settings.setValue("stopbits", self.stopbits)
        settings.setValue("xonxoff", self.xonxoff)
        settings.setValue("rtscts", self.rtscts)
        settings.setValue("dtr", self.dtr)
        settings.setValue("rts", self.rts)
        settings.endGroup()

    @staticmethod
    def load(settings: QSettings) -> "SerialConfig":
        settings.beginGroup("serial")
        config = SerialConfig(
            port=settings.value("port", ""),
            baudrate=int(settings.value("baudrate", 115200)),
            bytesize=int(settings.value("bytesize", serial.EIGHTBITS)),
            parity=settings.value("parity", serial.PARITY_NONE),
            stopbits=float(settings.value("stopbits", serial.STOPBITS_ONE)),
            xonxoff=bool(settings.value("xonxoff", False)),
            rtscts=bool(settings.value("rtscts", False)),
            dtr=bool(settings.value("dtr", False)),
            rts=bool(settings.value("rts", False)),
        )
        settings.endGroup()
        return config
