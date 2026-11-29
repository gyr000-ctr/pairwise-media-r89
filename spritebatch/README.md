# spritebatch

## 题面（可直接粘贴）

精灵批处理（纹理页合并 + 状态切换计数）。约束：同纹理页精灵合并为一批且批数等于纹理页数（≤1e-12）；批内保持提交顺序（稳定）；溢出批大小上限时拆批但顺序不变；绘制调用数与批数一致；1 万精灵不超过 400 ms；非法批上限可区分报错。 工作目录为仓库内的 spritebatch/。 验收：cd spritebatch && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd spritebatch && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
