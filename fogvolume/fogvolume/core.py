"""fogvolume 核心 API（初始未实现，仅标准库）。"""


class FogVolume:
    def __init__(self, steps):
        """构造"""
        raise NotImplementedError

    def transmittance(self, density, dist):
        """透过率"""
        raise NotImplementedError

    def march(self, field, a, b):
        """步进积分"""
        raise NotImplementedError
