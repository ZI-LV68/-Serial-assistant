"""数据解析器 — bytes → 文本展示 + 数值数组"""

import re
import struct
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ParsedPayload:
    """解析后的数据载荷"""
    raw_bytes: bytes = b""
    display_text: str = ""           # 用于接收面板显示
    channels: Dict[int, List[float]] = field(default_factory=dict)  # ch_index → values
    timestamp_ms: Optional[float] = None


class DataParser:
    """无状态解析器。支持 TEXT / HEX / VOFA+ 三种模式"""

    # 数值提取正则：匹配整数、小数、科学计数法
    NUMBER_RE = re.compile(r'[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?')

    def __init__(self):
        self._byte_buf: bytes = b""   # 跨包字节缓存，处理多字节字符被截断
        self._hex_bytes_per_line: int = 16

    def parse(self, data: bytes, *,
              hex_mode: bool = False,
              extract_numbers: bool = True,
              vofa_mode: bool = True,
              num_channels: int = 8) -> ParsedPayload:
        """
        主解析入口。

        Args:
            data: 原始字节
            hex_mode: True=十六进制显示, False=文本显示
            extract_numbers: 是否提取数值到 channels
            vofa_mode: VOFA+ 模式（每行 CSV → 多通道）
            num_channels: 最大通道数

        Returns:
            ParsedPayload 包含显示文本和通道数据
        """
        payload = ParsedPayload(raw_bytes=data)

        if hex_mode:
            payload.display_text = self._format_hex(data)
            # HEX 模式不提取数值
        else:
            payload.display_text = self._decode_text(data)
            if extract_numbers and payload.display_text:
                self._extract_channels(payload, vofa_mode, num_channels)

        return payload

    def _decode_text(self, data: bytes) -> str:
        """解码字节为文本，自动检测 UTF-8 / GBK 编码，处理噪声与跨块截断。

        策略：
        - GBK/UTF-8 双解码，选用替换符少 + CJK 字符多的编码
        - GBK 字节可能恰好构成有效但错误的 UTF-8（如希腊字母），
          因此需要 CJK 字符数作为 tiebreaker
        - 末尾不完整字节序列缓存留给下一包
        - 缓冲区超 2048 字节 = 噪声积累，强制清空
        """
        data = self._byte_buf + data
        self._byte_buf = b""

        if not data:
            return ""

        # 缓冲区过大 = 噪声积累，丢弃旧数据
        if len(data) > 2048:
            data = data[-1024:]

        # --- 自动选择编码 ---
        encoding = self._choose_encoding(data)

        # --- 解码 ---
        text = data.decode(encoding, errors="replace")

        # --- 处理末尾截断 ---
        max_seq = 4 if encoding == "utf-8" else 2
        text, self._byte_buf = self._strip_trailing_incomplete(
            data, text, encoding, max_seq)

        return text

    @staticmethod
    def _choose_encoding(data: bytes) -> str:
        """对比 UTF-8 和 GBK 解码结果，选最优编码。

        仅比较替换符数量不够：GBK 字节可能恰好构成有效但错误的 UTF-8。
        仅比较 CJK 绝对数量也不够：UTF-8 的 12 字节解码为 GBK 会得到 6 对
        → 可能 5 个恰好是 CJK，超过 UTF-8 原本的 4 个。

        因此使用 CJK 密度（CJK 字符 / 总字符数）作为 tiebreaker：
        - UTF-8 中文本：~100% CJK 密度
        - GBK 数据被错当 UTF-8：~0% CJK 密度（变成希腊/拉丁字母）
        """
        if len(data) < 3:
            return "utf-8"

        text_utf8 = data.decode("utf-8", errors="replace")
        text_gbk = data.decode("gbk", errors="replace")

        utf8_bad = text_utf8.count('�')
        gbk_bad = text_gbk.count('�')

        # 替换符严格不等 → 选更少的
        if gbk_bad < utf8_bad:
            return "gbk"
        if utf8_bad < gbk_bad:
            return "utf-8"

        # 替换符相同 → 用 CJK 密度作为 tiebreaker
        utf8_total = max(len(text_utf8), 1)
        gbk_total = max(len(text_gbk), 1)
        utf8_density = sum(1 for c in text_utf8 if '一' <= c <= '鿿') / utf8_total
        gbk_density = sum(1 for c in text_gbk if '一' <= c <= '鿿') / gbk_total

        if gbk_density > utf8_density:
            return "gbk"
        if utf8_density > gbk_density:
            return "utf-8"

        return "utf-8"

    @staticmethod
    def _strip_trailing_incomplete(data: bytes, text: str,
                                   encoding: str, max_seq: int) -> tuple[str, bytes]:
        """如果末尾因多字节截断产生了 �，缓存末尾字节到下次"""
        if not text.endswith('�'):
            return text, b""

        for keep in range(1, max_seq + 1):
            if keep >= len(data):
                break
            prefix = data[:-keep]
            prefix_text = prefix.decode(encoding, errors="replace")
            if not prefix_text.endswith('�'):
                return prefix_text, data[-keep:]

        return text, b""

    def _format_hex(self, data: bytes) -> str:
        """格式化为十六进制显示"""
        lines = []
        for i in range(0, len(data), self._hex_bytes_per_line):
            chunk = data[i:i + self._hex_bytes_per_line]
            hex_part = " ".join(f"{b:02X}" for b in chunk)
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            lines.append(f"{i:08X}  {hex_part:<48s}  |{ascii_part}|")
        return "\n".join(lines)

    def _extract_channels(self, payload: ParsedPayload,
                          vofa_mode: bool, num_channels: int):
        """从显示文本中提取数值到 channels"""
        lines = payload.display_text.split("\n")
        for line in lines:
            line = line.strip()
            if not line:
                continue

            if vofa_mode:
                # VOFA+ 模式：按逗号或空白分隔
                if "," in line:
                    parts = line.split(",")
                else:
                    parts = line.split()
            else:
                parts = self.NUMBER_RE.findall(line)

            for ch_idx, token in enumerate(parts):
                if ch_idx >= num_channels:
                    break
                try:
                    val = float(token.strip())
                except (ValueError, AttributeError):
                    continue
                payload.channels.setdefault(ch_idx, []).append(val)

    @staticmethod
    def hex_str_to_bytes(hex_str: str) -> bytes:
        """将 HEX 字符串转换为字节"""
        # 去除空格、换行、0x 前缀
        cleaned = hex_str.replace(" ", "").replace("\n", "").replace("\r", "")
        cleaned = cleaned.replace("0x", "").replace("0X", "").replace(",", "")
        cleaned = cleaned.replace(";", "")

        result = bytearray()
        i = 0
        while i < len(cleaned):
            if i + 1 < len(cleaned):
                try:
                    result.append(int(cleaned[i:i+2], 16))
                    i += 2
                except ValueError:
                    i += 1
            else:
                break
        return bytes(result)

    @staticmethod
    def pack_binary(values: List[float], dtype: str = "<f") -> bytes:
        """将数值列表打包为二进制字节"""
        fmt_map = {
            "uint8": "B", "int8": "b",
            "uint16_le": "<H", "uint16_be": ">H",
            "int16_le": "<h", "int16_be": ">h",
            "uint32_le": "<I", "uint32_be": ">I",
            "int32_le": "<i", "int32_be": ">i",
            "float32_le": "<f", "float32_be": ">f",
        }
        fmt = fmt_map.get(dtype, "<f")
        try:
            return struct.pack(f"<{len(values)}{fmt[1:]}", *values)
        except struct.error:
            return b""
