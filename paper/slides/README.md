# 演示文稿（Quarto → pptx）

内容源只有一份：`slides.qmd`。用 Quarto 的原生 pptx 输出渲染，**不要手工改 `slides.pptx`**。

```powershell
.\.venv\Scripts\python.exe paper\slides\build.py      # 渲染 + 版面整理
```

一条命令做两件事：`quarto render slides.qmd --to pptx`，然后按 10×5.625 英寸的画布把过宽的图从右栏挪到整幅一行
（`--no-render` 可只重跑第二遍）。

## 文件

| 文件 | 说明 |
| --- | --- |
| `slides.qmd` | 内容源（手工维护）。`##` 二级标题即一页，`::: {.notes}` 是讲者备注。 |
| `slides.pptx` | 生成物：16 页，16:9（10 × 5.625 in）。 |
| `build.py` | 渲染 + 版面整理。 |
| `theme/reference.pptx` | 版式模板（由 `theme/build_reference.py` 生成，勿手改）。 |
| `theme/build_reference.py` | 从 pandoc 默认模板重建 `reference.pptx` 并打补丁，见下节。 |
| `assets/pair-cover-and-meme.jpg` | 「两位主角」页的并排图（视频封面 + 表情包，由 PIL 拼成一张）。 |

## 并排图怎么来的

pandoc 一页只放一个图片框，两张图要并排必须先拼成一张（高度对齐、中间留 28 px 白隙）：

```powershell
.\.venv\Scripts\python.exe -c "from PIL import Image; from pathlib import Path; h=560; gap=28; ps=['figures/reference/polymarket_predict_future_cover.jpg','figures/reference/meme-honest-money.jpg']; ims=[Image.open(p).convert('RGB') for p in ps]; ims=[i.resize((round(i.width*h/i.height), h), Image.LANCZOS) for i in ims]; c=Image.new('RGB',(sum(i.width for i in ims)+gap, h),'white'); x=0
for i in ims: c.paste(i,(x,0)); x+=i.width+gap
c.save('paper/slides/assets/pair-cover-and-meme.jpg', quality=90)"
```

## 模板改了什么（`theme/build_reference.py`）

pandoc 的 pptx writer **直接照抄参考模板里版式的占位符坐标**，所以版式只能改模板，不能改 qmd。脚本改的是：

| 位置 | 改动 | 原因 |
| --- | --- | --- |
| `theme1.xml` | 中文（Hans）宋体 → 微软雅黑，西文 → Segoe UI | 默认模板的中文是宋体，投影上一股论文味 |
| `slideMaster1.xml` | 标题 26 pt 加粗、墨蓝 `#1B3A57`、左对齐；正文 20 pt、段前 12%、行距 108% | 统一字号与颜色 |
| `slideLayout1`（封面） | 标题 1.5"、副标题 3.0"、日期行 4.5"，标题居中 | 默认标题偏上、日期行缩在角落 |
| `slideLayout2`（纯文字） | 标题整幅 9"×0.85"，正文整幅 8.9"×4.2" | — |
| `slideLayout8`（图文两栏） | 标题整幅；文字栏 4.35"，图栏 4.47"；**正文字号 16 pt + 项目符号** | 占位符自带 `sz="1050"`（10.5 pt），带图的页文字一直小两号 |
| 同上 | 标题占位符宽度由 3.29" 改为 8.9" | 默认只有左栏宽，长标题在 13 字处折行 |

**为什么还有 `build.py`**：pandoc 只有固定几套版式，一页里既有文字又有图时永远选「Two Content」——文字在左、图在右 4.47"。
竖图、16:9 照片没问题，但图 1 是 2.7:1、流程图是 4.4:1，缩到 4.47" 宽后标签就看不清了。
所以宽高比大于 2.3 的图，由 `build.py` 挪到文字下方整幅一行（文字按字数估高，图按剩余高度等比缩放并水平居中）。
其余页面一律不动。

## 页面清单（16 页）

| # | 页面 | 版式 |
|---|---|---|
| 1 | 封面 | 居中标题 + 副标题 + 汇报信息 |
| 2 | 先认识两位主角：预测市场 & Polymarket | 文字在上、并排图在下 |
| 3 | 问题：市场隐含信息能给生态系统服务定价吗？ | 纯文字五条 |
| 4 | 数据：一条互斥完备的温度阶梯 | 文字在上、图 1 在下 |
| 5 | 结算：谁说了算，答案什么时候公布 | 纯文字四条 |
| 6 | 对照：市场跟谁比，比的到底是什么 | 标题 + 四臂表（正文只在备注里） |
| 7 | 结果一：市场在档位上押得准，但只排除大错 | 文字左、图 2 右 |
| 8 | 结果二：市场移动了中心情景，不贡献风险溢价 | 纯文字五条 |
| 9 | 创新点 1：通约协议 | 文字在上、流程图在下 |
| 10 | 创新点 2：带实测噪声下限的功效表 | 纯文字四条 |
| 11 | 创新点 3：接口地图与终止条件 | 标题 + 族表（正文只在备注里） |
| 12 | 创新点 4：两本账与反身性生态系统服务 | 文字左、循环论证表情包右 |
| 13 | 讨论：市场数据对估值有什么用？ | 文字左、巴菲特照片右 |
| 14 | 局限与不可回答项 | 纯文字五条 |
| 15 | 下一步：把通约协议搬到 Metaculus | 纯文字五条（含四条子项） |
| 16 | 讨论：五个欢迎拍砖的问题 | 文字左、Kerry 封面右 |

讲稿 `paper/presentation.md` 第三节按同一页码逐页对应。

**带表格的页只能有「标题 + 表格 + `::: {.notes}`」**：pandoc 的 pptx writer 遇到「段落 + 表格」会把表格单独拆成一页，于是出现重复表格或后续段落溢出到无标题页。解读文字一律写进备注。

## 讲者备注

`::: {.notes}` 块会写进 pptx 的备注页（放映时「演讲者视图」可见），不进正文。改备注只需改 qmd 后重跑。

## 已知限制

- **版式由模板决定，qmd 里调不了**：想改栏宽/字号只能改 `theme/build_reference.py` 再重跑，别在 pptx 里手调——下次渲染会覆盖。
- 文字高度是按字数估的（`build.py` 里 `CHAR_W` / `LINE`），宽度或字号一改就要同步这两个常数；改完务必看一眼第 2/4/9 页有没有压到图。
- 两栏页正文 16 pt、纯文字页 20 pt：这是刻意的取舍（窄栏容不下 20 pt），不是笔误。
- pandoc 不支持 LaTeX 公式；公式写成纯文本，如 `Δ = [V(e) − V(s)] + R(e)`。
- 一页的正文超过约 420 个字就接近溢出，宁可拆页或删句——幻灯片不是论文。
