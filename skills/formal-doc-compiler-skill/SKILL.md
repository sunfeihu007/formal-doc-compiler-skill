---
name: formal-doc-compiler-skill
description: "Compile or revise formal documents from source files, handoffs or a specified prior version: proposals, SOWs, white papers, product manuals, research briefs, board memos, tenders/RFPs and bid responses (方案、白皮书、产品手册、应标方案、逐条应答). Use for client document sets, 按范例排版、续改指定版本、补封皮/封底、按正文标题生成可跳转的三级目录. Includes scope, grounding, outline, drafting, compliance, navigation and rendering checks."
---

# Compile a formal document from multi-source materials

## When this skill fires

The user wants a formal deliverable, a coordinated set, or changes to a specific draft. A single existing file can be sufficient. Common surface forms:

- Tender / RFP technical requirements documents
- Proposals, solution write-ups, statements of work
- White papers, product manuals and accompanying feature lists, research briefs, market studies
- Project summaries, board memos, executive read-aheads
- Internal reviews compiled from interviews / notes / docs

If the user just wants a quick summary, a single-file analysis, or a chat reply — this skill is overkill. Decline gracefully and answer in chat.

## A note on paths

`${BUNDLE_ROOT}` means the directory this bundle is installed in. In Claude Code / Cowork plugin installs that is `${CLAUDE_PLUGIN_ROOT}`; in other clients it is wherever the bundle was placed (default `~/agent-skills/formal-doc-compiler-skill/`). Paths like `references/...` are relative to this skill's own directory.

## Operating principles

