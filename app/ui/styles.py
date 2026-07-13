"""UI 样式常量与 QSS"""

# 通道颜色调色板（暗色背景友好）
CHANNEL_COLORS = [
    "#00D4FF",  # 青色
    "#FF6B6B",  # 红色
    "#4ECDC4",  # 绿色
    "#FFE66D",  # 黄色
    "#A78BFA",  # 紫色
    "#FF9F43",  # 橙色
    "#45B7D1",  # 蓝色
    "#96CEB4",  # 薄荷
]

# 串口状态颜色
STATUS_CONNECTED = "#4ECDC4"
STATUS_DISCONNECTED = "#888888"
STATUS_ERROR = "#FF6B6B"

# 按钮颜色
BTN_OPEN = "#4ECDC4"
BTN_CLOSE = "#FF6B6B"

DARK_STYLE = """
/* 全局 */
QMainWindow {
    background-color: #1E1E2E;
    color: #CDD6F4;
}

QWidget {
    background-color: #1E1E2E;
    color: #CDD6F4;
    font-size: 13px;
}

/* 菜单栏 */
QMenuBar {
    background-color: #181825;
    color: #CDD6F4;
    padding: 2px 4px;
    border-bottom: 1px solid #313244;
}

QMenuBar::item:selected {
    background-color: #45475A;
    border-radius: 4px;
}

QMenu {
    background-color: #1E1E2E;
    color: #CDD6F4;
    border: 1px solid #313244;
    padding: 4px;
}

QMenu::item:selected {
    background-color: #45475A;
    border-radius: 4px;
}

QMenu::separator {
    height: 1px;
    background: #313244;
    margin: 4px 8px;
}

/* 标签 */
QLabel {
    background: transparent;
    border: none;
}

/* 按钮 */
QPushButton {
    background-color: #45475A;
    color: #CDD6F4;
    border: 1px solid #585B70;
    border-radius: 4px;
    padding: 5px 14px;
    min-height: 24px;
}

QPushButton:hover {
    background-color: #585B70;
}

QPushButton:pressed {
    background-color: #313244;
}

QPushButton:disabled {
    background-color: #313244;
    color: #6C7086;
}

QPushButton#openBtn {
    background-color: #4ECDC4;
    color: #1E1E2E;
    font-weight: bold;
}

QPushButton#openBtn:hover {
    background-color: #45B7D1;
}

QPushButton#closeBtn {
    background-color: #FF6B6B;
    color: #1E1E2E;
    font-weight: bold;
}

QPushButton#closeBtn:hover {
    background-color: #EE5A5A;
}

/* 下拉框 */
QComboBox {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #585B70;
    border-radius: 4px;
    padding: 4px 10px;
    min-height: 24px;
    min-width: 80px;
}

QComboBox:hover {
    border-color: #74C7EC;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #1E1E2E;
    color: #CDD6F4;
    border: 1px solid #45475A;
    selection-background-color: #45475A;
}

/* 复选框 */
QCheckBox {
    background: transparent;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 2px solid #585B70;
    border-radius: 3px;
    background-color: #313244;
}

QCheckBox::indicator:checked {
    background-color: #4ECDC4;
    border-color: #4ECDC4;
}

QCheckBox::indicator:hover {
    border-color: #74C7EC;
}

/* 文本框 / 纯文本编辑 */
QPlainTextEdit {
    background-color: #181825;
    color: #CDD6F4;
    border: 1px solid #313244;
    border-radius: 4px;
    font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
    font-size: 13px;
    selection-background-color: #45475A;
    padding: 6px;
}

QPlainTextEdit:focus {
    border-color: #74C7EC;
}

/* 滚动条 */
QScrollBar:vertical {
    background-color: #1E1E2E;
    width: 10px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background-color: #45475A;
    border-radius: 5px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #585B70;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background-color: #1E1E2E;
    height: 10px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal {
    background-color: #45475A;
    border-radius: 5px;
    min-width: 30px;
}

/* 分割器 */
QSplitter::handle {
    background-color: #313244;
    width: 2px;
    height: 2px;
}

QSplitter::handle:hover {
    background-color: #585B70;
}

/* 分组框 */
QGroupBox {
    border: 1px solid #313244;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 16px;
    font-weight: bold;
    color: #CDD6F4;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background-color: #1E1E2E;
}

/* 状态栏 */
QStatusBar {
    background-color: #181825;
    color: #A6ADC8;
    border-top: 1px solid #313244;
    font-size: 12px;
}

QStatusBar::item {
    border: none;
}

/* 选项卡 */
QTabWidget::pane {
    border: 1px solid #313244;
    border-radius: 4px;
    background-color: #1E1E2E;
}

QTabBar::tab {
    background-color: #313244;
    color: #A6ADC8;
    padding: 6px 16px;
    border: 1px solid #313244;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}

QTabBar::tab:selected {
    background-color: #1E1E2E;
    color: #CDD6F4;
    border-bottom: 2px solid #4ECDC4;
}

QTabBar::tab:hover:!selected {
    background-color: #45475A;
    color: #CDD6F4;
}

/* 微调框 */
QSpinBox {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #585B70;
    border-radius: 4px;
    padding: 4px 8px;
    min-height: 24px;
}

QSpinBox:focus {
    border-color: #74C7EC;
}

/* 表格 */
QTableWidget {
    background-color: #181825;
    color: #CDD6F4;
    border: 1px solid #313244;
    border-radius: 4px;
    gridline-color: #313244;
    font-size: 12px;
}

QTableWidget::item:selected {
    background-color: #45475A;
}

QHeaderView::section {
    background-color: #313244;
    color: #CDD6F4;
    padding: 4px 8px;
    border: 1px solid #45475A;
    font-size: 12px;
}

/* 进度条 */
QProgressBar {
    background-color: #313244;
    border: 1px solid #45475A;
    border-radius: 4px;
    text-align: center;
    color: #CDD6F4;
}

QProgressBar::chunk {
    background-color: #4ECDC4;
    border-radius: 3px;
}
"""

# 亮色主题（备用）
LIGHT_STYLE = """
QMainWindow, QWidget {
    background-color: #FAFAFA;
    color: #333333;
}

QMenuBar {
    background-color: #F0F0F0;
    color: #333333;
}

QPlainTextEdit {
    background-color: #FFFFFF;
    color: #333333;
    border: 1px solid #CCCCCC;
    font-family: "Consolas", "Courier New", monospace;
}

QComboBox {
    background-color: #FFFFFF;
    color: #333333;
    border: 1px solid #CCCCCC;
}
"""
