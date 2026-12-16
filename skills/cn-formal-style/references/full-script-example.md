# 以内置样式生成 Word 成册版与 PDF 校样

适用于新作文档或从同一 JSON 重新成稿。不是原有 Word 或招标模板的转换器。输入只保存正文内容和元数据，目录、页码、章节号和图表编号由渲染时计算。

## 1. 先复现完整送审样稿

安装 Python 3.10+、`python-docx`、`pypdf`、LibreOffice 和中文字体。默认使用 Noto Sans CJK SC、Noto Serif CJK SC，生成 PDF 时检查字体没有被替换。用其他字体时设 `sans` 与 `serif`，例如可用的苹方与宋体；不同引擎、字体或打印环境可能改变分页。

在仓库或技能包根目录运行：

```bash
python3 skills/cn-formal-style/scripts/formal_doc.py \
  skills/cn-formal-style/assets/proposal-sample/content.json \
  out/企业智能客服系统建设方案_V1.0.docx
```

[完整样稿输入](../assets/proposal-sample/content.json)是虚构的企业智能客服方案，包含两幅原创示意图、六章内容、三级目录、四级正文标题、跨章续页、范围表、里程碑表、验收矩阵。验证环境下产出 10 页、21 个目录链接；实际新稿不要硬凑 10 页。

## 2. 新稿最小输入

复制完整样稿到工作区后替换内容，或从以下最小结构开始。此处展示 `classic` 的显式选择；实际套用新版送审样式时删除该键或设为 `proposal`：

```json
{
  "profile": "classic",
  "title": "服务台工单系统",
  "kind": "操作手册",
  "version": "V1.0",
  "month": "2026年12月",
  "history": [
    [
      "V1.0",
      "2026-12-01",
      "",
      "",
      "",
      "首版：登记与查询。"
    ]
  ],
  "blocks": [
    {"type":"h1","text":"工单登记"},
    {"type":"h2","text":"新建工单"},
    {"type":"h3","text":"填写内容"},
    {"type":"p","text":"在工单登记页选择业务类别，描述问题后提交。系统会自动记录提交时间。"},
    {"type":"h4","text":"核对结果"},
    {"type":"p","text":"页面出现工单号后，记下编号。"},
    {"type":"h3","text":"查询记录"},
    {"type":"p","text":"在列表中查找编号，打开对应工单。"},
    {"type":"h1","text":"工单查询","new_page":true},
    {"type":"h2","text":"查询记录"},
    {"type":"p","text":"找不到工单时，先检查筛选条件。"},
    {"type":"h3","text":"处理状态"},
    {"type":"table","headers":["状态","用户下一步"],"rows":[["已登记","保留工单号，等待受理。"],["待补充","查看退回原因，补齐指定信息后再次提交。"]],"widths":[1,3]}
  ]
}
```

| 字段或类型 | 含义 |
|---|---|
| `title`、`kind`、`version`、`month` | 项目正式名、文种、版本、年月；封面不写日期的“日”。`version` 与输出名后缀及最后一条修订一致。 |
| `label`、`subtitle`、`cover_note` | 可选的封面类别、短副题和用途说明；不要穿插原始资料或生成过程。正式文档不要照搬示例的“样稿”字样。 |
| `short_title`、`issuer` | 可选的短页眉和已确认署名。长题名用短页眉避免折行。 |
| `history` | 可省略。依次是版本号、修改日期、编写、评审、批准、修改内容。未知签核用空字符串。 |
| `profile`、`back`、`depth` | `proposal`（默认）或 `classic`。按需关闭默认独立封底，设 `"back":false`；目录深度默认 3，可选 1–4。 |
| `h1`–`h4`、`p`、`lead` | 用 `text` 提供文案，不手输章节编号、不跳级，正文从 h1 开始。要自然断页优先让正文流动；章起或续页需要时可在标题设 `new_page`，另可用 `kicker` 放不入目录的续页标。 |
| `table` | 提供 `headers`、`rows`、可选相对列宽 `widths` 和 `caption`。用列组织可比较的内容，而不是把架构图画成表。 |
| `figure` | 提供相对于输入 JSON 目录的 `file`（PNG/JPEG）、`caption`、建议提供 `alt` 说明主路径。默认新样式会给图题编号、对齐版心。 |
| `quote`、`note`、`req` | 引例填 `label` 与 `lines`，重点提示填 `label` 与 `text`。条款用 `num` 与 `text`（如 `"num":"一"`），不进目录。 |

新版 `caption` 只写标题文字，不带“图 1”或“表 1”；渲染器用真实 SEQ 域编号。`classic` 保留旧标题文字、表格和封面观感，已有字面图号可保留，默认不会强制迁移。明确复刻旧版也可在命令末尾加 `--profile classic`，优先于 JSON。

## 3. 生成、更新、验真

```bash
python3 skills/cn-formal-style/scripts/formal_doc.py content.json out/交付方案_V1.0.docx
python3 skills/cn-formal-style/scripts/navigation.py out/交付方案_V1.0.docx
```

渲染器输出可编辑 DOCX 与同名 PDF；不覆盖旧版。按最终 PDF 标题落点填入原生 TOC 的可见缓存，重新排版至稳定，再检查条目标题、编号、页码与段落坐标。长目录可自然分页；封面、目录页标题、修订记录、图题、封底均不混入条目。

修订已手工编辑的 Word 时，直接改副本里的真实标题、更新整个目录并重导 PDF。只读检查工具适用于一个标准原生 TOC 域、标准 Heading/TOC 样式及阿拉伯页码；它单独运行时不验证真实打印页码。不要拿空白字段、静态列表或打印成图的 PDF 当成可点击目录。实际版式依然需要逐页目检。

**有强制模板时，直接在模板副本中制作。** 尤其暗标，不套本示例的封面、色值、页眉、目录或封底；逐项按招标文件检查并通过指定客户端预览。两个内置档都不代替招标模板。
