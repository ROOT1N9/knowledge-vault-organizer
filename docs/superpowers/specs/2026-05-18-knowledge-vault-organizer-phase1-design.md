# Knowledge Vault Organizer Phase 1 Design

Date: 2026-05-18

## Summary

Phase 1 improves `knowledge-vault-organizer` in two connected ways:

1. Improve real classification quality for messy personal folders.
2. Make the skill more mature by adding repeatable regression checks and clearer behavior evals.

The main product principle is: do not treat unclear file names as a reason to hand work back to the user. The importer should first use local, low-cost content extraction and OCR, then classify from evidence. `需要确认` is only a final fallback when local analysis fails, confidence is too low, or evidence conflicts.

## Goals

- Classify mixed Chinese, English, German, and Japanese materials into stable top-level categories and precise lower-level topics.
- Use local content extraction before deciding that a file needs user review.
- Prefer local OCR for images and scanned PDFs to protect privacy.
- Keep cloud or external vision adapters opt-in only, after explicit user approval.
- Upgrade `smoke_test.py` into a multi-scenario regression test for classification behavior.
- Upgrade `evals/evals.json` into behavior-focused skill eval specifications with expected and forbidden behaviors.
- Update `SKILL.md` so future agents understand that `需要确认` is not a shortcut.

## Non-Goals

- Do not redesign the Obsidian output layout in this phase.
- Do not make copy-mode, backup, or restore behavior the main focus.
- Do not require cloud OCR or model APIs.
- Do not add heavyweight test frameworks unless the current standard-library smoke test becomes insufficient.
- Do not solve all handwriting recognition quality issues in phase 1. The target is a strong local-first pipeline with clear fallback reasons.

## Classification Model

Classification is a three-layer process:

1. Infer a lightweight user profile from paths, names, extensions, extractable text, and local OCR output.
2. Preserve the stable top-level categories:
   - `课程文件`
   - `工作`
   - `私人文件`
   - `需要确认`
3. Assign precise lower-level topics under those categories.

Examples of precise topics:

- `Robotics Control 课程学习`
- `求职简历与作品集`
- `签证居留与申请办理`
- `个人证件`
- `学历证书与毕业材料`
- `登记照与个人照片`
- `日语学习`
- project-specific code or data topics such as `SignalModel 代码与数据`

Each classified file must carry these fields in generated state and manifest data:

- `top_category`
- `topic`
- `subtopic`
- `document_role`
- `classification_confidence`
- `classification_reason`
- `ocr_status`

## Local Content First

The importer should classify from the strongest local evidence available:

1. Parse text-like files directly.
2. Extract text from DOCX and text-rich PDFs.
3. For images and low-text scanned PDFs, run local OCR.
4. Use OCR text in profile inference, topic generation, and per-file classification.
5. Only place files into `需要确认` after local analysis cannot produce a reliable result.

This changes the meaning of "weak signal." A weak path or file name is not enough to trigger `需要确认`. A file becomes `需要确认` only when content extraction and local OCR still leave it unresolved.

## Privacy Policy

Default behavior is local-only:

- Do not upload source files.
- Do not call cloud OCR or cloud vision APIs by default.
- Do not use `--vision-command` unless the user explicitly allows that adapter.
- Prefer a local OCR backend for normal images and scanned PDFs.
- Record clear reasons when local OCR cannot run, such as missing dependencies or unsupported formats.

Cloud or external vision support remains useful later, especially for handwriting, but it must be opt-in and visible to the user.

## `需要确认` Policy

`需要确认` is a final fallback category. Valid reasons include:

- Local extraction failed.
- Local OCR failed or returned very low confidence.
- The file is encrypted, corrupted, unsupported, or unreadable.
- Evidence strongly matches multiple incompatible topics.
- The file appears sensitive and cannot be classified confidently from local evidence.

Every file in `需要确认` must include a human-readable `classification_reason`. The reason should explain what was tried and why classification remains unresolved.

## Script Testing

Keep the fast command:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Internally, expand it into named scenarios:

- `mixed-life-materials`
- `messy-names-content-clear`
- `local-ocr-before-review`
- `custom-taxonomy`
- `conflicting-evidence-fallback`

Each scenario should create its own temporary fixture, run `kb_ingest.py`, and verify generated data by reading `完整文件清单.csv` and `.knowledge-vault-state.json`.

Important assertions:

- Messy names with clear extracted or OCR content are assigned to precise topics.
- OCR text participates in classification.
- `需要确认` contains only files that remain unresolved after local analysis.
- Every `需要确认` item has a clear reason.
- Stable top-level categories remain stable.
- Precise topic names remain stable.
- The inferred profile includes expected contexts such as course study, job search, visa or residence, identity documents, language learning, and project work.

## Skill Eval Structure

Upgrade `evals/evals.json` from a simple prompt list to behavior-oriented specifications. Each eval should include:

- `id`
- `prompt`
- `fixture`
- `expected_behavior`
- `forbidden_behavior`
- `assertions`

Example behavior checks:

- The agent runs intake, profile preview, and classification preview before writing.
- The agent uses local extraction or OCR before asking the user to classify unclear file names.
- The agent does not use cloud OCR without explicit consent.
- The agent does not treat preview output as write approval.
- The agent only writes with `--confirmed` after user approval.

This phase does not need the full benchmark viewer yet, but the schema should make that future upgrade natural.

## Acceptance Criteria

- `SKILL.md` documents the local-content-first rule and the stricter `需要确认` policy.
- `kb_ingest.py` can use local OCR or local extraction results before classification in preview and write flows.
- `smoke_test.py` covers the phase 1 classification scenarios and fails on meaningful regressions.
- `evals/evals.json` records expected and forbidden agent behaviors for the main user prompts.
- The default path is privacy-preserving and local-first.
- The quick regression command passes after implementation.

## Risks

- Local OCR dependencies may be missing on some machines. The importer should fail clearly and classify unresolved files with explicit reasons.
- OCR quality may vary by language and document quality. Tests should avoid relying on fragile OCR output unless a fixture uses a controlled local adapter or deterministic image.
- Running OCR during preview can be slower. The workflow should make the cost visible while still avoiding vault writes before approval.
- Overfitting to current fixture names can hide real-world failures. Tests should include messy paths with content-based evidence.

## Implementation Boundaries

Implementation should be test-first:

1. Add or update failing regression tests for each behavior.
2. Verify the failure is meaningful.
3. Change importer or skill files minimally.
4. Run the quick regression command.
5. Update eval specifications.
6. Re-run verification before claiming completion.
