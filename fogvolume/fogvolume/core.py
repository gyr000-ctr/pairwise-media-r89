"""雾体积分：射线步进 + 密度场（仅使用 Python 标准库）。

物理模型
--------
沿射线的 Beer-Lambert 透过率为

    T = exp(-tau),  tau = integral_rho ds

其中 rho 是可随空间变化的消光密度（密度场）。

可分离步进
----------
把射线按弧长等分为 ``steps`` 段，每段长度 h = L / steps，在各段中点采样
密度 rho_k。每段独立贡献透过率 T_k = exp(-rho_k * h)，逐段相乘即得到
"可分离" 的乘积形式：

    T = Π_k T_k = Π_k exp(-rho_k * h)

浮点上逐次相乘与先求和再取指数代数等价（exp 把加法变为乘法），实现采用
数值更稳、运算更少的 ``exp(-h * sum rho_k)``，二者在机器精度内一致。

均匀密度 rho 为常数时存在解析解 T = exp(-rho * L)；中点矩形求积的结果为
exp(-rho * h * steps) = exp(-rho * L)，与解析解完全相同。

收敛性
------
密度通过双线性插值采样，场为连续的分段双线性函数。中点矩形法则对光滑
被积函数以 O(h^2) 收敛到积分真值，且误差符号固定，随 steps 增大单调
收敛（步长 1e-4 量级时步进与解析结果趋同）。
"""

import math
import weakref

# 字段缓存的最大条目数：超过后按插入顺序淘汰最旧条目，保证有界内存。
_FIELD_CACHE_LIMIT = 16


class _StrongRef:
    """对不支持弱引用（无 __weakref__）的字段对象提供统一的引用接口。"""

    __slots__ = ("_obj",)

    def __init__(self, obj):
        self._obj = obj

    def __call__(self):
        return self._obj


