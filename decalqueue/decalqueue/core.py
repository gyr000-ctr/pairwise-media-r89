"""decalqueue 核心 API（初始未实现，仅标准库）。"""


class DecalQueue:
    def __init__(self, cap):
        """构造"""
        raise NotImplementedError

    def push(self, decal, priority):
        """提交"""
        raise NotImplementedError

    def drain(self):
        """取出"""
        raise NotImplementedError

    def size(self):
        """长度"""
        raise NotImplementedError
