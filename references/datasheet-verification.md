# 数据手册核对（BetterSPICE 元件用）

这一步决定元件数值对不对：**文字抽取 + 逐页渲染看图 + 表格核对**，三者缺一不可。

## 工具

- Python：`C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`
  （`pymupdf`、`PIL` 放在工作区 `pylibs\` → 设 `PYTHONPATH=C:\Users\admin\Desktop\工作区\pylibs`；或任何带 PyMuPDF 的 Python）
- 图片用 `read_image` 看；PDF 用 PyMuPDF。
- 手册要**留在** `<工作区>\datasheets\<原名>.pdf`（复核/交付引用用）。

## 三步读法

```python
import pymupdf
doc = pymupdf.open(pdf)
print(doc.page_count)
for i, pg in enumerate(doc):
    print("===== PAGE", i+1, "=====")
    print(pg.get_text())            # 1) 文字
    for t in pg.find_tables().tables:   # 2) 表格（若 PyMuPDF 支持）
        for row in t.extract(): print(row)
    pix = pg.get_pixmap(dpi=170)    # 3) 渲染 → 用 read_image 看
    pix.save(rf"...\_p{i+1}.png")
```

- 图小看不清：`PIL.Image.crop()` + `resize()` 后 `read_image` 再看（或提高 dpi 200~250）。
- 中文 console 可能 `UnicodeEncodeError` → 把结果写 UTF-8 文件再 `read`，别直接 print。

## 血泪教训（这几条都真踩过）

1. **表格文字顺序不可信**：PyMuPDF 按列抽出，行会错位/合并（例：`JFC2 | 410-0050FS` 被拆两列；列值只剩奇偶行）。**以渲染图上的表格为准**，文字只当搜关键字用。
2. **曲线图只在图上**：PDSQAT-series 第 8 页每型号下方有「共模CM / 差模DM」阻抗曲线（0.01–1000 MHz）。只看 `get_text()` 会以为“手册没有阻抗数据”。**翻每一页的图**；可见文字里出现「阻抗/Impedance/曲线/Curve」的没有不代表图里没有。
3. **版本/来源打架**：官网旧网页表 6 A 写 18 mΩ / 67.245 A²s；而官方 PDF（06/16/25、01/17/22）都是 **11.0 mΩ / 75.245 A²s** → 以**最新官方 PDF** 为准，并报告差异。别用电商/旧网页摘要当手册值。
4. **列位别串**：`Max` 放 `max`、`Typ` 放 `typ`、`Min` 放 `min`；「N1/N2」「@25°C」「1KHZ/0.3V」「mΩ Max」这些表头/条件是判断依据的一部分。
5. **单位**：`mΩ↔Ω`、`pF↔F`、`mH↔H`；`A²s` 是 I²t。写 bspart 用 SI 单位（Ω、F、H）。
6. **相邻行**：同系列 1918-103/-153/-203/-303 一行之差数值全变（50/60/75/95 mΩ 等）。认准 MPN 行，不要看串。
7. **只有图上才有的数**要标「图读，典型，近似」；记下页码、曲线名（CM/DM）、读数。

## 图读法（阻抗曲线）

1. 渲染要读的那张图所在页 → crop 出曲线（含坐标轴刻度）→ 放大看。
2. 标定坐标：横轴 log f：刻度 `0.01…1000 MHz` 对应像素 x；纵轴 log Z：`0.1…10000 Ω` 对应像素 y。`x = x0 + (log10 f − log10 f0)/decade · px_per_decade`，y 同理。
3. 例（PDSQAT1918-103M**，第 8 页图）：在 100 MHz 处，CM（深蓝）曲线 y 落在 100 与 1000 之间约 0.37 dec → **≈230 Ω**；属典型曲线读值，允许 ±10~20%。
4. 读到的值写进 `z100.typ`，并在 `note` 里写「Read from typical CM impedance curve (p.8), ~230 Ω at 100 MHz, graph reading, approximate」。
5. 可以用 Pillow/numpy 找曲线像素、按刻度插值来减少目测误差（先要定位刻度位置）；最后仍标「图读」。

## 按向导字段逐项抄（不漏 + 不编）

对选定的 kind（`references/wizard-fields.md`），逐个字段问：

- 手册哪里给这个值？哪一列（min/typ/max）？什么单位？有没有脚注/测试条件？
- 手册没给 → 记录「手册无」；是否必填？模型默认是什么？影响什么？
- 由别的值推导（如 MOV `alpha`、保险丝 `itrip`）→ 写推导式、代入数与结果，标「推导」。

## 常见的“手册有但向导没栏位”

记在交付/备查里即可（不要硬塞未知 key，`parts validate` 会挑）：
- CMC：精度 (mH min)、耐压 HI-POT、绝缘电阻 IR、测试频率、MPQ、尺寸
- 保险丝：Pre-arcing 100%/200% 判据（用来推 itrip）、认证、浪涌
- MOV：V_DC、耐浪涌电流、额定功率、漏电流、浪涌寿命
