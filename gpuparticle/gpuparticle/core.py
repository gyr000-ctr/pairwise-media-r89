"""gpuparticle 核心 API（初始未实现，仅标准库）。"""


class GpuParticle:
    def __init__(self, count, seed):
        """构造"""
        raise NotImplementedError

    def state(self, i, frame):
        """粒子状态"""
        raise NotImplementedError

    def sorted_by_depth(self, frame):
        """深度排序"""
        raise NotImplementedError
