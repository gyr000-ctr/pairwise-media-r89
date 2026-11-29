"""spritebatch 核心 API（初始未实现，仅标准库）。"""


class SpriteBatch:
    def __init__(self, max_batch):
        """构造"""
        raise NotImplementedError

    def batches(self, sprites):
        """分批"""
        raise NotImplementedError

    def draw_calls(self, sprites):
        """绘制调用数"""
        raise NotImplementedError
