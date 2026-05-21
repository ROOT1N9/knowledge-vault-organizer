# Project Structure

## Skill Layer

[knowledge-vault-organizer/SKILL.md](../knowledge-vault-organizer/SKILL.md) is the agent-facing workflow. It tells Codex or Claude when to use the skill, what to ask, which preview commands to run, when to stop for approval, and how to report results.

Keep this file focused on agent behavior. Put long implementation references in `references/`.

## Script Layer

[knowledge-vault-organizer/scripts/kb_ingest.py](../knowledge-vault-organizer/scripts/kb_ingest.py) is the deterministic importer. It handles:

- file discovery
- text extraction
- local OCR routing
- taxonomy loading
- profile inference
- classification
- Obsidian Markdown generation
- CSV manifests
- state files
- backups and restore

[knowledge-vault-organizer/scripts/ocr_worker.js](../knowledge-vault-organizer/scripts/ocr_worker.js) is an optional local OCR helper using `tesseract.js`.

[knowledge-vault-organizer/scripts/smoke_test.py](../knowledge-vault-organizer/scripts/smoke_test.py) creates temporary fixtures and validates the end-to-end behavior.

## Reference Layer

`knowledge-vault-organizer/references/ocr.md` explains OCR policy, language selection, fallback behavior, and cache rules.

`knowledge-vault-organizer/references/obsidian.md` explains generated vault layout, link conventions, generated section markers, graph hygiene, and manifest expectations.

## Evaluation Layer

`knowledge-vault-organizer/evals/evals.json` contains behavior-focused prompts and assertions. These are written to catch the important failures:

- classifying from filenames only
- skipping local OCR
- using external vision without consent
- hiding low-confidence or conflicting evidence
- reusing old OCR-derived classifications after OCR is disabled

## GitHub Layer

The root `README.md`, `requirements.txt`, `package.json`, `.gitignore`, and `.github/workflows/smoke-test.yml` make the repository understandable and testable outside the local Codex environment.
