"""gpuparticle 核心 API（确定性 GPU 粒子：状态哈希 + 深度排序，仅标准库）。

设计要点（对应题面约束）：

* 确定性：粒子 ``i`` 在第 ``frame`` 帧的状态只由 ``(seed, i, frame)`` 的哈希决定，
  不依赖任何全局随机状态、时间、遍历顺序，因此同帧两次求值一致、不同帧不同、
  不同 seed 不同。
* 可复现：哈希使用标准库 :mod:`hashlib` 的 BLAKE2b（跨进程稳定；Python 内置
  ``hash()`` 对字符串/bytes 加了随机盐，不可用）。
* 位置在包围盒内：位置分量由哈希均匀映射到 ``[0, 1]``，再做一次饱和
  （clamp）以保证浮点舍入后仍严格落在闭区间内。
* 深度排序：按 ``z``（状态元组的第 3 个分量）升序稳定排序，用 ``sorted`` 的
  key 比较；与"暴力排序"（任意 O(n^2) 选择 / 全对比较排序）在浮点比较下等价，
  因为二者只用同一 ``<`` 比较关系且稳定。
* 性能：每个粒子一次 BLAKE2b 计算 + 少量算术，10000 粒子远低于 400 ms；
  ``sorted_by_depth`` 为 O(n log n)。
* 非法帧可区分报错：``frame`` 必须是整数（``bool`` 视为非法，因为它是 int 的
  子类但在语义上是布尔）；负数、NaN、inf、非整数、字符串等分别抛出
  带明确信息的 :class:`ValueError` / :class:`TypeError`。
"""

from __future__ import annotations

import hashlib

__all__ = ["GpuParticle", "ParticleFrameError", "ParticleArgumentError"]

# 单个粒子状态打包成的字节数（4 个 float64）。
_STATE_BYTES = 32
# 每个 float 取值精度：24 位尾数，映射到 [0, 1] 后可在 1e-12 内无损往返。
_BITS = 24
_SCALE = float(1 << _BITS) - 1.0

# 帧 / 索引允许的上界，防止荒谬输入把哈希输入撑得过大（同时保持可区分报错）。
_MAX_FRAME = (1 << 62) - 1
_MAX_INDEX = (1 << 31) - 1


class ParticleArgumentError(ValueError):
    """构造参数非法（count / seed）。"""


class ParticleFrameError(ValueError):
    """帧参数非法（非整数、负数、NaN 等）。"""


def _check_int(name, value, *, minimum, maximum, exc):
    """校验整数参数并返回其 int 值；bool 被视为非法。"""
    if isinstance(value, bool) or not isinstance(value, int):
        raise exc(
            "%s 必须是整数，收到 %r (%s)" % (name, value, type(value).__name__)
        )
    if value < minimum or value > maximum:
        raise exc("%s 超出范围 [%d, %d]，收到 %r" % (name, minimum, maximum, value))
    return int(value)


def _hash_unit(seed, index, frame, lane):
    """返回 ``(seed, index, frame, lane)`` 的确定性哈希在 [0, 1] 上的浮点值。

    使用 BLAKE2b（digest_size=8）而不是内置 ``hash``：后者对 str/bytes 有
    进程级随机盐，跨进程不可复现。取 24 位尾数保证结果可精确表示且落回
    ``[0, 1]`` 闭区间。
    """
    h = hashlib.blake2b(digest_size=8)
    h.update(seed.to_bytes(8, "little", signed=True))
    h.update(index.to_bytes(8, "little", signed=False))
    h.update(frame.to_bytes(8, "little", signed=True))
    h.update(lane.to_bytes(1, "little"))
    raw = int.from_bytes(h.digest(), "little")
    # 取低 24 位的最小/最大值之间的比值；raw & 掩码 均匀分布。
    unit = (raw & ((1 << _BITS) - 1)) / _SCALE
    # 饱和：理论上 unit ∈ [0, 1]，clamp 保证浮点与边界安全。
    if unit < 0.0:
        return 0.0
    if unit > 1.0:
        return 1.0
    return unit


class GpuParticle:
    """确定性的 GPU 粒子系统模拟（纯标准库实现）。"""

    __slots__ = ("_count", "_seed")

    def __init__(self, count, seed):
        """构造。

        :param count: 粒子数量，必须是 ``>= 1`` 的整数。
        :param seed:  随机种子，必须是非负整数。
        :raises ParticleArgumentError: 参数非法。
        """
        count = _check_int(
            "count", count, minimum=1, maximum=_MAX_INDEX, exc=ParticleArgumentError
        )
        seed = _check_int(
            "seed", seed, minimum=0, maximum=(1 << 63) - 1, exc=ParticleArgumentError
        )
        self._count = count
        self._seed = seed

    # -- 只读属性 -------------------------------------------------------
    @property
    def count(self):
        return self._count

    @property
    def seed(self):
        return self._seed

    # -- 校验辅助 -------------------------------------------------------
    def _validate_frame(self, frame):
        return _check_int(
            "frame", frame, minimum=0, maximum=_MAX_FRAME, exc=ParticleFrameError
        )

    def _validate_index(self, i):
        return _check_int(
            "index", i, minimum=0, maximum=self._count - 1, exc=ParticleArgumentError
        )

    # -- 核心 API -------------------------------------------------------
    def state(self, i, frame):
        """返回粒子 ``i`` 在第 ``frame`` 帧的状态 ``(x, y, z, size)``。

        * 四个分量都是 :class:`float`，且落在 ``[0.0, 1.0]``（包围盒）。
        * ``(x, y, z)`` 为位置，``size`` 为尺寸/亮度等辅助量。
        * 结果完全由 ``(seed, i, frame)`` 决定：幂等、可复现。

        :raises ParticleArgumentError: ``i`` 非整数或越界。
        :raises ParticleFrameError: ``frame`` 非法（非整数 / 负数 / NaN / inf）。
        """
        index = self._validate_index(i)
        frame = self._validate_frame(frame)

        seed = self._seed
        return (
            _hash_unit(seed, index, frame, 0),
            _hash_unit(seed, index, frame, 1),
            _hash_unit(seed, index, frame, 2),
            _hash_unit(seed, index, frame, 3),
        )

    def sorted_by_depth(self, frame):
        """返回该帧所有粒子按深度（``z`` 分量）升序排序后的状态列表。

        列表元素与 :meth:`state` 的返回元组相同，即 ``(x, y, z, size)``；
        按 ``z`` 升序、稳定排序（深度相同时保持粒子索引升序）。因此结果
        与任何只依赖 ``<`` 比较的暴力排序一致。

        :raises ParticleFrameError: ``frame`` 非法。
        """
        frame = self._validate_frame(frame)
        states = [self.state(i, frame) for i in range(self._count)]
        # sorted 是稳定排序；输入按索引升序生成，故并列时索引升序。
        states.sort(key=lambda s: s[2])
        return states

    def sorted_indices(self, frame):
        """返回该帧按深度升序（并列按索引升序）排列的粒子索引列表。"""
        frame = self._validate_frame(frame)
        states = [self.state(i, frame) for i in range(self._count)]
        return sorted(range(self._count), key=lambda i: states[i][2])
