"""应用设置持久化 — 基于 QSettings"""

import json
from PySide6.QtCore import QSettings, QByteArray


class AppSettings:
    """封装 QSettings，管理所有应用配置的加载与保存"""

    ORG_NAME = "SerialAssistant"
    APP_NAME = "SerialAssistant"

    def __init__(self):
        self._settings = QSettings(self.ORG_NAME, self.APP_NAME)

    # ---- 通用方法 ----
    def set_value(self, key: str, value):
        self._settings.setValue(key, value)

    def value(self, key: str, default=None):
        return self._settings.value(key, default)

    # ---- 串口配置 ----
    def save_serial_config(self, port: str, baudrate: int, bytesize: int,
                           parity: str, stopbits: float):
        self._settings.beginGroup("serial")
        self._settings.setValue("port", port)
        self._settings.setValue("baudrate", baudrate)
        self._settings.setValue("bytesize", bytesize)
        self._settings.setValue("parity", parity)
        self._settings.setValue("stopbits", stopbits)
        self._settings.endGroup()

    def load_serial_port(self) -> str:
        self._settings.beginGroup("serial")
        val = self._settings.value("port", "")
        self._settings.endGroup()
        return val

    def load_serial_baudrate(self) -> int:
        self._settings.beginGroup("serial")
        val = int(self._settings.value("baudrate", 115200))
        self._settings.endGroup()
        return val

    # ---- 显示设置 ----
    def save_display(self, ts_mode: str,
                     auto_newline: bool, echo: bool):
        self._settings.beginGroup("display")
        self._settings.setValue("ts_mode", ts_mode)
        self._settings.setValue("auto_newline", auto_newline)
        self._settings.setValue("echo", echo)
        self._settings.endGroup()

    def load_display(self) -> dict:
        self._settings.beginGroup("display")
        d = {
            "hex_mode": False,  # 始终默认文本模式，不持久化
            "ts_mode": self._settings.value("ts_mode", "full"),
            "auto_newline": bool(self._settings.value("auto_newline", True)),
            "echo": bool(self._settings.value("echo", False)),
        }
        self._settings.endGroup()
        return d

    # ---- 发送设置 ----
    def save_send(self, newline_type: str,
                  periodic_ms: int, history: list[str]):
        self._settings.beginGroup("send")
        self._settings.setValue("newline_type", newline_type)
        self._settings.setValue("periodic_ms", periodic_ms)
        self._settings.setValue("history", json.dumps(history[-20:]))
        self._settings.endGroup()

    def load_send(self) -> dict:
        self._settings.beginGroup("send")
        try:
            history = json.loads(self._settings.value("history", "[]"))
        except (json.JSONDecodeError, TypeError):
            history = []
        d = {
            "hex_mode": False,  # 始终默认文本模式，不持久化
            "newline_type": self._settings.value("newline_type", "\\r\\n"),
            "periodic_ms": int(self._settings.value("periodic_ms", 0)),
            "history": history if isinstance(history, list) else [],
        }
        self._settings.endGroup()
        return d

    # ---- FFT 设置 ----
    def save_fft(self, size: int, window: str, sample_rate: float,
                 channel: int, max_peaks: int, y_mode: str):
        self._settings.beginGroup("fft")
        self._settings.setValue("size", size)
        self._settings.setValue("window", window)
        self._settings.setValue("sample_rate", sample_rate)
        self._settings.setValue("channel", channel)
        self._settings.setValue("max_peaks", max_peaks)
        self._settings.setValue("y_mode", y_mode)
        self._settings.endGroup()

    def load_fft(self) -> dict:
        self._settings.beginGroup("fft")
        d = {
            "size": int(self._settings.value("size", 1024)),
            "window": self._settings.value("window", "Hann"),
            "sample_rate": float(self._settings.value("sample_rate", 1000.0)),
            "channel": int(self._settings.value("channel", 0)),
            "max_peaks": int(self._settings.value("max_peaks", 10)),
            "y_mode": self._settings.value("y_mode", "dB"),
        }
        self._settings.endGroup()
        return d

    # ---- 波形设置 ----
    def save_waveform(self, window_size: int, channels_enabled: list[bool],
                      auto_scale: bool):
        self._settings.beginGroup("waveform")
        self._settings.setValue("window_size", window_size)
        self._settings.setValue("channels_enabled", json.dumps(channels_enabled))
        self._settings.setValue("auto_scale", auto_scale)
        self._settings.endGroup()

    def load_waveform(self) -> dict:
        self._settings.beginGroup("waveform")
        try:
            channels = json.loads(
                self._settings.value("channels_enabled", "[true, true, true, true]"))
        except (json.JSONDecodeError, TypeError):
            channels = [True, True, True, True]
        d = {
            "window_size": int(self._settings.value("window_size", 1000)),
            "channels_enabled": channels,
            "auto_scale": bool(self._settings.value("auto_scale", True)),
        }
        self._settings.endGroup()
        return d

    # ---- 窗口几何 ----
    def save_window_geometry(self, geometry: QByteArray):
        self._settings.setValue("window/geometry", geometry)

    def load_window_geometry(self) -> QByteArray | None:
        val = self._settings.value("window/geometry")
        return val if isinstance(val, QByteArray) else None

    def save_splitter(self, h_sizes: list[int], v_sizes: list[int]):
        self._settings.setValue("window/splitter_h", json.dumps(h_sizes))
        self._settings.setValue("window/splitter_v", json.dumps(v_sizes))

    def load_splitter(self) -> tuple[list[int], list[int]]:
        try:
            h = json.loads(self._settings.value("window/splitter_h", "[]"))
            v = json.loads(self._settings.value("window/splitter_v", "[]"))
        except (json.JSONDecodeError, TypeError):
            h, v = [], []
        return h, v

    # ---- 日志 ----
    def save_log_directory(self, path: str):
        self._settings.setValue("log/last_directory", path)

    def load_log_directory(self) -> str:
        return self._settings.value("log/last_directory", "")
