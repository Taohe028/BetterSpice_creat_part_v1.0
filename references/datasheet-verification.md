# PDF / 数据手册回退核对（仅 eeworld 不足时）

> **v1.1+ 默认不下载 PDF、不逐页渲染。** 先在 `https://datasheet.eeworld.com.cn/` 查「规格参数」网页（见 `eeworld-lookup.md`）。若确实用了本文件的 PDF 回退，spec/source 里标 `source.level:"pdf"`，并记文件名/页；`fastpath.py build` 会写进 provenance。本文件只在以下情况用：
> - eeworld 查不到准确型号或缺必填字段；
> - 网页与用户给的手册/另一来源关键值冲突；
> - 用户明确要求“严谨复核/逐页看 PDF”。
>
> 快线回退也应**≤35–45 秒**：只取需要的表/行，不翻完整本手册。只有用户明确要求慢线全套核对时才逐页渲染。

## 工具

- Python：`C:\Users\admin\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`
  （`pymupdf`、`PIL` 在工作区 `pylibs\`：设 `PYTHONPATH=C:\Users\admin\Desktop\工作区\pylibs`）。
- 图片用 `read_image` 看；PDF 用 PyMuPDF。Python 打印中文/`−` 若 GBK 报错，设 `PYTHONIOENCODING=utf-8`，或写 UTF-8 文件再 read。
- 回退下载的 PDF 留在 `<工作区>\datasheets\<原名>.pdf`，供复核引用；**默认不要下载**。

## 回退读法（只做必要页）

```python
import pymupdf
doc = pymupdf.open(pdf)
print(doc.page_count)
for n in needed_pages:              # 先定位型号所在页；不要无脑全本
    pg = doc[n-1]
    print("===== PAGE", n, "=====")
    print(pg.get_text())             # 扫描件可能空
    for t in pg.find_tables().tables:
        for row in t.extract(): print(row)
    pg.get_pixmap(dpi=180).save(fr"...\_p{n}.png")   # 用 read_image 看表格/脚注
```

- 扫描 PDF 的 `get_text()` 为空是正常：直接渲染目标页 PNG 用 `read_image` 看（不要以为没数据）。
- 图小：`PIL.Image.crop()` + `resize()` 后看，或提高 dpi 到 200–250；只裁目标表格/引脚图。
- 每个值记录：**页码 + 表名/行名 + 原值 + 条件**；eeworld 来源则记 URL+行名，不能编页码。
- 若 PDF 与 eeworld：以你选定的主源为准；若关键值冲突，**报告差异**，别静默混用。安全相关/不确定时问用户。

## 血泪教训（回退时仍适用）

1. **表格文字顺序不可信**：PyMuPDF 按列抽可能错位/合并；以渲染图上的行列为准，文字只搜关键词。
2. **曲线只在图上**：例如共模电感的 CM/DM 阻抗曲线（0.01–1000 MHz）。eeworld 表没有而字段必需时再回退看图；读到值标「**图读，典型，近似**」，记页码、曲线名、读数，不要写成手册表值。
3. **版本/来源打架**：旧网页、旧 PDF、新 PDF 可能不同（例：JFC2410 旧 18 mΩ/67.245 A²s vs 新 11.0 mΩ/75.245 A²s）。记录来源版本与差异；不要把旧网页摘要当手册值而不标注。
4. **列位别串**：`Max`→`max`、`Typ`→`typ`、`Min`→`min`；`@25°C`、`1kHz/0.3V`、`mΩ Max` 是判断条件的一部分。
5. **单位**：mΩ↔Ω、pF↔F、mH↔H、mV↔V、A²s 原样 `A2s`。写 bspart 用 SI 单位。
6. **相邻行**：同系列 1918-103/-153/-203/-303，或 JFC0603-1500FS/1800FS，差一行数值全变；认准准确 MPN。
7. **空项**：PDF 没有的字段同样留空并在交付列出「手册无 + 模型默认值 + 影响」；不能从相邻型号或经验补。

## 图读法（仅当必需，例：阻抗曲线）

1. 渲染该页 → crop 曲线（含坐标轴刻度）→ 放大。
2. 标定坐标：横轴 log f：`0.01…1000 MHz`；纵轴 log Z：`0.1…10000 Ω`。
   `x = x0 + (log10 f − log10 f0)/decade · px_per_decade`，y 同理。
3. 例（PDSQAT1918-103M**，p.8 图）：100 MHz 处 CM 曲线约 230 Ω（±10–20%）。
4. 写进 `z100.typ`，note 写「Read from typical CM impedance curve (p.8), ~230 Ω at 100 MHz, graph reading, approximate」。
5. 可 Pillow/numpy 找曲线像素插值；最终仍标「图读」。

## 按向导字段逐项抄（不漏 + 不编）

对选定 kind（`wizard-fields.md`）逐个问：
- 来源哪里给？哪列（min/typ/max）？单位？条件/脚注？
- 来源没给 → 「eeworld 页面无 / 手册无」；是否必填？模型默认值？影响？
- 推导（如 MOV `alpha`、保险丝 `itrip`、继电器 75% pickup）→ 写公式、代入数、结果，标「推导」。

## “来源有但向导没栏位”

记交付/备查即可，别硬塞未知 key（`parts validate` 会挑）：
- CMC：精度、耐压、绝缘电阻、测试频率、尺寸
- 保险丝：标称电压降、Pre-arcing 100%/200%、认证、浪涌
- 继电器：最大连续线圈电压（如 130%）、线圈电流、额定负载的电压分档、安规认证、外形尺寸
- MOV：V_DC、浪涌电流、额定功率、漏电流、浪涌寿命
