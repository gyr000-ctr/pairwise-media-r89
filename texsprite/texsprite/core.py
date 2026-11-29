"""texsprite 核心 API：精灵图集 UV 子矩形定位与出血内缩（仅标准库）。

UV 约定：rect = (x, y, w, h) 为图集像素坐标，返回 (u0, v0, u1, v1) 归一化坐标。
mip 级 k 的纹素尺寸为 size / 2**k；子矩形原点的归一化位置与 mip 无关，
宽高按 floor(w / 2**k) 收缩，因此 UV 宽高与右/上边缘随 mip 单调不增。
"""

import math
from bisect import bisect_left

# 浮点比较容差：UV 解析与重叠判定均要求 <= 1e-12。
EPS = 1e-12

__all__ = [
    "TexSprite",
    "TexSpriteError",
    "AtlasSizeError",
    "PaddingError",
    "RectError",
    "MipError",
]


class TexSpriteError(ValueError):
    """texsprite 参数错误基类（仍为 ValueError，可按子类区分错误来源）。"""


class AtlasSizeError(TexSpriteError):
    """非法图集尺寸。"""


class PaddingError(TexSpriteError):
    """非法填充间距。"""


class RectError(TexSpriteError):
    """非法子矩形。"""


class MipError(TexSpriteError):
    """非法 mip 层级或该层级下子矩形无纹素覆盖。"""


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_real(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


class TexSprite:
    def __init__(self, size, pad):
        """构造 size×size 的图集，pad 为像素级填充间距（正整数）。"""
        if not _is_int(size) or size <= 0 or (size & (size - 1)) != 0:
            raise AtlasSizeError(
                "atlas size must be a positive power-of-two integer, got %r" % (size,)
            )
        if not _is_int(pad) or pad <= 0:
            raise PaddingError(
                "padding must be a positive integer, got %r" % (pad,)
            )
        self.size = size
        self.pad = pad
        self._max_mip = size.bit_length() - 1  # log2(size)

    def _validate_rect(self, rect):
        try:
            x, y, w, h = rect
        except (TypeError, ValueError) as exc:
            raise RectError(
                "rect must be a 4-component sequence (x, y, w, h)"
            ) from exc
        if not all(_is_real(v) for v in (x, y, w, h)):
            raise RectError(
                "rect components must be finite real numbers, got %r" % (rect,)
            )
        if w <= 0.0 or h <= 0.0:
            raise RectError(
                "rect width and height must be positive, got %r" % (rect,)
            )
        if x < 0.0 or y < 0.0 or x + w > self.size or y + h > self.size:
            raise RectError("rect is outside the %d×%d atlas: %r" % (self.size, self.size, rect))
        return x, y, w, h

    def _validate_mip(self, mip):
        if not _is_int(mip) or mip < 0:
            raise MipError("mip must be a non-negative integer, got %r" % (mip,))
        if mip > self._max_mip:
            raise MipError(
                "mip %d exceeds the atlas mip chain (max %d for size %d)"
                % (mip, self._max_mip, self.size)
            )
        return mip

    @staticmethod
    def _floor_half(value, scale):
        # 整数路径保持精确；浮点路径按 floor 收缩到 mip 纹素网格。
        if isinstance(value, int):
            return value // scale
        return math.floor(value / scale)

    def _uv_at_mip(self, rect, mip):
        x, y, w, h = self._validate_rect(rect)
        self._validate_mip(mip)
        scale = 1 << mip
        dim = self.size >> mip
        # 原点的归一化位置与 mip 无关；宽高按 mip 纹素取整收缩。
        pw = self._floor_half(w, scale)
        ph = self._floor_half(h, scale)
        if pw <= 0 or ph <= 0:
            raise MipError(
                "rect %r has no texel footprint at mip %d" % (rect, mip)
            )
        u0 = x / self.size
        v0 = y / self.size
        u1 = u0 + pw / dim
        v1 = v0 + ph / dim
        return u0, v0, u1, v1, dim

    def uv(self, rect, mip):
        """返回 mip 级下的 UV 子矩形 (u0, v0, u1, v1)，元素均为 float。"""
        u0, v0, u1, v1, _ = self._uv_at_mip(rect, mip)
        return (u0, v0, u1, v1)

    def inset(self, rect, mip):
        """出血处理：四边各内缩半个 mip 纹素，结果仍严格位于原子矩形内。"""
        u0, v0, u1, v1, dim = self._uv_at_mip(rect, mip)
        half = 0.5 / dim
        return (u0 + half, v0 + half, u1 - half, v1 - half)

    def overlap(self, rects):
        """判定一组子矩形是否存在面积重叠（边缘相切不算重叠，容差 1e-12）。

        扫描线实现：事件按 x 排序（同坐标先移除后添加，相切不算重叠），
        活动集合按 y0 有序且彼此内部不相交，新矩形只需用二分查找比较
        y 方向上的前后邻居，复杂度 O(n log n) 次比较。
        """
        if not isinstance(rects, (list, tuple)) or len(rects) == 0:
            raise RectError("rects must be a non-empty sequence of rects")
        events = []
        for rect in rects:
            u0, v0, u1, v1 = self.uv(rect, 0)
            # (x, kind)：kind=0 移除、kind=1 添加，保证同坐标先移除。
            events.append((u0, 1, v0, v1, u1))
            events.append((u1, 0, v0, v1, u1))
        events.sort()

        active = []  # 按 y0 排序的 (y0, y1, x1)
        for x, kind, y0, y1, x1 in events:
            if kind == 0:
                idx = bisect_left(active, (y0, y1, x1))
                # 同一矩形的添加项必然在活动集合中。
                while idx < len(active) and active[idx][0] == y0:
                    if active[idx][1] == y1 and active[idx][2] == x1:
                        active.pop(idx)
                        break
                    idx += 1
                continue
            pos = bisect_left(active, (y0, float("inf"), float("inf")))
            # 活动集合内部 y 方向互不相交，仅需检查前后邻居。
            if pos > 0:
                py0, py1, px1 = active[pos - 1]
                if px1 > x + EPS and y0 < py1 - EPS:
                    return True
            if pos < len(active):
                ny0, ny1, nx1 = active[pos]
                if nx1 > x + EPS and ny0 < y1 - EPS:
                    return True
            active.insert(pos, (y0, y1, x1))
        return False
