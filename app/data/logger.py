"""异步文件日志记录器"""

import os
import queue
import threading
import time


class DataLogger:
    """使用 daemon 线程 + Queue 异步写日志，不阻塞 UI"""

    def __init__(self):
        self._queue: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._file = None
        self._running = False
        self._is_logging = False

    @property
    def is_logging(self) -> bool:
        return self._is_logging

    def start(self, path: str):
        """开始日志记录"""
        if self._is_logging:
            self.stop()

        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            self._file = open(path, "w", encoding="utf-8")
        except OSError as e:
            raise OSError(f"无法创建日志文件: {e}")

        self._running = True
        self._is_logging = True
        self._thread = threading.Thread(target=self._writer_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """停止日志记录"""
        self._is_logging = False
        if self._running:
            self._running = False
            self._queue.put(None)  # 发送停止信号
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=2.0)

        if self._file:
            try:
                self._file.close()
            except Exception:
                pass
            self._file = None

    def write(self, text: str):
        """异步写入文本（仅当 logging 时生效）"""
        if self._is_logging and self._running:
            self._queue.put(text)

    def _writer_loop(self):
        """后台写线程"""
        buf: list[str] = []
        last_flush = time.time()

        while self._running:
            try:
                item = self._queue.get(timeout=0.5)
                if item is None:
                    break
                buf.append(item)
            except queue.Empty:
                pass

            # 每秒或缓冲区满 100 行时刷盘
            now = time.time()
            if buf and (now - last_flush > 1.0 or len(buf) >= 100):
                self._flush(buf)
                buf.clear()
                last_flush = now

        # 退出前刷盘
        if buf:
            self._flush(buf)

    def _flush(self, lines: list[str]):
        if not self._file:
            return
        try:
            for line in lines:
                self._file.write(line)
            self._file.flush()
        except Exception:
            pass
