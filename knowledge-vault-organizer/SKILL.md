---
name: knowledge-vault-organizer
description: Use when the user asks to organize messy local folders into an Obsidian-first knowledge vault, import PDFs/scans/handwritten notes/GoodNotes/images/office docs/Markdown/code/data/archives, keep a folder synced into Obsidian, classify materials precisely, infer a profile from local files, or run local OCR/handwriting recognition for searchable notes.
---

# Knowledge Vault Organizer

Turn a messy source folder into a generated Obsidian knowledge layer. Default to preserving source files and creating Markdown notes, manifests, OCR caches, profile-aware classifications, and graph-friendly links in the target vault. Use a stable top-level taxonomy first, then adapt the lower levels to the user's life/work context.

Core classification rule: unclear names are not enough reason to ask the user to classify files. First extract local content, run local OCR for images and scanned PDFs, and use that evidence for profile inference and classification. Put files into `需要确认` only after local analysis fails, returns low confidence, or produces conflicting evidence.

Never write to a vault before completing an intake conversation and receiving explicit user approval.

## Workflow

1. Identify the source folder and likely target Obsidian vault from the user's prompt or local Obsidian config.
2. Run intake/preflight before asking questions or writing:

```bash
python scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --intake
```

3. On the first use for a new user or new vault, ask a few profile questions after intake and before classification. Keep it short:
   - What is your current role or main work direction?
   - Are these files mainly old school/course files, current work files, private life documents, or a mix?
   - Do you want sensitive private documents indexed only by filename/path, or is content extraction/OCR acceptable?

4. Infer the user's working profile before deciding the taxonomy. This is a non-writing preview that should surface likely roles/life contexts, languages, and suggested topics:

```bash
python scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --taxonomy-mode adaptive \
  --ocr auto \
  --ocr-backend local \
  --ocr-languages auto \
  --handwriting auto \
  --profile-preview
```

5. Run a classification preview before any dry run or write. The preview must show the stable top-level categories plus precise lower-level themes. Prefer topics such as `Robotics Control 课程学习`, `求职简历与作品集`, `个人证件`, `学历证书与毕业材料`, `登记照与个人照片`, `签证居留与申请办理`, or `日语学习` when the evidence supports them.

For weak paths or generic filenames such as `scan001`, `IMG_2334`, `document-final`, or `未命名`, do not stop at the filename. Use local extraction and local OCR evidence during preview before deciding whether the file belongs in a precise topic or `需要确认`.

```bash
python scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --taxonomy-mode adaptive \
  --ocr auto \
  --ocr-backend local \
  --ocr-languages auto \
  --handwriting auto \
  --classification-preview
```

6. Show the inferred profile and proposed knowledge themes to the user and ask whether they match the user's mental model. If the profile or themes are wrong, adjust with `--taxonomy-file`, lower/raise `--max-adaptive-topics`, or choose `--taxonomy-mode folder/custom` before continuing.
7. Ask only unresolved or high-risk questions after reading the intake/profile/classification previews:
   - target vault and knowledge folder name, if uncertain
   - `index` vs `copy` storage mode
   - OCR/handwriting behavior, privacy, API/cost tolerance, and language preferences
   - whether the proposed taxonomy should be accepted, edited, or replaced
   - whether to update an existing generated folder
   - whether the user approves the dry-run plan and wants a real write
8. Run a dry run with the chosen options and summarize what will happen:

```bash
python scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --storage-mode index \
  --summary-depth content \
  --ocr auto \
  --ocr-backend local \
  --ocr-languages auto \
  --handwriting auto \
  --taxonomy-mode adaptive \
  --dry-run
```

9. Run the real write only after the user explicitly approves it. Include `--confirmed`; otherwise the script will refuse to write:

```bash
python scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --storage-mode index \
  --summary-depth content \
  --ocr auto \
  --ocr-backend local \
  --ocr-languages auto \
  --handwriting auto \
  --taxonomy-mode adaptive \
  --backup auto \
  --confirmed
```

10. Report the entry note, inferred profile summary, generated manifest, OCR cache location, unresolved OCR/handwriting items, any explicitly approved fallback queue, backup path, low-confidence review count, and whether any source files were copied.

## Storage Modes

- Use `--storage-mode index` by default. It keeps originals in place and writes `file://` links into Obsidian.
- Use `--storage-mode copy` only when the user wants a self-contained vault. It copies files under `90_系统/source_files/` and links to the copied files.
- Never move, rename, or delete source files unless the user explicitly asks outside this skill.

## OCR and Handwriting

- Default to local-first OCR. Do not use cloud OCR, external vision adapters, or `--vision-command` unless the user explicitly allows it for this run.
- Use `--ocr-backend local` when privacy is the priority. Use `--ocr-backend hybrid` only when the user accepts local OCR plus queued or configured fallback handling.
- Use `--ocr auto` for normal imports. It OCRs images and scanned PDFs, skips text-rich PDFs and documents, and records OCR status in state.
- Use `--ocr force` when the user wants OCR attempted even if text extraction already found text.
- With `--ocr-backend local`, local OCR handles images and rendered scan pages; handwriting or unsupported formats stay unresolved with clear reasons unless the user opts into a fallback.
- Use `--handwriting auto` by default to flag paths containing hints such as `GoodNotes`, `handwritten`, `scan`, `扫描`, `手写`, or `笔记`; do not route them to external vision unless the user explicitly allows hybrid or a `--vision-command`.
- Full OCR text belongs in `90_系统/ocr_cache/*.txt`; topic pages should contain summaries, keywords, status, and short excerpts only.

