# Usage Guide

This guide shows the normal workflow for using Knowledge Vault Organizer safely.

## 1. Intake

Start with a non-writing preflight:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/source" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --intake
```

Use the output to confirm the source folder, target vault, expected file types, OCR risk, and missing decisions.

## 2. Profile Preview

Use a profile preview to infer dominant contexts from local evidence:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/source" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --taxonomy-mode adaptive \
  --ocr auto \
  --ocr-backend local \
  --profile-preview
```

This step should not write to the vault. It helps decide whether the taxonomy should include areas such as university courses, research, job applications, language learning, immigration documents, rent, certificates, photos, finance, or health.

## 3. Taxonomy

For real writes, prefer a user-approved taxonomy file instead of fully adaptive topics.

Supported taxonomy shapes include:

- nested `top_level` trees
- `topics` arrays with optional `top_category` and `subtopics`
- simple topic-to-keywords objects

An example is available at [examples/user_taxonomy.example.json](../examples/user_taxonomy.example.json).

## 4. Classification Preview

Preview the proposed placements:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/source" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --taxonomy-mode custom \
  --taxonomy-file "examples/user_taxonomy.example.json" \
  --ocr auto \
  --ocr-backend local \
  --classification-preview
```

Review:

- inferred roles and contexts
- topic counts
- files needing confirmation
- conflicting evidence
- suggested categories that are not yet in the taxonomy

Edit the taxonomy before continuing if the hierarchy is wrong.

## 5. Dry Run

Run a dry run before writing:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/source" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --storage-mode index \
  --summary-depth content \
  --ocr auto \
  --ocr-backend local \
  --taxonomy-mode custom \
  --taxonomy-file "examples/user_taxonomy.example.json" \
  --dry-run
```

The dry run should summarize planned writes, OCR routing, review-needed items, queue status, and whether source files will be copied.

## 6. Confirmed Write

Only run a real write after approval:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/source" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --storage-mode index \
  --summary-depth content \
  --ocr auto \
  --ocr-backend local \
  --taxonomy-mode custom \
  --taxonomy-file "examples/user_taxonomy.example.json" \
  --backup auto \
  --confirmed
```

Use `--storage-mode copy` only when the vault should contain copies of the source files. The default `index` mode writes links to the original files.

## OCR Modes

- `--ocr off`: do not OCR; generic images/scans normally require review.
- `--ocr auto`: OCR image files and likely scanned PDFs.
- `--ocr force`: attempt OCR even when text extraction already found text.

Backend policy:

- `--ocr-backend local`: default privacy-preserving mode.
- `--ocr-backend hybrid`: local first, then explicitly approved fallback queue or adapter.
- `--ocr-backend vision`: external vision path only when the user explicitly requests it.

## Backup And Restore

List backups:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --list-backups
```

Restore a selected backup after confirmation:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --restore-backup "/path/to/backup" \
  --confirmed
```

## Development Smoke Test

```bash
python knowledge-vault-organizer/scripts/smoke_test.py
```

Use `--keep` to preserve the temporary vault for inspection.
