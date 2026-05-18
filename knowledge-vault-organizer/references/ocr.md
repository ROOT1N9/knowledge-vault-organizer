# OCR Reference

## Backend Policy

Use `hybrid` by default:

- Local OCR first for normal printed images and rendered scan pages.
- Vision fallback for handwriting, low confidence, unsupported formats, and complex mixed-layout pages.
- Queue vision work when no `--vision-command` is configured.

Use `local` only when privacy/offline operation matters more than handwriting accuracy. Use `vision` when the user explicitly wants best-effort handwriting and layout understanding.

## OCR Detection

Treat these as OCR candidates:

- image files: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.webp`
- PDFs with no extractable text or very low text density
- files processed with `--ocr force`

Treat these as handwriting or complex-layout candidates in `--handwriting auto`:

- path hints: `GoodNotes`, `handwritten`, `whiteboard`, `scan`, `notebook`, `扫描`, `手写`, `笔记`, `草稿`, `白板`
- local OCR confidence below the configured threshold
- unsupported local OCR formats such as HEIC

## Language Selection

With `--ocr-languages auto`, infer Tesseract language codes from path names and sampled text:

- Chinese script or Chinese folder hints: `chi_sim`
- Japanese script or `日语`: `jpn`
- German hints or umlauts: `deu`
- English is included as a fallback for mixed academic/admin material.

Users can override with a Tesseract language list such as `chi_sim+eng+deu+jpn`.

## Vision Adapter

The importer can hand off vision work in two ways:

- Write `90_系统/vision_ocr_queue.jsonl` when no command is configured.
- Run `--vision-command` as an external adapter. The command may use `{input}`, `{output}`, `{langs}`, and `{reason}` placeholders. It must write recognized text to `{output}`.

Example adapter shape:

```bash
python vision_ocr_adapter.py --input "{input}" --output "{output}" --languages "{langs}"
```

The Skill does not require a specific model provider. Codex or Claude can process queued items with available vision tools, then place full text in the referenced cache files and rerun the importer.

## Cache Policy

Store complete OCR output in `90_系统/ocr_cache/*.txt`. Topic pages should show concise summaries, keywords, OCR status, confidence, and short excerpts. This keeps Obsidian readable while preserving searchable full text for later processing.