Read `references/ocr.md` when tuning backend behavior, language selection, confidence thresholds, or vision-model handoff.

## Obsidian Output

The script generates:

```text
<knowledge-folder>/
├── 00_首页.md
├── 00_导航/
│   └── 主题总览.md
├── 10_主题/
│   └── *.md
└── 90_系统/
    ├── 完整文件清单.csv
    ├── .knowledge-vault-state.json
    ├── ocr_cache/*.txt
    ├── source_files/        # copy mode only
    └── vision_ocr_queue.jsonl  # only when external fallback is explicitly approved
```

Generated sections are wrapped with `<!-- KVO:BEGIN AUTO -->` and `<!-- KVO:END AUTO -->`. Regeneration replaces only those sections so user notes outside the markers survive incremental updates.

Read `references/obsidian.md` when modifying vault layout, wikilink behavior, graph hygiene, or generated-note conventions.

## Classification Quality

- Use `--taxonomy-mode adaptive` by default. It first infers a lightweight user profile from paths, filenames, extracted text, OCR plans, languages, extensions, and document roles; then it builds dynamic topics around the user's actual work/life contexts.
- Keep this top-level skeleton stable for adaptive or folder-derived taxonomies unless the user supplies a custom taxonomy:
  - `课程文件`: school/university/course/language-learning/exam/homework/lecture materials.
  - `工作`: current or past professional work, research, projects, code/data, job search, portfolio, business or creative production.
  - `私人文件`: identity documents, diplomas, certificates, ID photos, visas/residence/rent, finance/tax, health, family/legal/life-admin materials.
  - `需要确认`: weak, ambiguous, encrypted, unreadable, or privacy-sensitive files that should not be guessed.
- Avoid coarse one-size-fits-all buckets below that skeleton. A folder with robotics lectures and exams should become a robotics/course topic; ID card, diploma, profile photo, visa, rent, tax, CV, portfolio, Japanese, or medical materials should become their own precise lower-level themes.
- Use `--classification-preview` before writing. Do not treat the preview as user approval; ask whether the proposed themes are useful.
- Use `--taxonomy-file <json>` when the user has a preferred category system. Supported JSON may be `{"topics":[{"name":"...", "description":"...", "keywords":["..."], "top_category":"...", "subtopics":[...]}]}` or a simple topic-to-keywords object. Preserve explicit custom `top_category` values instead of forcing them into the built-in skeleton.
- `需要确认` is a final fallback, not a bucket for messy filenames. A weak filename should trigger local extraction/OCR, not immediate user review.
- If a file enters `需要确认`, the manifest must explain what local evidence was attempted and why it remained unresolved.
- Low-confidence files go to `[[需要确认]]` with reasons instead of being silently forced into weak categories.
- Generated topic pages should help the user decide where to start: topic description, why files were grouped, suggested first reads, OCR/handwriting materials, and review-needed files.

## Simple Testing

Run the bundled smoke test after changing the skill or script:

```bash
python scripts/smoke_test.py
```

It creates a temporary mixed fixture with course, visa, CV, language, project, and handwritten-note examples; runs profile preview, classification preview, and a real write into a temp vault; then asserts that the output contains precise topics and a saved profile. Use `--keep` when you want to inspect the temporary vault after the test.

## Incremental Updates

The state file records path, size, modified time, optional hash, classification, summaries, OCR status, and cache paths. On later runs, unchanged files reuse cached extraction/OCR results; changed or new files are reprocessed; deleted files disappear from generated manifests and pages.

Use `--rebuild` only when the user wants to regenerate the knowledge folder from scratch. Warn that generated sections will be refreshed, while manual text outside markers remains preserved only when note filenames still match.

## Confirmation and Rollback

- Real writes require `--confirmed`. Do not add it unless the user has approved the summarized dry-run plan.
- Use `--backup auto` for normal writes. If the generated knowledge folder already exists, the script snapshots it under `<vault>/.knowledge-vault-backups/` before changing it.
- Use `--list-backups --vault <vault> --knowledge-folder <name>` to show available rollback points.
- Use `--restore-backup <backup-path> --vault <vault> --knowledge-folder <name> --confirmed` only after the user confirms restoration. Restore backs up the current generated folder before replacing it.

## Script Notes

- `scripts/kb_ingest.py` is the main deterministic importer.
- `scripts/smoke_test.py` is the fast one-command regression test for profile inference and classification precision.
- `scripts/ocr_worker.js` is a local OCR helper using `tesseract.js` when available.
- For agents without local OCR language data or network access, local OCR should fail cleanly and leave the file unresolved with a clear `需要确认` reason. Queue or hand off to vision only when the user explicitly accepts hybrid or external fallback handling.
- For Claude/Codex portability, keep extra dependencies optional and prefer graceful degradation with clear queue/status output.
