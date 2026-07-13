"""串口通信自定义异常"""


class SerialAssistantError(Exception):
    """基础异常"""
    pass


class PortOpenError(SerialAssistantError):
    """端口打开失败"""
    def __init__(self, port: str, reason: str = ""):
        msg = f"无法打开端口 {port}"
        if reason:
            msg += f": {reason}"
        super().__init__(msg)


class PortGoneError(SerialAssistantError):
    """端口运行中被拔出"""
    def __init__(self, port: str):
        super().__init__(f"端口 {port} 已断开连接")
        self.port = port


class PortWriteError(SerialAssistantError):
    """写入失败"""
    def __init__(self, port: str, reason: str = ""):
        msg = f"写入端口 {port} 失败"
        if reason:
            msg += f": {reason}"
        super().__init__(msg)
