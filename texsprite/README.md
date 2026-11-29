# texsprite

## 题面（可直接粘贴）

纹理精灵图集定位（UV 子矩形 + 出血）。约束：子矩形 UV 与图集布局解析 ≤1e-12；出血按半像素内缩且内缩后仍在原矩形内（≤1e-12）；mip 级下 UV 收缩正确（单调）；子矩形不重叠（≤1e-12）；1 万次查询不超过 300 ms；非法图集尺寸可区分报错。 工作目录为仓库内的 texsprite/。 验收：cd texsprite && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd texsprite && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
