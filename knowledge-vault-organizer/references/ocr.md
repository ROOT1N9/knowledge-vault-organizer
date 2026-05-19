# OCR Reference

## Backend Policy

Use `local` by default:

- Local OCR first for images and rendered scan pages.
- If local OCR cannot read a file, keep it unresolved with a concrete `需要确认` reason.
- If local OCR confidence is below `--ocr-min-confidence`, keep the file in `需要确认` unless an explicitly approved fallback returns usable text.
- Do not queue vision work or run `--vision-command` unless the user explicitly accepts hybrid or external fallback handling for this run.

Use `hybrid` only after the user accepts local OCR plus queued or configured fallback handling. Use `vision` only when the user explicitly wants external best-effort handwriting and layout understanding.

## OCR Detection

Treat these as OCR candidates:

- image files: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.webp`
- PDFs with no extractable text or very low text density
- files processed with `--ocr force`

Treat these as handwriting or complex-layout candidates in `--handwriting auto`:

- path hints: `GoodNotes`, `handwritten`, `whiteboard`, `scan`, `notebook`, `扫描`, `手写`, `笔记`, `草稿`, `白板`
- local OCR confidence below the configured threshold
- unsupported local OCR formats such as HEIC

Handwriting hints should not bypass local OCR for supported image/PDF inputs. In local mode they remain local attempts; in hybrid mode they may be queued for fallback only after local OCR fails or returns low confidence.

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
- Empty fallback output is not a successful OCR result. When a later run has no current fallback work, stale `vision_ocr_queue.jsonl` is removed.

Example adapter shape:

```bash
python vision_ocr_adapter.py --input "{input}" --output "{output}" --languages "{langs}"
```

The Skill does not require a specific model provider. Codex or Claude can process queued items with available vision tools only after user consent, then place full text in the referenced cache files and rerun the importer.

## Cache Policy

Store complete OCR output in `90_系统/ocr_cache/*.txt`. Topic pages should show concise summaries, keywords, OCR status, confidence, and short excerpts. This keeps Obsidian readable while preserving searchable full text for later processing.

When the user switches to `--summary-depth metadata` or `--ocr off`, do not reuse older OCR-derived text, summaries, or classifications for unchanged files. The current privacy mode controls cache reuse.
