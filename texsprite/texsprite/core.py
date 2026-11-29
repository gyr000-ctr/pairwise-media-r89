"""texsprite 核心 API（初始未实现，仅标准库）。"""


class TexSprite:
    def __init__(self, size, pad):
        """构造"""
        raise NotImplementedError

    def uv(self, rect, mip):
        """UV 子矩形"""
        raise NotImplementedError

    def inset(self, rect, mip):
        """出血内缩"""
        raise NotImplementedError
