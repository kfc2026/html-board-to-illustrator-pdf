---
name: html-board-to-illustrator-pdf
description: >-
  把多页 HTML 包装/提案画板导出成 Illustrator 能打开、文字仍是活字的 PDF。
  在用户要把 HTML 提案、包装效果图转成可编辑 PDF，或遇到文字拆成单字母、
  文字错位、软蒙版形状丢失、Chrome 导出 Type3 字体时使用。
---

# HTML 画板 → Illustrator 可编辑 PDF

用 Chrome 无头打印得到带活字的 PDF，再用 PyMuPDF 把单字拼回词。不要把整份多页 PDF 丢进 Illustrator 再另存。一页画板一个 PDF。

本机已验证：Chrome headless、PyMuPDF、Adobe Illustrator 2025。改 `.ai` 稿时另读 `illustrator-design`。

## 流程

1. 给打印用的 HTML 副本加 `@media print`（不要改用户正在看的那份，除非他们要的就是改稿）。
2. 所有文字强制成一种可嵌入的 TrueType（见问题 1）。`font-synthesis: none`。
3. Chrome `--print-to-pdf`。先用一行字的小 HTML 确认字体是 Type0，再导整份。
4. 跑 [scripts/join_glyph_runs.py](scripts/join_glyph_runs.py)。脚本会对照字符坐标，偏移超过 0.4 pt 就失败退出。
5. 只有「形状是软蒙版、Illustrator 打开后变成色块」的对象才改成剪贴路径（问题 4）。改完必须在 Illustrator 里导出 PNG 看形状还在不在。
6. 按画板拆成单独 PDF。用 Illustrator 打开其中一页，确认一个词是一个文字框。

打印要点：

- 被 `hidden` 的分页要在打印前全部显示。
- 画板若被 JS 用 `transform: scale()` 缩小，打印样式里写 `transform: none !important`，并用画板自身的宽高，不要用缩小后的视口。
- `@page { margin: 0 }`，并加 `print-color-adjust: exact`。
- 一个画板一页。页数和画板数对不上就先改分页，不要开始拼字。

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new --disable-gpu --no-pdf-header-footer \
  --allow-file-access-from-files \
  --virtual-time-budget=20000 \
  --print-to-pdf=/tmp/boards.pdf \
  "file:///tmp/boards_print.html"
```

## 问题 1：中文和网页字体变成 Type3，Illustrator 不能改字

Chrome 打印时，这些字体经常变成 Type3（`Unnamed-T3`）：CFF/OTF（思源黑体 OTF 即使 `fsType` 允许嵌入也是）、`fsType` 为 4 的系统字体（苹方）、以及 CSS 3D 变换里的部分字。Type3 在 Illustrator 里不是活字。

做法：选本机已有的 **TrueType（glyf）**，`OS/2` 的 `fsType` 为 0 或 8。用 `@font-face` 指向该文件，打印样式里对所有元素 `font-family` 加 `!important`。用户接受换字体时，不要坚持原稿的 Geist / 苹方。

先印这一页再看字体，不要直接印整本：

```html
<style>
@font-face { font-family: "EditFont"; src: url("file:///…/WeiRuanYaHei-1.ttf") format("truetype"); font-weight: 100 900; }
body { font-family: "EditFont", sans-serif; font-synthesis: none; font-size: 28px; }
</style>
<p>包装风格提案 KIWI LIME</p>
```

合格结果是 Type0，字名能对上本机字体：

```text
(4, 'ttf', 'Type0', 'AAAAAA+MicrosoftYaHei', 'F4', 'Identity-H')
```

本机实例：`~/Library/Fonts/WeiRuanYaHei-1.ttf`，PostScript 名 `MicrosoftYaHei`。整本提案强制用它之后，11024 个字符都是这一种字体，Illustrator 里 `textFont.name` 为 `MicrosoftYaHei`。

## 问题 2：`letter-spacing` 让一个词变成一个字母一个文字框

Chrome 把带字距的词打成每个字形一条指令，Illustrator 就拆成独立字母。`KIWI LIME` 会变成 8 个框。

原稿（字距 `.32em`，字号 8.5）：

```text
<0031> Tj
8.1154938 0 Td
<002F> Tj
5.2185211 0 Td
<003D> Tj
```

`0031` 是 K，`002F` 是 I，`003D` 是 W。`Td` 的 tx 是「这一笔到下一笔原点」的距离，等于字宽加上字距，不是字距本身。K 的字宽约 5.40，字距 2.72，所以 tx 是 8.12。

做法：同一行里、中间只有水平 `Td` 的单字 `Tj` 收成一条 `TJ`。字宽用嵌入字体的 `hmtx`（除以 `unitsPerEm` 再乘 1000），不要用 PDF `/W`，它经常只列了一部分 CID。

```text
调整量 = 字宽千分 - tx * 1000 / 字号
```

负数表示拉开。上面三个字收成：

```text
[<0031> -320.00 <002F> -320.00 <003D>] TJ
```

`-320` 就是 `0.32em`。Illustrator 里这是一个文字框，`contents` 为 `KIWI LIME`（长度 9，含空格）。

只合并「间隙里没有别的操作符」的单字。`/Span … BDC` 这类标记内容会把词从中切开，不要跨过去硬拼。

用脚本，不要手写第二遍：

```bash
python3 ~/.cursor/skills/html-board-to-illustrator-pdf/scripts/join_glyph_runs.py \
  in.pdf out.pdf
