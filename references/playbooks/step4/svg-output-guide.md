# SVG 输出指南 — PPT Agent v5 原生 PPTX

> 当 RENDER_MODE=svg 时，PageAgent 在生成 HTML 的同时需要生成一份 SVG 文件。
> SVG 将经由 native_renderer.py 转换为原生 DrawingML PPTX（可编辑形状，非图片）。

---

## 核心原则

SVG 不是 HTML 的等价物。HTML 用 CSS 布局，SVG 用坐标定位。

| HTML 概念 | SVG 等价 |
|-----------|---------|
| `<div>` 容器 | `<g>` 分组 |
| CSS flex/grid | 手动计算 x/y 坐标 |
| CSS `var(--color)` | `fill="颜色值"` / `stroke="颜色值"` |
| CSS `border-radius` | `<rect rx="...">` |
| `font-family` CSS | `font-family="..."` 属性 |
| `font-size` CSS | `font-size="..."` 属性 |
| CSS background-image | `<image>` 或 `<rect fill>` |
| CSS gradient | `<defs><linearGradient>` |
| box-shadow | `<filter><feDropShadow>` |

---

## 画布规范

```
viewBox="0 0 1280 720"
width="1280"
height="720"
```

所有坐标基于 1280x720 像素画布。不要用百分比、不要用 CSS。

---

## 支持的元素（ppt-master 转换器支持列表）

| SVG 元素 | 用途 | PPTX 映射 |
|----------|------|-----------|
| `<rect>` | 矩形背景、卡片、按钮 | AUTO_SHAPE (矩形) |
| `<rect rx="...">` | 圆角矩形卡片 | AUTO_SHAPE (圆角矩形 → Path) |
| `<circle>` | 圆形装饰、图标 | ELLIPSE |
| `<ellipse>` | 椭圆装饰 | ELLIPSE |
| `<line>` | 分隔线、装饰线 | FREEFORM (线) |
| `<path>` | 任意形状、箭头、图标 | FREEFORM (路径) |
| `<polygon>` | 多边形 | FREEFORM |
| `<polyline>` | 折线 | FREEFORM |
| `<text>` | 标题、正文、标签 | TEXT_BOX |
| `<image>` | 图片 | PICTURE |
| `<g>` | 元素分组 | GROUP |

---

## 颜色

从 `style.json` 的 `css_variables` 中取色，直接填入 SVG 属性。

```json
// style.json 示例
"css_variables": {
  "bg_primary": "#0B1120",
  "bg_secondary": "#0F172A",
  "card_bg_from": "#1E293B",
  "card_bg_to": "#0F172A",
  "text_primary": "#FFFFFF",
  "text_secondary": "rgba(255,255,255,0.7)",
  "accent_1": "#22D3EE",
  "accent_2": "#3B82F6"
}
```

SVG 中颜色规则：
- **纯色 hex**（如 `#FFFFFF`）：直接使用
- **rgba**（如 `rgba(255,255,255,0.7)`）：转为 `fill="#FFFFFF" fill-opacity="0.7"`
- **渐变色**：在 `<defs>` 中定义 `<linearGradient>`，用 `fill="url(#grad-id)"` 引用

---

## 渐变定义

```svg
<defs>
  <linearGradient id="bg-grad" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0%" stop-color="#0B1120"/>
    <stop offset="100%" stop-color="#0F172A"/>
  </linearGradient>
  <linearGradient id="accent-grad" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#22D3EE"/>
    <stop offset="100%" stop-color="#3B82F6"/>
  </linearGradient>
</defs>
```

ppt-master 自动将 `linearGradient` 和 `radialGradient` 转换为原生 OOXML 渐变。

---

## 文本

**重要约束**：SVG `<text>` 不支持自动换行、不支持 flex 布局、不支持 CSS 盒模型。每行文字需要手动计算位置。

```svg
<!-- 单行标题 -->
<text x="640" y="280" font-family="PingFang SC, system-ui, sans-serif"
      font-size="48" font-weight="bold" fill="#FFFFFF"
      text-anchor="middle">标题文字</text>

<!-- 居中对齐的副标题 -->
<text x="640" y="340" font-family="PingFang SC, system-ui, sans-serif"
      font-size="24" fill="rgba(255,255,255,0.7)"
      text-anchor="middle">副标题描述文字</text>

<!-- 左对齐的正文 -->
<text x="60" y="200" font-family="PingFang SC, system-ui, sans-serif"
      font-size="18" fill="#FFFFFF">正文第一行</text>
<text x="60" y="228" font-family="PingFang SC, system-ui, sans-serif"
      font-size="18" fill="#FFFFFF">正文第二行</text>
```

