# fogvolume

## 题面（可直接粘贴）

雾体积分（射线步进 + 密度场）。约束：透过率由可分离步进求得且与解析积分 ≤1e-6（均匀密度时解析）；步进与解析在 1e-4 步长下趋同（单调收敛）；密度场非负；步数可配；10 万条射线不超过 700 ms；非法步数可区分报错。 工作目录为仓库内的 fogvolume/。 验收：cd fogvolume && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd fogvolume && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
