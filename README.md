# Knowledge Vault Organizer

Knowledge Vault Organizer is a Codex/Claude skill plus a deterministic local importer for turning messy folders into an Obsidian-first knowledge vault.

It is built for mixed personal and academic material: PDFs, scans, GoodNotes exports, images, Office-style documents, Markdown, code, datasets, archives, visas, certificates, course files, job materials, and multilingual notes.

## What It Does

- Preserves the original source folder by default.
- Builds an Obsidian knowledge layer with Markdown pages, CSV manifests, OCR cache, and stable wikilinks.
- Uses a user-approved taxonomy before writing into a vault.
- Classifies from extracted local evidence, not just filenames.
- Runs local-first OCR for scans and images.
- Keeps uncertain, unreadable, low-confidence, or conflicting files in `需要确认`.
- Supports incremental updates with state tracking and backups.

## Safety Model

The skill is intentionally conservative:

- Real writes require explicit approval and the `--confirmed` flag.
- `index` mode is the default, so source files stay where they are and Obsidian receives links.
- Cloud OCR, vision models, and external adapters are disabled unless the user explicitly allows them.
- Generated Markdown sections use ownership markers, so manual notes outside the generated blocks survive regeneration.
- Existing generated folders are backed up by default before real writes.

## Repository Layout

```text
knowledge-vault-organizer/
├── SKILL.md                 # Main skill instructions for Codex/Claude
├── agents/openai.yaml       # Optional agent marketplace metadata
├── evals/evals.json         # Behavioral test prompts and expected behavior
├── references/              # Details loaded only when needed
└── scripts/
    ├── kb_ingest.py         # Main local importer
    ├── ocr_worker.js        # Optional tesseract.js OCR helper
    └── smoke_test.py        # Fast regression smoke test
```

Additional project docs live in `docs/`.

## Install As A Skill

For Codex:

```bash
mkdir -p ~/.codex/skills
cp -R knowledge-vault-organizer ~/.codex/skills/knowledge-vault-organizer
```

For Claude Code:

```bash
mkdir -p ~/.claude/skills
cp -R knowledge-vault-organizer ~/.claude/skills/knowledge-vault-organizer
```

If you are developing the skill locally, a symlink is easier than copying:

```bash
ln -s "$PWD/knowledge-vault-organizer" ~/.codex/skills/knowledge-vault-organizer
```

## Optional Dependencies

The importer works with the Python standard library for many text and metadata workflows. Optional features use extra tools:

```bash
python -m pip install -r requirements.txt
npm install
```

- `pypdf`: extract text from PDFs.
- `pdf2image`: render scanned PDFs for local OCR when Poppler is installed.
- `tesseract.js`: local image OCR through `scripts/ocr_worker.js`.

If optional OCR dependencies are missing, the importer should fail cleanly and put unresolved material into `需要确认` with a reason.

## Quick Start

Run an intake/preflight first:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --intake
```

Preview classification before writing:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --taxonomy-mode custom \
  --taxonomy-file "examples/user_taxonomy.example.json" \
  --ocr auto \
  --ocr-backend local \
  --classification-preview
```

Run a dry run:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --storage-mode index \
  --taxonomy-mode custom \
  --taxonomy-file "examples/user_taxonomy.example.json" \
  --ocr auto \
  --ocr-backend local \
  --dry-run
```

Run the real write only after reviewing the dry-run summary:

```bash
python knowledge-vault-organizer/scripts/kb_ingest.py \
  --source "/path/to/messy-folder" \
  --vault "/path/to/ObsidianVault" \
  --knowledge-folder "资料整理知识库" \
  --storage-mode index \
  --taxonomy-mode custom \
  --taxonomy-file "examples/user_taxonomy.example.json" \
  --ocr auto \
  --ocr-backend local \
  --backup auto \
  --confirmed
```

See [docs/USAGE.md](docs/USAGE.md) for a fuller command guide.

## Test

```bash
python knowledge-vault-organizer/scripts/smoke_test.py
```

The smoke test builds temporary fixtures, runs profile preview, classification preview, and a confirmed write into a temporary vault, then checks that generated topics and manifests are coherent.

## Project Status

This is a personal knowledge-work automation project. The current focus is reliable local organization, privacy-preserving OCR behavior, Obsidian graph hygiene, and repeatable regression tests.

No open-source license has been selected yet. Until a license is added, the repository is all-rights-reserved by default.