**禁止使用** `<tspan>` 进行多行排版（x/y 偏移的 tspan 会被转换器展平，但可能产生意外的文本断行）。每行文字用独立的 `<text>` 元素。

---

## 图片

```svg
<!-- data URI 图片 -->
<image href="data:image/png;base64,iVBOR..." x="100" y="200" width="400" height="300"/>

<!-- 本地文件路径（仅 P4 有权限访问的路径） -->
<image href="{{IMAGES_DIR}}/photo.png" x="100" y="200" width="400" height="300"/>
```

---

## 分组与动画

使用 `<g id="...">` 对语义分组。顶层分组用于多元素组合动画：

```svg
<!-- 封面标题组（整体动画） -->
<g id="p01-title">
  <text x="640" y="280" ...>主标题</text>
  <text x="640" y="340" ...>副标题</text>
</g>

<!-- 统计卡片组 -->
<g id="p01-stats">
  <rect x="100" y="420" width="250" height="100" rx="12" .../>
  <text x="225" y="460" ...>14.3k</text>
</g>
```

`id` 含义：`p{页码}-{语义名}`。转换器会识别非 chrome 的 `<g id>` 作为动画锚点。

**Chrome 元素**（不参与动画，背景/装饰等）：
```svg
<g id="background">
  <rect width="1280" height="720" fill="..."/>
</g>
```

---

## 风格映射速查

| style.json 字段 | SVG 用法 |
|----------------|---------|
| `css_variables.bg_primary` | 主背景 `<rect fill="...">` |
| `css_variables.bg_secondary` | 次要区域背景 |
| `css_variables.card_bg_from` + `card_bg_to` | 卡片渐变背景 |
| `css_variables.card_border` | 卡片描边 `stroke="..."` |
| `css_variables.text_primary` | 主要文字 `fill="..."` |
| `css_variables.text_secondary` | 次要文字 `fill="..." fill-opacity="..."` |
| `css_variables.accent_1..4` | 强调色、图标、标注线 |
| `css_variables.card_radius` | 卡片圆角 `<rect rx="...">` |
| `font_family` | `font-family="..."` |

---

## 整体结构示例

```svg
<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 1280 720" width="1280" height="720">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0B1120"/>
      <stop offset="100%" stop-color="#0F172A"/>
    </linearGradient>
  </defs>

  <!-- 背景（chrome） -->
  <g id="background">
    <rect width="1280" height="720" fill="url(#bg)"/>
  </g>

  <!-- 标题 -->
  <g id="p01-title">
    <text x="640" y="300" font-family="..." font-size="48"
          font-weight="bold" fill="#FFFFFF" text-anchor="middle">
      封面标题
    </text>
  </g>

  <!-- 卡片 -->
  <g id="p01-cards">
    <rect x="60" y="400" width="360" height="200" rx="12"
          fill="#1E293B" stroke="rgba(255,255,255,0.05)"/>
    <text x="80" y="440" font-family="..." font-size="20"
          font-weight="bold" fill="#FFFFFF">卡片标题</text>
    <text x="80" y="470" font-family="..." font-size="16"
          fill="rgba(255,255,255,0.7)">卡片内容</text>
  </g>
</svg>
```

---

## 密度合同在 SVG 中的体现

planning 中的密度合同同样适用于 SVG 输出：

- `density_contract.max_cards`：限制 `<g>` 中卡片容器的数量
- `density_contract.min_body_font_px`：字体最小尺寸
- `density_contract.max_lines_per_card`：每个卡片的文字行数上限
- `density_contract.decoration_budget`：装饰元素的数量上限
  - `generous` ≤ 6 个装饰元素
  - `medium` ≤ 4 个
  - `low` ≤ 2 个
  - `minimal` ≤ 1 个

装饰元素指：纯视觉的非内容元素（光晕、点阵、水印数字、装饰线等）。内容卡片不计入。

---

## 验证清单

输出 SVG 前对照检查：
- [ ] `viewBox="0 0 1280 720"` 正确
- [ ] 所有颜色来自 `style.json`（无硬编码颜色）
- [ ] 渐变定义在 `<defs>` 中，通过 `url(#id)` 引用
- [ ] 每行文字用独立 `<text>`，无 `<tspan>`
- [ ] `font-family` 使用 `style.json` 中的 `font_family`
- [ ] `planning.cards[]` 全部在 SVG 中有对应 `<g>` 元素
- [ ] 装饰元素标记在 chrome 分组中
- [ ] 无 CSS 语法（无 `style` 属性，用 SVG 属性）
- [ ] 无 HTML 元素
- [ ] 文件以 `.svg` 扩展名保存