```

## 问题 3：拼词之后，后半句跳回行首并叠到前半句上

`Td` 相对的是**行矩阵**，不是当前字形右边。`Tj` / `TJ` 只移动文字矩阵，不移动行矩阵。拼成 `TJ` 之后，原来跟在词后面的 `4.8286285 0 Td` 会从这一行的开头量起。

实例：`5% NICOTINE  ·  50K PUFFS` 前半句坐标不变，后半句 `·  50K PUFFS` 整段向左移了 38.75 pt，叠进 `5%`。页面上字体看起来是错位，不是缺字。

做法：`TJ` 后面立刻写一条同步行矩阵的 `Td`，tx 等于这一词里各字间距之和（最后那个字的原点相对第一个字）。原来那条 `Td` 留在它后面，不要删。

```text
[<001B> -140.00 <000B> … <002B>] TJ
48.2100 0 Td
4.8286285 0 Td
<0003> Tj
```

最后那个单字如果正则把后面的 `Td` 也吃进去了，替换范围必须停在 `Tj`，把这条 `Td` 留在流里。那条 `Td` 是去下一个词的定位，不是字距。

验收：拼词前后用 PyMuPDF 逐字比 `origin`。同一页字符数相同、字符顺序相同、每个字位移不超过 0.4 pt 才算过。Dojo 提案 16 页在补上这条同步 `Td` 之后，偏移列表为空。

## 问题 4：软蒙版形状在 Illustrator 里变成色块

产品剪影如果是 `ExtGState` 的 `/SMask`（常见还带 `/TR` 传输函数），MuPDF 和 Chrome 能看见瓶形，Illustrator 会丢掉蒙版，只留下蒙版下面的白色四边形。

Data Slice 的瓶形就是这样。蒙版画的是透视后的白面：

```text
/G1028 gs
/X1024 Do
```

`/G1028` 含 `/SMask`。打开后顶上那一块变成纯白矩形，瓶肩和瓶底的弧没有了。

做法：只处理「被蒙版裁成剪影、里面没有文字」的 Form。把该 Form 单独画到透明页上，按 alpha ≥ 128 描外轮廓，收成剪贴路径，再用采样到的实色填充。不要留着 SMask。

```text
q
12.00 1180.00 m
40.00 1240.00 l
…
h
W n
1 1 1 rg
0 0 313 1250 re
f
Q
```

不要对所有「硬边蒙版」一刀切。Script Supergraphic 的字形也走蒙版，按同样规则替换后，货架上的 Dojo 笔画变成灰绿色方块，该页像素差约 16%。Line Drawing 也会被削掉。只改用户指出丢失形状的那一页上的剪影 Form，改完用 Illustrator 导出 PNG 看瓶形还在不在。MuPDF 渲染通过不够，蒙版在 MuPDF 里本来就是好的。

```javascript
var opt = new ExportOptionsPNG24();
opt.artBoardClipping = true;
opt.horizontalScale = 22;
opt.verticalScale = 22;
doc.exportFile(new File("/tmp/check.png"), ExportType.PNG24, opt);
```

## 不要做的事

- 不要为了去掉光晕去改产品图。光晕是单独的模糊色块（例如 `background:#AFFF00;filter:blur(32px)`），删那些空 `div`。
- 不要用 Illustrator 把 16 页合并成一个文件。`PDFOpenOptions` 在 2025 里没有构造函数；关掉对话框的 `app.open` 只打开第 1 页；页面多了会报 `CoOA`。Chrome 的 PDF 本身就能一页页打开。
- 脚本走 Illustrator 2025 的应用路径，见 `illustrator-design`。不要 `tell application "Adobe Illustrator 2025"`。
