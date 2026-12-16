# Workflow template

Copy-pasteable task list for clients that have a task-list / progress mechanism (Claude Code & Cowork: TaskCreate; other clients: whatever step-tracking they offer, or a plain checklist in your reply). Adapt verbs to the specific deliverable.

## The standard tasks

```
1. 锚定角色 / 受众 / 语气 / 指定底稿与版号
2. 锁定范围、详略、正式名称和样张（仅缺关键信息时提问）
3. 文件分级（L1/L2/L3/L4）
4. 解析源材料
5. 综合事实 + 设计大纲
5.5 大纲确认（已定稿结构或定向续改可跳过）
6. 核对格式样张、封皮、修订记录、标题、目录与封底
7. 撰写正文或在副本续改；按真实标题生成目录并刷新
8. 三层校验（合规 / 格式含目录与段落跳转 / 渲染后逐页检查）
9. 按版本交付，旧文件不覆盖
```

## When to add tasks

- **>15 source files** — split 解析 into "L1 解析", "L2 解析", "L3 扫读"
- **Multiple output formats** — split 撰写 per format
- **Response-class document (应标/投标响应)** — 三层校验 becomes 四层校验; add "抽取条款清单" after 解析源材料 and "需求追溯（覆盖 + 超承诺 + 响应表引用）" inside the verification task. Re-add the traceability task on every revision round.
- **High-stakes deliverable (legal, regulatory)** — add an "外部专家送审" task between 校验 and 交付
- **Recurring deliverable** — add a final task to archive the deliverable for few-shot reuse

## When to collapse tasks

- **<3 source files** — collapse 文件分级 + 解析 into a single "读取并理解材料" task
- **Single-page summary** — collapse 设计大纲 + 大纲确认 + 撰写 into "撰写"
- **Scoped edits** — reuse confirmed scope and structure, but recheck affected references and links

## Naming convention

Use Chinese verbs in imperative form for visibility in the user's task panel. Active form (the verb used while the task is running) should be a short progressive: 锚定 → 锚定中, 解析 → 解析中.
