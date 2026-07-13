"""主窗口 — 编排所有组件和信号连接"""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QMenuBar, QMenu, QStatusBar, QLabel,
    QMessageBox, QTabWidget
)
from PySide6.QtGui import QAction

from app.config.app_settings import AppSettings
from app.serial_comm.port_manager import PortManager
from app.serial_comm.serial_worker import SerialWorker
from app.data.data_parser import DataParser
from app.data.signal_buffer import SignalBuffer
from app.data.fft_engine import FFTEngine
from app.data.logger import DataLogger

from app.ui.widgets.serial_config_bar import SerialConfigBar
from app.ui.widgets.send_panel import SendPanel
from app.ui.widgets.receive_panel import ReceivePanel
from app.ui.widgets.waveform_view import WaveformView
from app.ui.widgets.fft_view import FFTView
from app.ui.widgets.channel_config import ChannelConfig
from app.ui.widgets.log_control import LogControl
from app.ui.dialogs.fft_settings_dialog import FFTSettingsDialog
from app.ui.dialogs.about_dialog import AboutDialog
from app.ui.styles import DARK_STYLE


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("电赛串口调试助手")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)

        # 窗口图标
        import os
        icon_path = os.path.join(
            os.path.dirname(__file__), "..", "resources", "icon.ico")
        icon_path = os.path.abspath(icon_path)
        if os.path.exists(icon_path):
            from PySide6.QtGui import QIcon
            self.setWindowIcon(QIcon(icon_path))

        # ---- 核心组件 ----
        self._app_settings = AppSettings()
        self._data_parser = DataParser()
        self._signal_buffer = SignalBuffer(max_points=50000, num_channels=8)
        self._fft_engine = FFTEngine()
        self._data_logger = DataLogger()

        # ---- 串口 I/O 线程 ----
        self._serial_worker = SerialWorker()
        self._serial_thread = None

        # ---- 端口管理器 ----
        self._port_manager = PortManager(poll_interval_ms=1500)

        # ---- 构建 UI ----
        self._build_menu_bar()
        self._build_central_widget()
        self._build_status_bar()

        # ---- 应用暗色主题 ----
        self.setStyleSheet(DARK_STYLE)

        # ---- 连线信号/槽 ----
        self._connect_signals()

        # ---- 启动端口轮询 ----
        self._port_manager.start()

        # ---- 绘图刷新定时器 (30Hz) ----
        self._plot_timer = QTimer(self)
        self._plot_timer.timeout.connect(self._waveform_view.refresh)
        self._plot_timer.timeout.connect(self._fft_view.refresh)
        self._plot_timer.timeout.connect(self._update_counters)
        self._plot_timer.start(33)

        # ---- 恢复设置 ----
        self._restore_settings()
        self._update_counters()

    # ==================== UI 构建 ====================

    def _build_menu_bar(self):
        mb = self.menuBar()

        # 文件菜单
        file_menu = mb.addMenu("文件(&F)")

        save_log_action = QAction("保存日志...", self)
        save_log_action.triggered.connect(self._save_log)
        file_menu.addAction(save_log_action)

        clear_log_action = QAction("清空日志", self)
        clear_log_action.triggered.connect(self._clear_log)
        file_menu.addAction(clear_log_action)

        file_menu.addSeparator()

        exit_action = QAction("退出(&X)", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 视图菜单
        view_menu = mb.addMenu("视图(&V)")

        self._toggle_waveform_action = QAction("波形面板", self)
        self._toggle_waveform_action.setCheckable(True)
        self._toggle_waveform_action.setChecked(True)
        view_menu.addAction(self._toggle_waveform_action)

        self._toggle_fft_action = QAction("FFT 面板", self)
        self._toggle_fft_action.setCheckable(True)
        self._toggle_fft_action.setChecked(True)
        view_menu.addAction(self._toggle_fft_action)

        view_menu.addSeparator()

        toggle_send_action = QAction("发送面板", self)
        toggle_send_action.setCheckable(True)
        toggle_send_action.setChecked(True)
        toggle_send_action.toggled.connect(
            lambda v: self._send_panel.setVisible(v))
        view_menu.addAction(toggle_send_action)

        # 工具菜单
        tools_menu = mb.addMenu("工具(&T)")

        fft_settings_action = QAction("FFT 设置...", self)
        fft_settings_action.triggered.connect(self._show_fft_settings)
        tools_menu.addAction(fft_settings_action)

        # 帮助菜单
        help_menu = mb.addMenu("帮助(&H)")

        usage_action = QAction("使用方法", self)
        usage_action.triggered.connect(self._show_usage)
        help_menu.addAction(usage_action)

        readme_action = QAction("README", self)
        readme_action.triggered.connect(self._show_readme)
        help_menu.addAction(readme_action)

        help_menu.addSeparator()

        about_action = QAction("关于...", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _build_central_widget(self):
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(4, 4, 4, 4)
        root_layout.setSpacing(4)

        # ==== 串口配置栏 ====
        self._serial_bar = SerialConfigBar()
        root_layout.addWidget(self._serial_bar)

        # ==== 主区域：左右分割（收发 + 可视化） ====
        main_splitter = QSplitter(Qt.Vertical)
        main_splitter.setChildrenCollapsible(False)

        # ---- 上半部分：接收 + 发送 (水平分割) ----
        top_splitter = QSplitter(Qt.Horizontal)
        top_splitter.setChildrenCollapsible(False)

        self._receive_panel = ReceivePanel()
        top_splitter.addWidget(self._receive_panel)

        self._send_panel = SendPanel()
        top_splitter.addWidget(self._send_panel)

        top_splitter.setStretchFactor(0, 3)  # 接收面板占比 3
        top_splitter.setStretchFactor(1, 2)  # 发送面板占比 2

        main_splitter.addWidget(top_splitter)

        # ---- 下半部分：波形 + FFT (Tab 标签页) ----
        bottom_tabs = QTabWidget()
        bottom_tabs.setDocumentMode(True)

        self._waveform_container = QWidget()
        wf_layout = QVBoxLayout(self._waveform_container)
        wf_layout.setContentsMargins(0, 0, 0, 0)
        wf_layout.setSpacing(2)

        self._channel_config = ChannelConfig(num_channels=8)
        wf_layout.addWidget(self._channel_config)

        self._waveform_view = WaveformView(self._signal_buffer)
        wf_layout.addWidget(self._waveform_view, stretch=1)

        bottom_tabs.addTab(self._waveform_container, "📈 波形")

        self._fft_container = QWidget()
        fft_layout = QVBoxLayout(self._fft_container)
        fft_layout.setContentsMargins(0, 0, 0, 0)
        fft_layout.setSpacing(2)

        self._fft_view = FFTView(self._signal_buffer, self._fft_engine)
        fft_layout.addWidget(self._fft_view, stretch=1)

        bottom_tabs.addTab(self._fft_container, "📊 FFT 频谱")

        main_splitter.addWidget(bottom_tabs)

        # 设置初始分割比例
        main_splitter.setStretchFactor(0, 6)  # 收发区
        main_splitter.setStretchFactor(1, 4)  # 可视化区

        root_layout.addWidget(main_splitter, stretch=1)

        # ==== 日志控制栏 ====
        self._log_control = LogControl()
        root_layout.addWidget(self._log_control)

        # ==== 水印 ====
        watermark = QLabel("Designed by zilv", central)
        watermark.setStyleSheet(
            "background: transparent; color: rgba(255,255,255,0.06);"
            "font-size: 36px; font-weight: bold; font-style: italic;"
        )
        watermark.setAttribute(Qt.WA_TransparentForMouseEvents)
        watermark.adjustSize()
        watermark.setGeometry(
            (central.width() - watermark.width()) // 2,
            (central.height() - watermark.height()) // 2,
            watermark.width(), watermark.height(),
        )

        _orig_resize = central.resizeEvent

        def _on_central_resize(event):
            _orig_resize(event)
            watermark.setGeometry(
                (central.width() - watermark.width()) // 2,
                (central.height() - watermark.height()) // 2,
                watermark.width(), watermark.height(),
            )

        central.resizeEvent = _on_central_resize

        # 存储分割器引用以便恢复
        self._top_splitter = top_splitter
        self._main_splitter = main_splitter

    def _build_status_bar(self):
        self._status_bar = self.statusBar()

        # ---- LED 状态指示灯 ----
        self._led = QLabel("●")
        self._led.setStyleSheet(
            "color: #888888; font-size: 16px; padding: 0 4px 0 8px; background: transparent;")
        self._status_bar.addWidget(self._led)

        self._status_conn = QLabel("未连接")
        self._status_conn.setStyleSheet("color: #888888; font-size: 12px; padding: 0 8px 0 2px; background: transparent;")
        self._status_bar.addWidget(self._status_conn)

        # 分隔符
        sep1 = QLabel("│")
        sep1.setStyleSheet("color: #45475A; font-size: 12px; padding: 0 2px; background: transparent;")
        self._status_bar.addWidget(sep1)

        # ---- 实时速率 ----
        self._status_rate = QLabel("速率: --")
        self._status_rate.setStyleSheet("color: #A6ADC8; font-size: 12px; padding: 0 8px; background: transparent;")
        self._status_bar.addWidget(self._status_rate)

        sep2 = QLabel("│")
        sep2.setStyleSheet("color: #45475A; font-size: 12px; padding: 0 2px; background: transparent;")
        self._status_bar.addWidget(sep2)

        # ---- 收发总量 ----
        self._status_rx = QLabel("RX: 0")
        self._status_rx.setStyleSheet("color: #888888; font-size: 12px; padding: 0 8px; background: transparent;")
        self._status_bar.addWidget(self._status_rx)

        self._status_tx = QLabel("TX: 0")
        self._status_tx.setStyleSheet("color: #888888; font-size: 12px; padding: 0 8px; background: transparent;")
        self._status_bar.addWidget(self._status_tx)

        # ---- 速率统计 ----
        self._rate_rx_bytes: int = 0
        self._rate_tx_bytes: int = 0
        self._rate_last_rx: int = 0
        self._rate_last_tx: int = 0
        # 1秒更新一次速率
        self._rate_timer = QTimer(self)
        self._rate_timer.timeout.connect(self._update_rate)
        self._rate_timer.start(1000)

    # ==================== 信号/槽连接 ====================

    def _connect_signals(self):
        # 端口管理 → 串口配置栏
        self._port_manager.ports_changed.connect(
            self._serial_bar.update_port_list)
        self._port_manager.port_added.connect(
            self._serial_bar.on_port_added)
        self._port_manager.port_removed.connect(
            self._serial_bar.on_port_removed)

        # 串口配置栏 → SerialWorker
        self._serial_bar.open_requested.connect(self._open_serial)
        self._serial_bar.close_requested.connect(self._close_serial)
        self._serial_bar.dtr_toggled.connect(self._serial_worker.set_dtr)
        self._serial_bar.rts_toggled.connect(self._serial_worker.set_rts)

        # SerialWorker → 数据处理
        self._serial_worker.data_received.connect(self._on_data_received)
        self._serial_worker.error_occurred.connect(self._on_serial_error)
        self._serial_worker.connection_changed.connect(
            self._serial_bar.set_connected_state)
        self._serial_worker.connection_changed.connect(
            self._on_connection_changed)

        # 发送面板 → SerialWorker
        self._send_panel.send_requested.connect(self._serial_worker.send_data)

        # 日志控制
        self._log_control.start_requested.connect(self._start_logging)
        self._log_control.stop_requested.connect(self._stop_logging)

        # 通道配置 → 波形
        self._channel_config.channels_changed.connect(
            self._waveform_view.set_channels)

    # ==================== 数据流核心 ====================

    def _on_data_received(self, data: bytes, timestamp_ns: float):
        """处理接收到的串口数据"""
        # 1. 解析
        hex_display = self._receive_panel.hex_check.isChecked()
        payload = self._data_parser.parse(
            data,
            hex_mode=hex_display,
            extract_numbers=True,
            vofa_mode=True,
            num_channels=8,
        )

        # 2. 更新接收面板
        if payload.display_text:
            self._receive_panel.append(payload.display_text, timestamp_ns)

        # 3. 数据日志
        if self._data_logger.is_logging and payload.display_text:
            self._data_logger.write(payload.display_text)

        # 4. 追加到波形缓冲区
        if payload.channels:
            self._signal_buffer.append(payload.channels)

        # 5. 更新计数器（由 _plot_timer 统一刷新）

    def _on_serial_error(self, msg: str):
        if msg.startswith("PORT_BUSY:"):
            port = msg.split(":", 1)[1]
            QMessageBox.critical(
                self, "串口被占用",
                f"串口 {port} 正在被其他程序占用！\n\n请关闭占用该串口的软件后重试。")
        elif msg.startswith("PORT_GONE:"):
            port = msg.split(":", 1)[1]
            QMessageBox.warning(
                self, "串口不可用",
                f"串口 {port} 不存在或已被移除！\n\n请检查设备连接。")
        else:
            self._status_bar.showMessage(f"错误: {msg}", 5000)

    def _on_connection_changed(self, connected: bool):
        if connected:
            cfg = self._serial_bar.get_config()
            self._status_conn.setText(f"已连接: {cfg}")
            s = "color: #4ECDC4; font-size: 12px; padding: 0 8px 0 2px; background: transparent;"
            self._status_conn.setStyleSheet(s)
            self._led.setStyleSheet(
                "color: #4ECDC4; font-size: 16px; padding: 0 4px 0 8px; background: transparent;")
            self._rate_rx_bytes = 0
            self._rate_tx_bytes = 0
            self._rate_last_rx = self._serial_worker.rx_bytes
            self._rate_last_tx = self._serial_worker.tx_bytes
        else:
            self._status_conn.setText("未连接")
            s = "color: #888888; font-size: 12px; padding: 0 8px 0 2px; background: transparent;"
            self._status_conn.setStyleSheet(s)
            self._led.setStyleSheet(
                "color: #888888; font-size: 16px; padding: 0 4px 0 8px; background: transparent;")

    def _update_rate(self):
        """每秒更新一次实时速率"""
        cur_rx = self._serial_worker.rx_bytes
        cur_tx = self._serial_worker.tx_bytes
        rx_rate = cur_rx - self._rate_last_rx
        tx_rate = cur_tx - self._rate_last_tx
        self._rate_last_rx = cur_rx
        self._rate_last_tx = cur_tx

        rx_str = self._format_rate(rx_rate)
        tx_str = self._format_rate(tx_rate)
        self._status_rate.setText(f"速率: RX {rx_str}/s  TX {tx_str}/s")

    @staticmethod
    def _format_rate(bps: int) -> str:
        if bps < 1024:
            return f"{bps}B"
        elif bps < 1048576:
            return f"{bps/1024:.1f}KB"
        else:
            return f"{bps/1048576:.1f}MB"

    # ==================== 串口控制 ====================

    def _open_serial(self, config):
        """打开串口 — 创建 worker 线程"""
        # 先关闭旧连接
        if self._serial_thread and self._serial_thread.isRunning():
            self._close_serial()

        self._serial_thread = self._serial_worker.thread()
        if self._serial_thread is None:
            from PySide6.QtCore import QThread
            self._serial_thread = QThread()
            self._serial_worker.moveToThread(self._serial_thread)
            self._serial_thread.start()

        # 通过信号调用 worker.open（跨线程安全）
        self._serial_worker.open(config)

        # 保存配置
        config.save(self._app_settings._settings)

    def _close_serial(self):
        self._serial_worker.close()
        self._log_control.set_logging_state(False)
        self._data_logger.stop()

    # ==================== 日志控制 ====================

    def _start_logging(self, path: str):
        try:
            self._data_logger.start(path)
            self._log_control.set_logging_state(True)
        except Exception as e:
            QMessageBox.warning(self, "日志错误", str(e))

    def _stop_logging(self):
        self._data_logger.stop()
        self._log_control.set_logging_state(False)

    # ==================== 设置持久化 ====================

    def _restore_settings(self):
        """恢复所有设置"""
        display = self._app_settings.load_display()
        self._receive_panel.restore_state(display)

        send = self._app_settings.load_send()
        self._send_panel.restore_state(send)

        fft = self._app_settings.load_fft()
        self._fft_view.restore_state(fft)

        waveform = self._app_settings.load_waveform()
        self._waveform_view.restore_state(waveform)

        # 窗口几何
        geom = self._app_settings.load_window_geometry()
        if geom:
            self.restoreGeometry(geom)

    def _save_settings(self):
        """保存所有设置"""
        state = self._receive_panel.get_state()
        self._app_settings.save_display(
            ts_mode=state.get("ts_mode", "full"),
            auto_newline=state.get("auto_newline", True),
            echo=state.get("echo", False),
        )
        state = self._send_panel.get_state()
        self._app_settings.save_send(
            newline_type=state.get("newline_type", "\\r\\n"),
            periodic_ms=state.get("periodic_ms", 0),
            history=state.get("history", []),
        )
        self._app_settings.save_fft(**self._fft_view.get_state())
        self._app_settings.save_waveform(**self._waveform_view.get_state())
        self._app_settings.save_window_geometry(self.saveGeometry())

        h_sizes = self._top_splitter.sizes()
        v_sizes = self._main_splitter.sizes()
        self._app_settings.save_splitter(h_sizes, v_sizes)

    # ==================== 菜单操作 ====================

    def _save_log(self):
        self._receive_panel._save()

    def _clear_log(self):
        self._receive_panel.clear()
        self._signal_buffer.clear()

    def _show_fft_settings(self):
        dlg = FFTSettingsDialog(self)
        dlg.set_values(self._fft_view.get_state())
        if dlg.exec():
            self._fft_view.restore_state(dlg.get_values())

    def _show_usage(self):
        msg = (
            "📌 串口连接\n"
            "  1. 插入 USB-UART 模块，端口列表自动刷新\n"
            "  2. 选择波特率（默认 115200-8-N-1）\n"
            "  3. 点击「🔌 打开」连接串口\n\n"
            "📤 发送数据\n"
            "  文本模式：直接输入内容，点击发送\n"
            "  HEX 模式：勾选后输入空格分隔的十六进制 如 AA BB\n"
            "  换行符：可选择 CRLF / CR / LF / None\n"
            "  定时发送：设置毫秒数，自动周期发送\n\n"
            "📥 接收数据\n"
            "  时间戳：完整[HH:MM:SS.mmm] / 简洁[SS.mmm] / 关闭\n"
            "  HEX 显示：勾选后以十六进制格式显示\n"
            "  Ctrl+滚轮：缩放字体大小\n\n"
            "📈 波形显示（VOFA+ 协议兼容）\n"
            "  MCU 发送 CSV 格式：printf(\"%.1f,%.1f\\r\\n\", ch0, ch1)\n"
            "  每列自动映射到对应通道\n\n"
            "📊 FFT 频谱\n"
            "  正常模式：发时域数据，PC 端计算 FFT\n"
            "  直通模式：MCU 已算好频谱，CH0 数据直接显示"
        )
        QMessageBox.information(self, "使用方法", msg)

    def _show_readme(self):
        msg = (
            "电赛串口调试助手 v1.0.0\n"
            "专为电子设计竞赛打造的串口调试工具\n\n"
            "技术栈：\n"
            "  Python + PySide6 + pyqtgraph + pyserial + numpy\n\n"
            "功能特性：\n"
            "  🔌 串口收发  300~4M 波特率，文本/HEX 双模式\n"
            "  📈 实时波形  最多 8 通道，30fps 刷新\n"
            "  📊 FFT 频谱  6 种窗函数，峰值检测 + 直通模式\n"
            "  💾 数据日志  异步写盘，不阻塞 UI\n\n"
            "项目结构：\n"
            "  main.py            入口\n"
            "  app/config/         配置持久化\n"
            "  app/serial_comm/    串口 I/O 线程\n"
            "  app/data/           解析/缓冲/FFT/日志\n"
            "  app/ui/             Qt 界面\n\n"
            "作者：ZILV    QQ：2720994003"
        )
        QMessageBox.information(self, "README", msg)

    def _show_about(self):
        dlg = AboutDialog(self)
        dlg.exec()

    # ==================== 定时更新 ====================

    def _update_counters(self):
        """更新所有计数器（由 plot_timer 触发）"""
        rx = self._serial_worker.rx_bytes
        tx = self._serial_worker.tx_bytes
        self._serial_bar.update_counters(rx, tx)
        self._status_rx.setText(f"RX: {rx:,}")
        self._status_tx.setText(f"TX: {tx:,}")

    # ==================== Qt 事件 ====================

    def closeEvent(self, event):
        self._save_settings()
        self._port_manager.stop()
        self._close_serial()
        self._plot_timer.stop()
        if self._serial_thread and self._serial_thread.isRunning():
            self._serial_thread.quit()
            self._serial_thread.wait(1000)
        super().closeEvent(event)
