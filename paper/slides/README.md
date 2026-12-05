# 演示文稿（reveal.js）

本目录由 `src/course_eco_service/export/slides.py` 生成，**不要手工编辑 `index.html`**：
改内容请改 `slides.md`，然后重新生成。

## 文件

| 文件 | 说明 |
| --- | --- |
| `slides.md` | 内容源文件（手工维护）。`---` 分页，`#`/`##` 标题，`-` 项目符号，Markdown 表格，`` ``` `` 代码块，`![说明](figures/x.png)` 图片，`> 讲者备注` 备注，`<!-- layout: ... -->` 版式提示。 |
| `index.html` | 生成产物：reveal.js 4.6.1 单页演示文稿（14 页，中文）。 |

## 生成命令

在仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe -m course_eco_service.export.slides
```

可选参数：

```powershell
.\.venv\Scripts\python.exe -m course_eco_service.export.slides --source paper\slides\slides.md --out paper\slides\index.html
.\.venv\Scripts\python.exe -m course_eco_service.export.slides --check-only   # 只解析与校验，不写文件
```

生成器是**幂等**的：同样的 `slides.md` 重复生成得到逐字节相同的 `index.html`。
命令会在终端打印页数、图片引用/缺失数、表格数与带备注的页数。

## 打开方式

```powershell
start paper\slides\index.html
```

## 需要联网（重要）

reveal.js 的 CSS / JS 来自 CDN：

- `https://cdn.jsdelivr.net/npm/reveal.js@4.6.1/dist/reveal.css`
- `https://cdn.jsdelivr.net/npm/reveal.js@4.6.1/dist/theme/white.css`
- `https://cdn.jsdelivr.net/npm/reveal.js@4.6.1/dist/reveal.js`

因此**首次打开需要互联网**。离线环境下的替代方案：

1. 打开 `index.html` 后按 <kbd>F12</kbd> → Network 面板确认 CDN 请求失败；此时页面仍能显示正文与图片，但翻页/进度条等交互会失效。
2. 离线可用做法：把 reveal.js 4.6.1 的 `dist/reveal.css`、`dist/theme/white.css`、`dist/reveal.js` 与 `plugin/` 下载到本地，在 `slides.py` 中把 `CDN` 常量改为本地相对路径（例如 `../vendor/reveal.js`），再重新生成。
3. 无 reveal.js 时的降级阅读：直接用浏览器打开生成的 `index.html`，各 `<section>` 顺序即幻灯片顺序；或使用任何支持 Markdown 的阅读器查看 `slides.md`。

本目录内已内联的 CSS/JS 只包含**自定义样式**（字体、表格、代码块、页脚等），
reveal.js 运行时本身仍来自 CDN。

## 图片

`slides.md` 中的图片按 `figures/figN_*.png` 引用，生成器会：

- 依次尝试 `仓库根目录/<path>`、`slides.md 所在目录/<path>`、`index.html 所在目录/<path>`；
- 找不到时输出占位文本「［图示缺失：说明（路径）］」，**不会**让整页构建失败；
- 生成的 `<img src>` 为相对于 `paper/slides/` 的仓库相对路径（如 `../../figures/fig1_ladder_structure.png`）。

## 页面清单（当前 14 页）

1. 标题与一句话结论
2. 问题：市场隐含信息能否给生态系统服务定价？（缺「政策合约」一环）
3. 数据与链条：Polymarket 阶梯 → 校准 → 价值（图 1）
4. 第一期结论一：市场移动中心情景（+51%），几乎不贡献风险溢价（CE/RN = 0.997，99.2% 方差来自影子价格）
5. 第一期结论二：可校准性（0.296 / 0.662 / 25-of-30）与可信度边界（只能排除 >20pp 量级失准）（图 2）
6. 第二期问题：把外部影子价格 π 变成 π(scenario)
7. 第二期否定证据：平台能源腿不达准入（R1–R7 审计）
8. 第二期做法：EIA RCLC1 三分位情景 → NGFS/ICAP 政策档位（A12 价格年份换算 1.4380）→ E[π] = 120.78 USD/tCO₂（图 3）
9. 第二期结果：价值水平 ×4.03，市场/无市场 1.5064 不变，双通道（图 4）
10. 第三期问题：预承诺「市场信念份额 >5% 则改写」到底意味着什么？（图 5）
11. 第三期结果：结构性上限 ≈0.04%，σ* = 0.385 °C，f* = 0.015（π 离散压窄约 66 倍）
12. 局限与不可回答项
13. 可复现：`python -m course_eco_service.reproduce`
14. 讨论问题

## 已知限制

- `---` 是唯一的分页符；代码块内的 `---` 不会被误切分。
- 备注块 `>` 必须位于每页末尾，按行收集后渲染为 reveal.js 的 `<aside class="notes">`。
- 嵌套列表按**缩进宽度**（制表符按 4 空格展开）构造层级，缩进不一致会产生非预期层级。
- 表格仅支持 Markdown 的管道表（`| a | b |`），不支持行内 `|` 与合并单元格。
- 不支持 LaTeX 公式渲染（`$...$` 原样输出为文本）。
- `<!-- layout: ... -->` 提示会被读取为该页的 `layout` 属性，但当前模板只使用默认版式。
