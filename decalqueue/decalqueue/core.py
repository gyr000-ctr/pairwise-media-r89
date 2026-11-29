"""decalqueue 核心 API（仅使用 Python 标准库）。

数据结构
========
* **索引最小堆**：堆数组 ``self._heap`` 存放存活的 :class:`Entry`，每个条目
  通过 ``Entry.pos`` 反向记录自己在堆中的下标（索引堆），交换时同步维护，
  因此替换/下沉等操作都能在 O(log n) 完成。
* **惰性删除**：条目带 ``alive`` 墓碑标记。淘汰、清空、出队只翻转标记并摘除
  索引，记录主表 ``self._records`` 保留墓碑，任何枚举场景都跳过 ``alive=False``
  的死条目，而不是在各处即时清扫。
* **去重表**：``(material, position) -> Entry`` 的哈希表，只登记存活条目；
  重复贴花在原条目上累加权重，不新建条目、不增加堆规模。

淘汰策略与暴力全排序一致：堆键为 ``(priority, -seq)``——优先级低的先淘汰，
同级中提交最晚者位于堆顶、最先被淘汰（保留最老条目）；存活集合恰好是按
``(-priority, seq)`` 全排序后的前 cap 个。
"""

__all__ = [
    "DecalQueue",
    "Entry",
    "DecalQueueError",
    "CapacityError",
    "PriorityError",
    "DecalError",
]


class DecalQueueError(ValueError):
    """队列参数类错误的公共基类（仍然是 ``ValueError``）。"""


class CapacityError(DecalQueueError):
    """非法容量（构造或运行期重设时）。"""


class PriorityError(DecalQueueError):
    """非法优先级（NaN、负数或非数值）。"""


class DecalError(DecalQueueError):
    """非法贴花（空贴花、缺少材质/位置、不可哈希等）。"""


class Entry:
    """一条贴花记录（堆节点 + 去重表值 + 统计记录三合一）。"""

    __slots__ = (
        "seq", "priority", "decal", "material", "position",
        "weight", "key", "pos", "alive",
    )

    def __init__(self, seq, priority, decal, material, position, weight):
        self.seq = seq                 # 全局提交序号
        self.priority = priority
        self.decal = decal             # 原始贴花对象，drain 原样返回
        self.material = material
        self.position = position
        self.weight = weight           # 重复贴花在此累加
        self.key = (material, position)
        self.pos = -1                  # 索引堆中的位置，-1 表示不在堆中
        self.alive = True              # 墓碑标记（惰性删除）

    def heap_key(self):
        """最小堆键：优先级升序；同级按提交序降序（``-seq``）。

        堆顶 = 优先级最低者；同级中提交最晚（``-seq`` 最小）者位于堆顶，
        因此容量满时弹出堆顶恰好实现「低优先级先淘汰、同级 FIFO（保留
        最老条目）」，与暴力全排序 ``(-priority, seq)`` 取 top-cap 的
        补集严格一致。
        """
        return (self.priority, -self.seq)

    def __repr__(self):  # pragma: no cover - 调试辅助
        return (
            "Entry(seq=%r, priority=%r, key=%r, weight=%r, alive=%r)"
            % (self.seq, self.priority, self.key, self.weight, self.alive)
        )


class _EntryView:
    """条目只读快照（由 :meth:`DecalQueue.entries` / :meth:`records` 返回）。"""

    __slots__ = ("seq", "priority", "decal", "material", "position",
                 "weight", "alive")

    def __init__(self, entry, with_alive=False):
        self.seq = entry.seq
        self.priority = entry.priority
        self.decal = entry.decal
        self.material = entry.material
        self.position = entry.position
        self.weight = entry.weight
        self.alive = entry.alive if with_alive else True

    @property
    def key(self):
        return (self.material, self.position)

    def __eq__(self, other):
        return isinstance(other, _EntryView) and self.seq == other.seq

    def __hash__(self):
        return hash(self.seq)

    def __repr__(self):  # pragma: no cover - 调试辅助
        return (
            "EntryView(seq=%r, priority=%r, key=%r, weight=%r)"
            % (self.seq, self.priority, (self.material, self.position), self.weight)
        )