1. **Lock variance early.** Two questions decide most of the document: *scope* (what's in / out) and *depth* (which sections are heavy vs. light). Use the request and named baseline first; ask only about material gaps.
2. **Triage before reading.** Many input folders contain 10–30 files. Reading all of them is wasteful. Use the `file-triage` skill (or read `${BUNDLE_ROOT}/skills/file-triage/SKILL.md`) to assign L1–L4 tiers, then read accordingly.
3. **Outsource long context to subagents.** When a single file or single tool result is >40k characters and your client can spawn subagents, have one slice the file and return only the structured distillate. Keep the main context clean. (No subagent support? Slice the file yourself and skim spans.)
4. **Format learned from the format reference.** When the deliverable is .docx / .xlsx / .pptx / .pdf, read the corresponding format documentation *after* research is complete, then build the file. Don't pre-load format references during research.
5. **Content and code stay separate.** For script-generated documents, content lives in a JSON data file; the generation script only renders. See Step 7.
6. **Layered verification before delivery.** Content (compliance wordlist), format (schema validation), visual (render & sample) — and for response-class documents, requirement traceability (coverage + over-promise). DOCX/PDF navigation is part of format validation. Never pass off an unverified draft as final.
7. **Fail in the sandbox.** Iterate inside a scratchpad directory. Only the final clean deliverable lands in the user's working folder.

## The 9-step workflow

Step through the list in order. If your client has a task-list / progress mechanism, create one task per step and update status as you go so the user can watch progress. Use the verification step at the end as a hard gate.

### Step 1 — Anchor role, audience, tone — and document class

For client-facing work, handoffs, sets or revisions, read [协作与续改](references/collaboration.md). Pin the requested base file, version, approved naming, reader and output location. Compare the latest feedback with the actual base. Work on a copy; never silently replace an earlier version or variant.

Skim conversation history and memory for role / audience / voice. Bring material gaps (target reader, language register, output language) to Step 2.

Also determine the **document class**, because it changes later steps:

- **Response-class** (应标方案 / 投标响应 / 逐条应答 — the document must answer an authoritative requirements file such as a 招标文件 / RFP / 需求书) → Step 2 designates the authoritative source, Step 4 extracts a clause checklist, Step 8 runs **four** verification layers (adds `requirement-traceability`).
- **Ordinary** (technical proposal, white paper, brief with no tender to answer) → the standard flow below; no traceability layer needed.

### Step 2 — Lock scope and depth

If material gaps remain, ask in one round, up to four questions (use your client's structured-question mechanism if it has one):

- **Scope** — which sections are in / out
- **Depth** — which sections are detailed vs. summary
- **Output format** — .docx (default for formal documents), .md, .xlsx, .pptx, .pdf
- **Edition and layout** — separate the content authority from the layout example. Identify exclusions, amended requirements, expected versions and mandatory templates.
- **Length target** (optional) — pages or word count. If the user states one ("15–20 页"), record it as a hard constraint: it drives the per-chapter budget in Step 5 and the page-count verification in Step 8. Don't ask if the user doesn't care.

For **response-class documents**, two more rules in this same round:

- **Designate the authoritative requirements document.** Exactly one source file is the baseline the draft must answer to.
- **Resolve source conflicts explicitly.** If two source files state conflicting requirements (e.g. 需求书 says the client provides the database, 报价函 says you must deploy it), never pick silently — ask the user which document wins. If a conflict only surfaces later during parsing, stop and ask then.

Do not ask for things you can infer from the user's initial message or from memory.

### Step 3 — Triage the source materials

Invoke the `file-triage` skill (or apply the rules in `${BUNDLE_ROOT}/skills/file-triage/SKILL.md` inline). Produce a 4-tier table. Show the table to the user only if there are >8 files; otherwise just proceed.

### Step 4 — Parse the source materials

Use the parsing toolchain in `references/parsing-toolkit.md`. Run multiple parses in parallel where the files are independent. For each file produce:

- A structured representation (heading levels, paragraphs, tables, diagrams, screenshots and metadata)
- A short distillate of high-signal facts (numbers, quotes, named constraints)

Keep an internal map of facts to sources. Distinguish confirmed capabilities, future work and dependencies; do not import facts from a style sample. Client copy describes the functionality, not the internal evidence trail. Keep required formal citations and tender references.

Long results (>40k chars from one parse) → slice locally or use an authorized subagent that returns only the distillate.

For **response-class documents**: while parsing the authoritative requirements file, extract the clause checklist into the scratchpad as `requirements.md` (format and mandatory-strength markers: see `${BUNDLE_ROOT}/skills/requirement-traceability/SKILL.md` § Procedure 1). This is the traceability baseline for every later revision round.

### Step 5 — Synthesize and design the outline

Use the user's outline and format example first. When permitted and relevant, supplement with structure-only examples from the deliverable archive:

1. Check, in priority order, each of these `INDEX.md` files (skip ones that don't exist):
   - `<CWD>/.compile-deliverables/INDEX.md` (project tier)
   - `<CWD>/../.compile-deliverables/INDEX.md` (team / client tier)
   - `~/.formal-doc-compiler-skill/deliverables/INDEX.md` (global tier)
2. Pick 1–2 rows whose `Doc type` (and ideally `Domain` / `Language`) match the current task.
3. Read the matched entries' `.meta.yaml` files for the `chapters` list, `notable` notes, and `lessons` — these are the strongest signal about how a similar deliverable should be structured.
4. Optionally read the matched document itself for spot-check.

See `references/archive-locations.md` for the full path-resolution algorithm.

Then consolidate the distillates into:

- A list of verified facts, exact figures and any required quotations
- A list of constraints (forbidden terms, mandatory terms, structural conventions)
- A chapter/section outline marked with **detailed** vs. **summary** per the Step 2 depth setting, biased by the few-shot examples' chapter structures

Consolidate related chapters. Budget more space for the customer's main decision and scenarios; do not give every chapter equal weight. Plan real architecture and flow diagrams where requested (not tables). For a page target, reserve space for the cover, history if needed, **actual** TOC, figures and back cover. Unless specified as body-only, count the whole document.

Save the outline to the scratchpad (e.g. `outline.md`) — it survives context compaction and drives Step 7.

### Step 5.5 — Confirm the outline (checkpoint)

Before drafting, show the user the outline: one line per chapter, marked detailed / summary. Ask for a quick confirm-or-adjust. This is the cheapest moment to change direction — editing the outline takes seconds; rewriting three drafted chapters takes an hour. Skip it for a hands-off request, an approved structure, a short deliverable (<2,000 words), or a scoped revision. Carry forward deletions and priorities. Do not print internal skill instructions in the question.

This is a checkpoint, not a clarification round — it does not count against the one-round budget of Step 2.

### Step 6 — Load the format reference

If the deliverable is .docx, .xlsx, .pptx, or .pdf — read the format documentation now (in Claude clients, the corresponding format skill, e.g. `anthropic-skills:docx`).

For Chinese formal documents read `${BUNDLE_ROOT}/skills/cn-formal-style/SKILL.md`. Inspect the example's actual styles, fields and pages. **Mandatory bid and blind-review templates override both built-in profiles**; use the supplied template directly, and preflight the formatted submission. For complete Chinese proposals with free layout, use the bundled `proposal` profile: 封面（版本、年月）→ 独立自动目录与修订记录 → 正文 → 独立封底. Body text uses 1.5 spacing; headings are native, left-aligned and numbered. Use `classic` only when retaining the previous edition's appearance or when explicitly requested.

### Step 7 — Draft

For an existing file, edit the requested version on a copy. Preserve unaffected manual edits, images, styles, section breaks and fields. Do not rebuild it from extracted text.

For new long documents, generate via script — but keep content and code separate:

1. **Content** goes into one JSON data file per chapter (or one file total for medium docs) in the scratchpad: an array of typed blocks, e.g. `{"type": "h1" | "h2" | "p" | "req" | "table", ...}`. JSON has no problem with full-width Chinese quotes — this eliminates the string-escaping bugs that come from embedding Chinese text in JS string literals.
2. **The renderer** maps typed blocks to format helpers. For new Chinese DOCX, call the bundled renderer and check the full approved example at `${BUNDLE_ROOT}/skills/cn-formal-style/references/full-script-example.md` (one JSON object with metadata and a blocks array). Use existing JS renderers or the customer's template when needed. Use a native spreadsheet tool for .xlsx.
3. Run the script. Iterate on errors in the sandbox. Content fixes edit the JSON; layout fixes edit the script — never both at once.

Keep editable data in the scratchpad so scoped revisions stay diffable.

Short documents may be authored directly. For any version with a TOC, **extract it from the final heading paragraphs**, not the outline or a separately supplied list. Default to Heading 1–3 even if the body uses Heading 4. Use a live Word TOC field with hyperlinks and populated results; never deliver a static or empty index.

### Step 8 — Layered verification

Three layers for ordinary documents, **four for response-class**. Run all of them; do not skip any.

- **Content (blacklist)** — invoke the `compliance-check` skill (or `${BUNDLE_ROOT}/skills/compliance-check/SKILL.md`) against the project's compliance wordlist. Resolve every hit before proceeding.
- **Traceability (response-class only)** — invoke the `requirement-traceability` skill (or `${BUNDLE_ROOT}/skills/requirement-traceability/SKILL.md`) against `requirements.md`: coverage table (no uncovered mandatory clause), over-promise table (no commitment without a tender basis, protective clauses intact), and the response-table cross-reference check. **Re-run this layer after every revision round**, not just the first draft — the classic failure is a later edit deleting a paragraph the 逐条响应表 still references.
- **Format** — run the format validator. For a TOC, refresh the entire field after every revision and repaginate to stability. Validate title, level, order, page and unique paragraph target for every entry. Verify PDF links in the exported file, not just the outline pane. Same-page sections and repeated names must resolve to different paragraphs. Fix stale references and broken links before release.
- **Visual** — render the final revision, review thumbnails and inspect the cover, all TOC pages, first/last body pages, changed pages, dense tables, figures and back cover at reading size. Check the Chinese glyphs in “目录” as well as in the entries. Confirm that exported links land on the actual headings.

Count pages **after** the populated TOC and pagination stabilize (e.g. `pdfinfo output.pdf`). If over budget, consolidate and trim low-priority content; if short, expand supported detail. Never shrink the requested spacing, count an empty TOC or use estimated TOC pages as verification. Report which renderer was used when pagination may differ. If verification is unavailable, mark the file as a draft with the specific gap.

### Step 9 — Deliver

Save only the requested clean deliverables as a new version in the requested location. For sets, recheck every name, variant and cross-reference against the requested baseline. Surface it via your client's file-presentation mechanism (Cowork: `present_files`; CLI clients: state the absolute path). Reply with a concise summary (<200 words):

- Total length (pages / words) — against the Step 2 target if one was set
- Section structure (one-line per chapter)
- Compliance scan result (X terms checked, 0 hits) — plus, for response-class, the traceability result (N clauses covered, no unbacked promises)
- Any deliberate trade-offs the user should know about
- For revisions, baseline → delivered version and substantive changes. For a TOC, report navigation checks and their scope; never delegate the first refresh to the recipient.

Then offer 1–2 follow-up moves: tweak a section, add a missing chapter, run the `archive` procedure to save as a few-shot example.

## When in doubt

- With fewer than three sources, combine triage and parsing. Keep the format and navigation checks.
- If the user only wants a portion of a deliverable (e.g. "just the executive summary"), still run the 9-step workflow but with a tight outline.
- If scope is genuinely ambiguous after one round of questions, default to the smaller scope and offer to expand.

## Detailed references

- [协作与续改](references/collaboration.md) — audience, evidence boundaries, versioning, client sets and diagrams
- `references/workflow-template.md` — copy-pasteable task list for the 9 steps
- `references/red-flags.md` — common ways this workflow can drift and how to catch them
- `references/parsing-toolkit.md` — exact commands to parse .docx, .pdf, .pptx, .xlsx, .md
- `references/archive-locations.md` — path-resolution rules for the deliverable archive
