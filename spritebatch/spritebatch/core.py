"""spritebatch 核心 API（仅使用 Python 标准库）。

精灵以 ``(page, depth)`` 二元组表示：``page`` 为纹理页 id，``depth`` 为
排序深度。同一纹理页的精灵合并为同一批；当一批超过 ``max_batch`` 上限时，
按提交顺序拆成多个子批。每个批对应一次绘制调用。
"""

import math


class SpriteBatchError(ValueError):
    """spritebatch 参数错误的基类（仍是 ValueError）。"""


class InvalidBatchLimitError(SpriteBatchError):
    """非法的批大小上限。"""


class InvalidSpriteError(SpriteBatchError):
    """非法的精灵序列或精灵数据。"""


def _is_real_number(value):
    """深度只接受 int/float（排除 bool），且不允许 NaN。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not math.isnan(value)


class SpriteBatch:
    def __init__(self, max_batch):
        """构造批处理器。

        :param max_batch: 单批精灵数上限，必须为正整数。
        :raises InvalidBatchLimitError: 上限不是正整数时抛出。
        """
        if isinstance(max_batch, bool) or not isinstance(max_batch, int) \
                or max_batch <= 0:
            raise InvalidBatchLimitError(
                "max_batch 必须为正整数，得到 %r" % (max_batch,)
            )
        self.max_batch = max_batch

    @staticmethod
    def _group(sprites):
        """校验输入并按纹理页稳定分组。

        :raises InvalidSpriteError: 精灵序列为空、元素不是二元组、
            页 id 不是整数或深度为非法数值（含 NaN）时抛出。
        """
        if not isinstance(sprites, (list, tuple)) or len(sprites) == 0:
            raise InvalidSpriteError("sprites 必须为非空的精灵序列")

        groups = {}
        page_order = []
        for index, sprite in enumerate(sprites):
            if not isinstance(sprite, (tuple, list)) or len(sprite) != 2:
                raise InvalidSpriteError(
                    "第 %d 个精灵必须是 (page, depth) 二元组，得到 %r"
                    % (index, sprite)
                )
            page, depth = sprite
            if isinstance(page, bool) or not isinstance(page, int):
                raise InvalidSpriteError(
                    "第 %d 个精灵的纹理页 id 必须为整数，得到 %r"
                    % (index, page)
                )
            if not _is_real_number(depth):
                raise InvalidSpriteError(
                    "第 %d 个精灵的深度必须为非 NaN 数值，得到 %r"
                    % (index, depth)
                )

            bucket = groups.get(page)
            if bucket is None:
                bucket = []
                groups[page] = bucket
                page_order.append(page)
            bucket.append((page, depth))
        return groups, page_order

    def batches(self, sprites):
        """将精灵按纹理页合并为批，超上限时按提交顺序拆批。

        返回值是批的列表，每批也是列表；批内精灵保持提交顺序，
        批本身按纹理页首次出现的顺序排列。本方法不修改输入序列。

        :raises InvalidSpriteError: 精灵数据非法时抛出。
        """
        groups, page_order = self._group(sprites)
        cap = self.max_batch
        result = []
        for page in page_order:
            items = groups[page]
            for start in range(0, len(items), cap):
                # 切片得到新 list，保证不暴露/修改内部状态
                result.append(items[start:start + cap])
        return result

    def draw_calls(self, sprites):
        """绘制调用数，与 :meth:`batches` 返回的批数严格一致。"""
        return len(self.batches(sprites))
