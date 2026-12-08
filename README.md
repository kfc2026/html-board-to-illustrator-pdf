# HTML 画板 → Illustrator 可编辑 PDF

把多页 HTML 包装或提案画板导出成 Illustrator 能打开、文字仍是活字的 PDF。

这是一个 [Cursor Agent Skill](https://cursor.com/docs/skills)。代理在用户要把 HTML 效果图转成可编辑 PDF，或遇到文字拆成单字母、文字错位、软蒙版形状丢失时读取 `SKILL.md`。

## 安装

```bash
git clone https://github.com/kfc2026/html-board-to-illustrator-pdf.git \
  ~/.cursor/skills/html-board-to-illustrator-pdf
```

## 依赖

- Google Chrome（无头打印）
- Python 3，以及 `pymupdf`、`fonttools`
- 一种可嵌入的 TrueType 中文字体。本机验证过的是微软雅黑（`MicrosoftYaHei`）
- 需要在 Illustrator 里核对形状时：Adobe Illustrator 2025

## 拼词

Chrome 会把 `letter-spacing` 打成一个字母一条指令。拼回去：

```bash
python3 scripts/join_glyph_runs.py in.pdf out.pdf
```

字符原点移动超过 0.4 pt 时脚本失败退出，避免把后半句拉回行首。

## 许可证

[MIT](LICENSE)
