# 汇报配图素材

本目录存放汇报（`paper/presentation.md`、`paper/slides/slides.qmd`）使用的封面截图与自制示意图。

## B 站视频封面

| 文件 | 视频 | UP 主 | 链接 |
|---|---|---|---|
| `polymarket_predict_future_cover.jpg` | 《预测未来，还是操纵未来？Polymarket的崛起之路与争议》（约 36 分钟） | 硅谷101 | https://www.bilibili.com/video/BV142HkzqEDY/ |
| `gambling_benefit_cover.jpg` | 《博彩对我们这个世界真的有益吗？》（约 12 分钟，素材选自 Rational Animations） | Kerry哲学 | https://www.bilibili.com/video/BV1ZBaG62ErN/ |

封面图取自 B 站官方视频封面接口，按 BV 号获取，版权归对应 UP 主 / 素材原作者所有；课堂展示请注明出处。

- 视频 1 用于「预测市场与 Polymarket 科普」：它讲的「反身性——预测会不会反过来改变现实」与论文 §5.3 的「两本账」联动。
- 视频 2 用于讨论环节：封面文案「未来可以被交易吗？」可直接当讨论页标题。

## 自制示意图（SVG，无外部依赖）

| 文件 | 用途 |
|---|---|
| `prediction-value-flow.svg` | 四步链条：价格=概率 → 通约+校准 → 情景权重 → 价值区间；强调量纲边界与方差来源（第 5 页在用） |
| `meme-thermometer-wtp.svg` | 「拿体温计当工资条」：价格 ≠ 支付意愿（现已并入第 3 页文字，图未用） |
| `meme-information-agent.svg` | 「市场是情报员，不是精算师」：三层用途总结（现未用） |
| `meme-three-gates.svg` | 「三闸门 / 有信息 ≠ 可货币化」：接口地图与终止条件（现已并入第 7 页表格，图未用） |

这些 SVG 为本汇报自制，可自由修改，可直接被 `slides.qmd` 的 `![](path)` 语法引用。

## 照片与表情包（JPG）

| 文件 | 用途 |
|---|---|
| `meme-circular-reasoning.jpg` | 第 8 页「创新点 4」，漫画 The Coldest Winter 讲循环论证——反身性一旦自证，观测就失去独立信息 |
| `meme-honest-money.jpg` | 第 2 页，与 Polymarket 视频封面并排：老老实实做条件价值法很枯燥，「让市场给生态定价」听着刺激但走不通 |
| `buffett.jpg` | 第 10 页「讨论：市场数据对估值有什么用」，配「潮水退去才知道谁在裸泳」 |

第 2 页的两张图在 `paper/slides/assets/pair-cover-and-meme.jpg` 里被拼成一张横图（高度对齐、中间留白），
因为 pandoc 的 pptx 一页只放得下一个图片框。生成命令见 `paper/slides/README.md`。
