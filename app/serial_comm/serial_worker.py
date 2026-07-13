"""串口 I/O 工作线程 — 非阻塞读写"""

import time
from typing import Optional
import serial
from PySide6.QtCore import QObject, QThread, QTimer, QMutex, QMutexLocker, Signal, Slot

from app.config.serial_config import SerialConfig
from app.serial_comm.exceptions import PortOpenError, PortWriteError


class SerialWorker(QObject):
    """在 QThread 中执行串口 I/O，通过信号与主线程通信"""

    data_received = Signal(bytes, float)      # raw_data, timestamp_ns
    error_occurred = Signal(str)
    connection_changed = Signal(bool)          # True=已连接, False=已断开

    def __init__(self, parent=None):
        super().__init__(parent)
        self._serial: Optional[serial.Serial] = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._mutex = QMutex()
        self._rx_total: int = 0
        self._tx_total: int = 0
        self._is_open: bool = False
        self._poll_interval_ms: int = 8

    @property
    def is_open(self) -> bool:
        return self._is_open

    @property
    def rx_bytes(self) -> int:
        return self._rx_total

    @property
    def tx_bytes(self) -> int:
        return self._tx_total

    @Slot(object)
    def open(self, config: SerialConfig):
        """在 worker 线程中打开串口"""
        if self._is_open:
            self.close()

        try:
            self._serial = serial.Serial(
                port=config.port,
                baudrate=config.baudrate,
                bytesize=config.bytesize,
                parity=config.parity,
                stopbits=config.stopbits,
                xonxoff=config.xonxoff,
                rtscts=config.rtscts,
                dsrdtr=config.dsrdtr,
                timeout=0,           # 非阻塞读
                write_timeout=0.5,
            )
            # DTR/RTS 初始状态
            self._serial.dtr = config.dtr
            self._serial.rts = config.rts
        except serial.SerialException as e:
            err_msg = str(e).lower()
            self.connection_changed.emit(False)
            if "access" in err_msg or "denied" in err_msg or "permission" in err_msg:
                self.error_occurred.emit(f"PORT_BUSY:{config.port}")
            elif "not found" in err_msg or "could not open" in err_msg:
                self.error_occurred.emit(f"PORT_GONE:{config.port}")
            else:
                self.error_occurred.emit(f"打开串口失败: {e}")
            return
        except Exception as e:
            self.connection_changed.emit(False)
            self.error_occurred.emit(f"打开串口失败: {e}")
            return

        self._is_open = True
        self._rx_total = 0
        self._tx_total = 0
        self._timer.start(self._poll_interval_ms)
        self.connection_changed.emit(True)

    @Slot()
    def close(self):
        """关闭串口"""
        self._timer.stop()
        with QMutexLocker(self._mutex):
            if self._serial and self._serial.is_open:
                try:
                    self._serial.close()
                except Exception:
                    pass
            self._serial = None
        self._is_open = False
        self.connection_changed.emit(False)

    @Slot(bytes)
    def send_data(self, data: bytes):
        """发送数据"""
        if not data:
            return
        with QMutexLocker(self._mutex):
            if self._serial is None or not self._serial.is_open:
                return
            try:
                written = self._serial.write(data)
                self._tx_total += written
            except serial.SerialException as e:
                self.error_occurred.emit(f"发送失败: {e}")

    @Slot(bool)
    def set_dtr(self, state: bool):
        with QMutexLocker(self._mutex):
            if self._serial and self._serial.is_open:
                self._serial.dtr = state

    @Slot(bool)
    def set_rts(self, state: bool):
        with QMutexLocker(self._mutex):
            if self._serial and self._serial.is_open:
                self._serial.rts = state

    @Slot()
    def _poll(self):
        """定时轮询读取串口数据"""
        with QMutexLocker(self._mutex):
            if self._serial is None or not self._serial.is_open:
                return
            try:
                waiting = self._serial.in_waiting
            except (serial.SerialException, OSError) as e:
                self.error_occurred.emit(f"串口错误: {e}")
                # 延迟调用 close，避免在 MutexLocker 作用域内死锁
                QTimer.singleShot(0, self._handle_port_lost)
                return

            if waiting > 0:
                try:
                    data = self._serial.read(min(waiting, 4096))
                except serial.SerialException as e:
                    self.error_occurred.emit(f"读取错误: {e}")
                    QTimer.singleShot(0, self._handle_port_lost)
                    return
                self._rx_total += len(data)
                self.data_received.emit(bytes(data), time.perf_counter_ns())

    @Slot()
    def _handle_port_lost(self):
        """处理端口丢失 — 在主线程上下文中关闭"""
        self.close()
        self.error_occurred.emit("端口已断开连接")