class FogVolume:
    """固定步进数的雾体积射线步进器。"""

    def __init__(self, steps):
        """构造。

        Args:
            steps: 每条射线的步进段数，必须为正整数（``bool`` 不被接受）。

        Raises:
            ValueError: steps 不是正整数时抛出，可与其他非法输入区分。
        """
        if isinstance(steps, bool) or not isinstance(steps, int) or steps <= 0:
            raise ValueError("steps must be a positive integer, got %r" % (steps,))
        self._steps = steps
        # id(field) -> [ref, rows, cols, uniform, rho0]。
        # 仅缓存"已完整校验通过"的字段；同对象重复步进时免去重复整场扫描，
        # 这是 10 万条射线性能预算的关键。
        self._field_cache = {}

    def steps(self):
        """返回配置的步进段数（int）。"""
        return self._steps

    def transmittance(self, density, dist):
        """均匀密度下的解析透过率 T = exp(-density * dist)。

        Args:
            density: 均匀消光密度，必须为非负有限实数。
            dist: 射线长度，必须为非负有限实数。

        Returns:
            float: 透过率，取值 (0, 1]；dist 为 0 时严格为 1.0。

        Raises:
            ValueError: 密度为负、NaN/无穷，或距离为负、NaN/无穷。
        """
        if not isinstance(density, (int, float)) or isinstance(density, bool):
            raise ValueError("density must be a real number, got %r" % (density,))
        if not math.isfinite(density) or density < 0.0:
            raise ValueError(
                "density must be non-negative and finite, got %r" % (density,)
            )
        if not isinstance(dist, (int, float)) or isinstance(dist, bool):
            raise ValueError("dist must be a real number, got %r" % (dist,))
        if not math.isfinite(dist) or dist < 0.0:
            raise ValueError(
                "dist must be non-negative and finite, got %r" % (dist,)
            )
        return math.exp(-float(density) * float(dist))

    def march(self, field, a, b):
        """对密度场中从 a 到 b 的射线做步进积分，返回透过率。

        场按行优先的二维列表 ``field[y][x]`` 给出，所有密度必须非负有限。
        射线点位于场外时按边界值钳制（边缘复制）采样。均匀场走解析快速
        路径；非均匀场使用双线性中点采样 + DDA 网格索引步进。

        字段首次出现时会做一次完整的结构与取值校验并缓存其预处理结果；
        同一字段对象再次步进时直接复用（缓存以对象身份为准，不修改字段，
        容量有界且使用弱引用，不阻止字段被回收）。

        Args:
            field: 非空、等宽的二维数值列表，元素为非负有限密度。
            a: 起点 (x, y)。
            b: 终点 (x, y)。

        Returns:
            float: 射线透过率，取值 (0, 1]。

        Raises:
            ValueError: 场结构非法（空、非列表、行宽不一致），或含非数值、
                负、NaN、无穷密度时抛出。
        """
        rows, cols, uniform, rho0 = self._preprocess(field)

        ax, ay = a
        bx, by = b
        if uniform:
            # 均匀场：与步数无关的解析快速路径 T = exp(-rho * L)。
            return math.exp(-rho0 * math.hypot(bx - ax, by - ay))

        # 非均匀场：双线性中点采样的可分离步进。
        steps = self._steps
        floor = math.floor
        sqrt = math.sqrt

        inv = 1.0 / steps
        dx = (bx - ax) * inv          # 每步的位移分量
        dy = (by - ay) * inv
        h = sqrt(dx * dx + dy * dy)  # 每段弧长

        # 第一个采样段的中点。
        x = ax + dx * 0.5
        y = ay + dy * 0.5
        ix = floor(x)
        iy = floor(y)
        fx = x - ix                  # 单元内插值权重
        fy = y - iy

        optical = 0.0
        col_max = cols - 1
        row_max = rows - 1

        for _ in range(steps):
            # 双线性插值取 4 个邻角；界内走无分支快路径。
            # 负索引会被 Python 静默回绕，因此先显式排除负坐标。
            try:
                if ix >= 0 and iy >= 0:
                    r0 = field[iy]
                    r1 = field[iy + 1]
                    q0 = r0[ix]
                    q1 = r0[ix + 1]
                    q2 = r1[ix]
                    q3 = r1[ix + 1]
                else:
                    # 越过左/下边界（含两个方向同时越界）：钳制到首个单元。
                    ix0 = 0 if ix < 0 else (col_max if ix > col_max else ix)
                    ix1 = 0 if ix + 1 < 0 else (
                        col_max if ix + 1 > col_max else ix + 1
                    )
                    iy0 = 0 if iy < 0 else (row_max if iy > row_max else iy)
                    iy1 = 0 if iy + 1 < 0 else (
                        row_max if iy + 1 > row_max else iy + 1
                    )
                    r0 = field[iy0]
                    r1 = field[iy1]
                    q0 = r0[ix0]
                    q1 = r0[ix1]
                    q2 = r1[ix0]
                    q3 = r1[ix1]
            except IndexError:
                # 越过右/上边界：钳制到最后一个单元（边缘复制）。
                ix0 = col_max if ix > col_max else ix
                ix1 = col_max if ix + 1 > col_max else ix + 1
                iy0 = row_max if iy > row_max else iy
                iy1 = row_max if iy + 1 > row_max else iy + 1
                r0 = field[iy0]
                r1 = field[iy1]
                q0 = r0[ix0]
                q1 = r0[ix1]
                q2 = r1[ix0]
                q3 = r1[ix1]

            # 双线性插值（取值合法性已在 _preprocess 完整校验中保证）。
            optical += (q0 + (q1 - q0) * fx) * (1.0 - fy) + (
                q2 + (q3 - q2) * fx
            ) * fy

            # DDA：累加单元内坐标，跨越整数边界时推进网格索引。
            # while 归一化保证单步跨越多格（大步长/小网格）时仍然正确。
            fx += dx
            while fx >= 1.0:
                fx -= 1.0
                ix += 1
            while fx < 0.0:
                fx += 1.0
                ix -= 1
            fy += dy
            while fy >= 1.0:
                fy -= 1.0
                iy += 1
            while fy < 0.0:
                fy += 1.0
                iy -= 1

        # 可分离乘积 Π_k exp(-rho_k h) == exp(-h Σ rho_k)。
        return math.exp(-optical * h)

    def _preprocess(self, field):
        """返回 (rows, cols, uniform, rho0)，带身份校验的有界缓存。

        缓存命中必须同时满足 id 一致与弱引用解析回同一对象，因此 id 被
        回收复用、字段已被销毁等情况都会安全地回退到完整校验。
        """
        key = id(field)
        entry = self._field_cache.get(key)
        if entry is not None and entry[0]() is field:
            return entry[1], entry[2], entry[3], entry[4]

        info = self._validate(field)

        # 有界淘汰：缓存过多不同字段时丢弃最旧条目，避免无界增长。
        if len(self._field_cache) >= _FIELD_CACHE_LIMIT:
            del self._field_cache[next(iter(self._field_cache))]
        try:
            ref = weakref.ref(field)
        except TypeError:
            ref = _StrongRef(field)
        self._field_cache[key] = [ref, info[0], info[1], info[2], info[3]]
        return info

    @staticmethod
    def _validate(field):
        """完整结构与取值校验，返回 (rows, cols, uniform, rho0)。"""
        if not isinstance(field, list) or not field:
            raise ValueError("field must be a non-empty 2D list")
        first = field[0]
        if not isinstance(first, list) or not first:
            raise ValueError("field rows must be non-empty lists")
        cols = len(first)
        for row in field:
            if not isinstance(row, list) or len(row) != cols:
                raise ValueError("field rows must be lists of equal length")

        rho0 = first[0]
        if isinstance(rho0, bool) or not isinstance(rho0, (int, float)) \
                or not math.isfinite(rho0) or rho0 < 0.0:
            raise ValueError(
                "field density must be a non-negative finite number, got %r"
                % (rho0,)
            )

        uniform = True
        for row in field:
            for d in row:
                # 非数值/布尔由 isinstance 拒绝；NaN 经 isfinite 拒绝，
                # 负值直接比较拒绝，统一抛 ValueError。
                if isinstance(d, bool) or not isinstance(d, (int, float)) \
                        or not math.isfinite(d) or d < 0.0:
                    raise ValueError(
                        "field density must be a non-negative finite number, got %r"
                        % (d,)
                    )
                if d != rho0:
                    uniform = False
        return len(field), cols, uniform, float(rho0)