def _is_real_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _is_finite_number(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    return x == x  # 排除 NaN


def _normalise_weight(w):
    if _is_finite_number(w) and w >= 0:
        return w
    return 1.0


def _check_material(material):
    """材质只拒绝 None 与空字符串/空 bytes；0、False 等假值是合法材质。"""
    if material is None or material == "" or material == b"":
        raise DecalError("decal is missing a non-empty 'material'")


class DecalQueue:
    """容量受限的贴花优先级队列。

    参数
    ----
    cap:
        初始容量，必须是 ``>= 1`` 的整数。运行期可用 :meth:`set_capacity`
        重设；:meth:`clear` 后容量复位到构造时的初始值。
    """

    def __init__(self, cap=None, capacity=None):
        init_cap = cap if cap is not None else capacity
        if not _is_real_int(init_cap) or init_cap < 1:
            raise CapacityError("capacity must be an int >= 1, got %r" % (init_cap,))
        self._init_cap = init_cap
        self._cap = init_cap
        self._heap = []          # 索引最小堆，元素为 Entry（仅存活条目）
        self._dedup = {}         # (material, position) -> Entry（仅存活条目）
        self._records = []       # 全部唯一提交记录，含惰性墓碑
        self._seq = 0            # 下一个提交序号
        self._pushed = 0         # 唯一入队总数（重复合并不计数）
        self._drained = 0        # 累计出队数
        self._evicted = 0        # 累计淘汰数
        self._merged = 0         # 重复贴花合并次数（统计旁路，不参与守恒式）
        self.comparisons = 0     # 可测的堆关键字比较计数

    # ------------------------------------------------------------------ #
    # 输入校验
    # ------------------------------------------------------------------ #
    @staticmethod
    def _check_priority(priority):
        if not _is_finite_number(priority):
            raise PriorityError(
                "priority must be a finite int/float, got %r" % (priority,)
            )
        if priority < 0:
            raise PriorityError(
                "priority must be >= 0, got %r" % (priority,)
            )

    @staticmethod
    def _extract_decal(decal):
        """从多种贴花表示中提取 (material, position, weight)。

        支持：
        * 字典：``{"material", "position", "weight"?}``（兼容 ``mat``/``pos``）；
        * 带 ``material``/``position`` 属性的对象（``weight`` 可选）；
        * 裸标量（如字符串）：材质取类型名、位置取其值，默认权重 1.0。
        """
        if decal is None:
            raise DecalError("decal must not be None")

        if isinstance(decal, dict):
            material = decal.get("material", decal.get("mat"))
            position = decal.get("position", decal.get("pos"))
            _check_material(material)
            if position is None:
                raise DecalError("decal is missing a 'position'")
            weight = _normalise_weight(decal.get("weight", 1.0))
        elif isinstance(decal, (tuple, list)):
            if len(decal) == 2:
                material, position = decal
                weight = 1.0
            elif len(decal) == 3:
                material, position, weight = decal
                weight = _normalise_weight(weight)
            else:
                raise DecalError(
                    "tuple/list decal must be (material, position) or "
                    "(material, position, weight)"
                )
            _check_material(material)
            if position is None:
                raise DecalError("decal is missing a 'position'")
        elif hasattr(decal, "material") and hasattr(decal, "position"):
            material = decal.material
            position = decal.position
            _check_material(material)
            if position is None:
                raise DecalError("decal is missing a 'position'")
            weight = _normalise_weight(getattr(decal, "weight", 1.0))
        else:
            if isinstance(decal, (str, bytes)) and len(decal) == 0:
                raise DecalError("decal must not be an empty string/bytes")
            material = type(decal).__name__
            position = decal
            weight = _normalise_weight(getattr(decal, "weight", 1.0))

        try:
            hash((material, position))
        except TypeError as exc:
            raise DecalError("decal (material, position) must be hashable") from exc
        return material, position, weight

    # ------------------------------------------------------------------ #
    # 索引最小堆原语（所有关键字比较都走 _less，便于计数）
    # ------------------------------------------------------------------ #
    def _less(self, a, b):
        self.comparisons += 1
        return a.heap_key() < b.heap_key()

    def _swap(self, i, j):
        heap = self._heap
        heap[i], heap[j] = heap[j], heap[i]
        heap[i].pos = i
        heap[j].pos = j

    def _sift_up(self, i):
        heap = self._heap
        while i > 0:
            parent = (i - 1) >> 1
            if self._less(heap[i], heap[parent]):
                self._swap(i, parent)
                i = parent
            else:
                break

    def _sift_down(self, i):
        heap = self._heap
        n = len(heap)
        while True:
            left = 2 * i + 1
            if left >= n:
                break
            right = left + 1
            child = left
            if right < n and self._less(heap[right], heap[left]):
                child = right
            if self._less(heap[child], heap[i]):
                self._swap(i, child)
                i = child
            else:
                break

    def _heap_append(self, entry):
        entry.pos = len(self._heap)
        self._heap.append(entry)
        self._sift_up(entry.pos)

    def _pop_min(self):
        """弹出堆顶（容量收缩时使用），摘除索引并立墓碑。"""
        root = self._heap[0]
        last = self._heap.pop()
        if self._heap:
            self._heap[0] = last
            last.pos = 0
            self._sift_down(0)
        root.alive = False
        root.pos = -1
        self._dedup.pop(root.key, None)
        self._evicted += 1
        return root

    # ------------------------------------------------------------------ #
    # 公共 API
    # ------------------------------------------------------------------ #
    def push(self, decal, priority):
        """提交一条贴花。

        返回 ``True`` 表示新条目被接纳（可能随后因容量不足被淘汰），
        返回 ``False`` 表示命中 ``(material, position)`` 去重、仅累加权重。
        """
        self._check_priority(priority)
        material, position, weight = self._extract_decal(decal)
        key = (material, position)

        old = self._dedup.get(key)
        if old is not None:
            # 去重：同材质同位置 -> 累加权重，不新建条目、不碰堆、不计 pushed
            old.weight += weight
            self._write_back_weight(old)
            self._merged += 1
            return False

        entry = Entry(self._seq, priority, decal, material, position, weight)
        self._seq += 1
        self._records.append(entry)
        self._pushed += 1

        if len(self._heap) < self._cap:
            self._heap_append(entry)
            self._dedup[key] = entry
            return True

        # 容量已满：用「与堆顶比较 + 替换堆顶下沉」保证单次 push
        # 关键字比较 <= 1 + 2*floor(log2(n)) <= 2*log2(n) + 2。
        # 堆键 (priority, -seq) 中 seq 全局唯一，故任意两个不同条目
        # 的键不会相等，只需严格小于判定。
        root = self._heap[0]
        if self._less(entry, root):
            # 新条目是更小的键（优先级更低；同级时 seq 更大 -> -seq 更小，
            # 即同级 FIFO 下新到者先淘汰）：直接给新条目立惰性墓碑。
            entry.alive = False
            self._evicted += 1
            return True

        # 否则堆顶仍是全局最小键：淘汰旧堆顶（立墓碑、出去重表），
        # 新条目占据堆顶后下沉。
        root.alive = False
        root.pos = -1
        self._dedup.pop(root.key, None)
        self._evicted += 1
        self._heap[0] = entry
        entry.pos = 0
        self._sift_down(0)
        self._dedup[key] = entry
        return True

    def drain(self):
        """按优先级降序、同级按提交序升序取出全部存活贴花，队列清空。"""
        # 堆中只有存活条目；墓碑由 alive 标记惰性保留在 _records 中。
        alive = [e for e in self._heap if e.alive]
        alive.sort(key=lambda e: (-e.priority, e.seq))
        out = [e.decal for e in alive]
        self._drained += len(alive)
        for e in alive:
            e.alive = False
            e.pos = -1
        self._dedup.clear()
        self._heap.clear()
        return out

    def size(self):
        """当前存活条目数。"""
        return len(self._heap)

    def set_capacity(self, cap):
        """运行期重设容量。

        收缩时按淘汰策略（最低优先级、同级最晚提交优先）逐条弹出，
        存活集合等价于按新容量对当前存活集合做暴力全排序后取 top-cap。
        """
        if not _is_real_int(cap) or cap < 1:
            raise CapacityError("capacity must be an int >= 1, got %r" % (cap,))
        self._cap = cap
        while len(self._heap) > cap:
            self._pop_min()
        return cap

    def clear(self):
        """清空队列：容量复位为初始容量，去重表、墓碑记录与统计全部归零。"""
        for e in self._heap:
            e.alive = False
            e.pos = -1
        self._heap.clear()
        self._dedup.clear()
        self._records.clear()
        self._seq = 0
        self._pushed = 0
        self._drained = 0
        self._evicted = 0
        self._merged = 0
        self.comparisons = 0
        self._cap = self._init_cap

    def stats(self):
        """返回统计快照；恒有 ``pushed == drained + alive + evicted``。

        ``pushed`` 为唯一入队数（重复合并不计数，与存活/淘汰守恒）；
        ``submissions`` 为全部 :meth:`push` 调用次数（含合并，
        恒等于 ``pushed + merged``）。
        """
        return {
            "pushed": self._pushed,
            "submissions": self._pushed + self._merged,
            "drained": self._drained,
            "evicted": self._evicted,
            "alive": len(self._heap),
            "merged": self._merged,
            "capacity": self._cap,
            "comparisons": self.comparisons,
        }

    def entries(self):
        """返回存活条目的快照列表，每项为只读的属性对象。"""
        return [_EntryView(e) for e in self._heap if e.alive]

    def records(self):
        """返回全部唯一提交记录的快照（含惰性墓碑）。

        每项为 :class:`_EntryView`，``alive`` 字段区分存活与已淘汰/已出队。
        可用于验证惰性删除：被淘汰的条目保留墓碑而不从记录主表移除。
        """
        return [_EntryView(e, with_alive=True) for e in self._records]

    def weight_of(self, material, position):
        """查看 ``(material, position)`` 存活贴花的累加权重；不存在返回 0。"""
        entry = self._dedup.get((material, position))
        return entry.weight if entry is not None else 0.0

    def reset_comparisons(self):
        """清零关键字比较计数器。"""
        self.comparisons = 0

    @staticmethod
    def _write_back_weight(entry):
        decal = entry.decal
        if isinstance(decal, dict):
            decal["weight"] = entry.weight
            return
        try:
            setattr(decal, "weight", entry.weight)
        except (AttributeError, TypeError):
            pass

    # ------------------------------------------------------------------ #
    # 属性与常见命名别名
    # ------------------------------------------------------------------ #
    def __len__(self):
        return len(self._heap)

    @property
    def capacity(self):
        return self._cap

    @property
    def pushed(self):
        return self._pushed

    @property
    def drained(self):
        return self._drained

    @property
    def evicted(self):
        return self._evicted

    @property
    def merged(self):
        return self._merged

    def comparison_count(self):
        return self.comparisons

    # 容量重设/清空的别名，适配不同调用方命名习惯
    resize = set_capacity
    reset_capacity = set_capacity
    set_cap = set_capacity
    reset = clear
