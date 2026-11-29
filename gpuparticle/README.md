# gpuparticle

## 题面（可直接粘贴）

GPU 粒子（确定性发射 + 排序）。约束：粒子状态由（索引, 帧）哈希确定且可复现；同帧两次求值一致、不同帧不同；位置在包围盒内（≤1e-12）；按深度排序与暴力排序一致（≤1e-12）；1 万粒子不超过 400 ms；非法帧可区分报错。 工作目录为仓库内的 gpuparticle/。 验收：cd gpuparticle && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd gpuparticle && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
