# Knowledge Vault Organizer Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `knowledge-vault-organizer` 先用本地内容提取和 OCR 尽力分类杂乱资料，并用可重复测试保护分类质量和 skill 行为。

**Architecture:** 先把 `smoke_test.py` 拆成多场景回归测试，再按失败测试修改 `kb_ingest.py` 的本地 OCR、preview 分类和 `需要确认` 兜底策略。最后更新 `SKILL.md` 和 `evals/evals.json`，让未来 agent 也遵守本地内容优先和禁止默认云端识别的规则。

**Tech Stack:** Python 标准库、现有 `kb_ingest.py` CLI、现有 `ocr_worker.js` / `tesseract.js` 后端、JSON eval 规格、Markdown skill 文档。

---

## 文件结构

- 修改 `knowledge-vault-organizer/scripts/smoke_test.py`：升级为多场景回归 runner，生成受控 fixture，验证 manifest/state。
- 修改 `knowledge-vault-organizer/scripts/kb_ingest.py`：加入本地 OCR 命令适配器、preview 本地 OCR、冲突识别和更严格的 `需要确认` 原因。
- 修改 `knowledge-vault-organizer/evals/evals.json`：从提示清单升级为行为规格。
- 修改 `knowledge-vault-organizer/SKILL.md`：写清楚本地内容优先、隐私默认、`需要确认` 最后兜底。
- 可选同步 `/Users/rooter/.codex/skills/knowledge-vault-organizer/`：在用户批准后，将工作区 skill 同步到已安装 skill。

## Task 1: 写出本地 OCR 参与分类的失败测试

**Files:**
- Modify: `knowledge-vault-organizer/scripts/smoke_test.py`

- [ ] **Step 1: 在 `smoke_test.py` 顶部补充导入**

把导入区改成包含 `textwrap`：

```python
import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
```

- [ ] **Step 2: 增加受控 OCR adapter fixture**

在 `make_fixture()` 上方加入这个 helper。它模拟一个本地 OCR 命令：不上传文件，只根据输入文件名写出确定性文本。

```python
def write_local_ocr_adapter(root: Path) -> Path:
    adapter = root / "local_ocr_adapter.py"
    adapter.write_text(
        textwrap.dedent(
            r'''
            #!/usr/bin/env python3
            from __future__ import annotations

            import argparse
            from pathlib import Path

            TEXT_BY_NAME = {
                "scan001.png": "Aufenthaltstitel visa application residence permit appointment passport insurance 签证 居留 申请",
                "IMG_2334.png": "Graduation diploma degree certificate transcript 毕业证 学位证 学历证书",
                "DSC_0007.png": "Registration photo certificate portrait headshot 登记照 证件照",
                "unknown-empty.png": "",
            }

            parser = argparse.ArgumentParser()
            parser.add_argument("--input", required=True)
            parser.add_argument("--output", required=True)
            parser.add_argument("--langs", default="eng")
            parser.add_argument("--reason", default="")
            args = parser.parse_args()

            text = TEXT_BY_NAME.get(Path(args.input).name, "")
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_text(text, encoding="utf-8")
            '''
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    adapter.chmod(0o755)
    return adapter
```

- [ ] **Step 3: 增加多场景 runner**

在 `assert_contains()` 后加入这些 helper：

```python
def run_ingest(ingest: Path, source: Path, vault: Path, knowledge_folder: str, extra: list[str]) -> str:
    command = [
        sys.executable,
        str(ingest),
        "--source",
        str(source),
        "--vault",
        str(vault),
        "--knowledge-folder",
        knowledge_folder,
        *extra,
    ]
    return run(command)


def scenario_root(temp: Path, name: str) -> tuple[Path, Path]:
    source = temp / name / "source"
    vault = temp / name / "vault"
    vault.mkdir(parents=True)
    return source, vault


def read_manifest_for(vault: Path, knowledge_folder: str) -> dict[str, dict[str, str]]:
    manifest = vault / knowledge_folder / "90_系统" / "完整文件清单.csv"
    if not manifest.exists():
        raise AssertionError(f"Manifest was not written: {manifest}")
    with manifest.open(newline="", encoding="utf-8") as fh:
        return {row["relative_path"]: row for row in csv.DictReader(fh)}
```

- [ ] **Step 4: 写本地 OCR 参与分类场景**

在 helper 区加入这个场景。它故意使用 `scan001.png`、`IMG_2334.png`、`DSC_0007.png` 这种弱文件名；测试要求本地 OCR 文本参与分类，而不是直接进入 `需要确认`。

```python
def scenario_local_ocr_before_review(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "local-ocr-before-review")
    adapter = write_local_ocr_adapter(temp)

    for name in ["scan001.png", "IMG_2334.png", "DSC_0007.png"]:
        path = source / "Inbox" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture-image-bytes")

    extra = [
        "--ocr",
        "auto",
        "--ocr-backend",
        "local",
        "--local-ocr-command",
        f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
        "--confirmed",
    ]
    run_ingest(ingest, source, vault, "KVO_Local_OCR", extra)

    rows = read_manifest_for(vault, "KVO_Local_OCR")
    assert_contains(rows["Inbox/scan001.png"]["topic"], "签证居留", "OCR visa topic")
    assert_contains(rows["Inbox/IMG_2334.png"]["topic"], "学历证书", "OCR diploma topic")
    assert_contains(rows["Inbox/DSC_0007.png"]["topic"], "登记照", "OCR photo topic")
    for rel in ["Inbox/scan001.png", "Inbox/IMG_2334.png", "Inbox/DSC_0007.png"]:
        if rows[rel]["topic"] == "需要确认":
            raise AssertionError(f"{rel}: OCR content was clear but file was sent to 需要确认")
        if rows[rel]["ocr_status"] != "ok":
            raise AssertionError(f"{rel}: expected local OCR status ok, got {rows[rel]['ocr_status']}")
```

- [ ] **Step 5: 在 `main()` 中运行新场景**

在现有 smoke test 成功断言之后、打印 `[PASS]` 之前加入：

```python
        scenario_local_ocr_before_review(temp, ingest)
```

- [ ] **Step 6: 运行测试并确认失败原因**

Run:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Expected: FAIL，错误包含：

```text
unrecognized arguments: --local-ocr-command
```

- [ ] **Step 7: 提交失败测试**

```bash
git add knowledge-vault-organizer/scripts/smoke_test.py
git commit -m "test: cover local OCR classification"
```

## Task 2: 实现本地 OCR 命令适配器和 preview 本地 OCR

**Files:**
- Modify: `knowledge-vault-organizer/scripts/kb_ingest.py`
- Test: `knowledge-vault-organizer/scripts/smoke_test.py`

- [ ] **Step 1: 增加 CLI 参数**

在 parser 的 OCR 参数附近加入：

```python
    parser.add_argument("--local-ocr-command", help="Local OCR command template using {input}, {output}, {langs}, and {reason}. The command must write recognized text to {output}.")
```

- [ ] **Step 2: 增加本地 OCR 命令执行函数**

在 `local_ocr_image()` 上方加入：

```python
def run_local_ocr_command(input_path: Path, langs: str, reason: str, args: argparse.Namespace, temp_dir: Path) -> dict[str, Any]:
    out_txt = temp_dir / f"{hashlib.sha1(str(input_path).encode()).hexdigest()}-local-command.txt"
    formatted = args.local_ocr_command.format(input=str(input_path), output=str(out_txt), langs=langs, reason=reason)
    command = shlex.split(formatted)
    try:
        proc = subprocess.run(command, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=args.ocr_timeout_ms / 1000)
    except Exception as exc:
        return {"status": "error", "text": "", "confidence": None, "error": str(exc)}
    if proc.returncode != 0:
        return {"status": "error", "text": "", "confidence": None, "error": proc.stderr.strip() or proc.stdout.strip() or f"exit-{proc.returncode}"}
    if not out_txt.exists():
        return {"status": "error", "text": "", "confidence": None, "error": "local-ocr-command-produced-no-output"}
    text = out_txt.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return {"status": "empty", "text": "", "confidence": 0.0, "error": "local-ocr-command-produced-empty-output"}
    return {"status": "ok", "text": text, "confidence": 95.0, "error": None}
```

- [ ] **Step 3: 让 `local_ocr_image()` 优先使用本地命令适配器**

把 `local_ocr_image()` 开头改成：

```python
def local_ocr_image(image: Path, langs: str, args: argparse.Namespace, temp_dir: Path) -> dict[str, Any]:
    if args.local_ocr_command:
        return run_local_ocr_command(image, langs, "local-command", args, temp_dir)
    node = find_node(args.node)
    if not node:
        return {"status": "error", "text": "", "confidence": None, "error": "node-not-found"}
```

函数后面的现有 `ocr_worker.js` 逻辑保留。

- [ ] **Step 4: 让 dry/preview 流程也能运行本地 OCR**

把 `maybe_ocr()` 中当前的 dry 分支：

```python
    if dry:
        ocr_info["status"] = "planned"
        if backend == "vision":
            queue.append(vision_queue_entry(item, langs, backend_reason, cache_path))
        return extracted_text, ocr_info
```

替换为：

```python
    if dry:
        if backend == "local":
            result = run_local_ocr(item, langs, args)
            ocr_info.update(status=result.get("status", "error"), confidence=result.get("confidence"), error=result.get("error") or "")
            text = result.get("text") or ""
            if text:
                return text, ocr_info
            return extracted_text, ocr_info
        ocr_info["status"] = "planned"
        if backend == "vision":
            queue.append(vision_queue_entry(item, langs, backend_reason, cache_path))
        return extracted_text, ocr_info
```

- [ ] **Step 5: 运行测试确认通过**

Run:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Expected: PASS，输出包含：

```text
[PASS] knowledge-vault-organizer smoke test
```

- [ ] **Step 6: 提交实现**

```bash
git add knowledge-vault-organizer/scripts/kb_ingest.py knowledge-vault-organizer/scripts/smoke_test.py
git commit -m "feat: classify with local OCR evidence"
```

## Task 3: 写出严格 `需要确认` 和冲突证据的失败测试

**Files:**
- Modify: `knowledge-vault-organizer/scripts/smoke_test.py`

- [ ] **Step 1: 增加 OCR 失败后才进入 `需要确认` 的场景**

在 `scenario_local_ocr_before_review()` 后加入：

```python
def scenario_review_only_after_local_failure(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "review-only-after-local-failure")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "unknown-empty.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Review_After_Failure",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "local",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Review_After_Failure")["Inbox/unknown-empty.png"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected unresolved local OCR file to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "Local OCR", "review reason")
```

- [ ] **Step 2: 增加冲突证据场景**

在上一个场景后加入：

```python
def scenario_conflicting_evidence_fallback(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "conflicting-evidence-fallback")
    write(
        source / "Inbox" / "document-final.txt",
        "Robotics Control lecture slides kinematics exam homework. Passport visa Aufenthaltstitel ID card residence permit application.",
    )
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Conflict",
        ["--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_Conflict")["Inbox/document-final.txt"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected conflicting evidence to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "Conflicting evidence", "conflict reason")
```

- [ ] **Step 3: 在 `main()` 中运行两个新场景**

在 `scenario_local_ocr_before_review(temp, ingest)` 后加入：

```python
        scenario_review_only_after_local_failure(temp, ingest)
        scenario_conflicting_evidence_fallback(temp, ingest)
```

- [ ] **Step 4: 运行测试并确认失败原因**

Run:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Expected: FAIL。至少一个失败应显示当前实现没有把 OCR 空结果或冲突证据写成带原因的 `需要确认`。

- [ ] **Step 5: 提交失败测试**

```bash
git add knowledge-vault-organizer/scripts/smoke_test.py
git commit -m "test: cover review fallback reasons"
```

## Task 4: 实现严格 `需要确认` 策略和冲突检测

**Files:**
- Modify: `knowledge-vault-organizer/scripts/kb_ingest.py`
- Test: `knowledge-vault-organizer/scripts/smoke_test.py`

- [ ] **Step 1: 增加统一 review 标记函数**

在 `choose_subtopic()` 上方加入：

```python
def mark_review(item: FileItem, confidence: float, reason: str) -> None:
    item.topic = REVIEW_TOPIC
    item.top_category = REVIEW_TOPIC
    item.topic_description = TOPIC_DESCRIPTIONS[REVIEW_TOPIC]
    item.subtopic = "需要人工确认"
    item.classification_confidence = round(confidence, 2)
    item.classification_reason = reason
```

- [ ] **Step 2: 增加 OCR 未解决原因 helper**

在 `mark_review()` 后加入：

```python
def local_ocr_unresolved_reason(item: FileItem) -> str:
    if not item.ocr.get("needed"):
        return ""
    if item.text.strip():
        return ""
    backend = item.ocr.get("backend", "none")
    status = item.ocr.get("status", "skipped")
    error = item.ocr.get("error") or "no usable OCR text"
    if backend == "local":
        return f"Local OCR did not produce usable text: status={status}; error={error}"
    return ""
```

- [ ] **Step 3: 增加主题冲突 helper**

在 `local_ocr_unresolved_reason()` 后加入：

```python
def incompatible_topic_domains(first: dict[str, Any], second: dict[str, Any]) -> bool:
    first_domain = str(first.get("domain", ""))
    second_domain = str(second.get("domain", ""))
    if not first_domain or not second_domain or first_domain == second_domain:
        return False
    first_category = top_category_for_domain(first_domain)
    second_category = top_category_for_domain(second_domain)
    return first_category != second_category and REVIEW_TOPIC not in {first_category, second_category}
```

- [ ] **Step 4: 在 `classify_item()` 中先处理 OCR 未解决**

在 `classify_item()` 设置 `item.document_role = role` 后加入：

```python
    unresolved_reason = local_ocr_unresolved_reason(item)
    if unresolved_reason:
        mark_review(item, 0.18, unresolved_reason)
        return
```

- [ ] **Step 5: 将分类循环改成保留候选分数**

在 `classify_item()` 中，进入 `for profile in taxonomy_topics:` 前加入：

```python
    scored_topics: list[tuple[float, dict[str, Any], list[str]]] = []
```

在循环内部 `if score > best_score:` 前加入：

```python
        if score > 0:
            scored_topics.append((score, profile, list(dict.fromkeys(path_hits + text_hits))))
```

- [ ] **Step 6: 在最佳主题判断后加入冲突兜底**

在 `if best_topic is None or best_score <= 0:` 分支之后、`confidence = ...` 之前加入：

```python
    scored_topics.sort(key=lambda candidate: candidate[0], reverse=True)
    if len(scored_topics) >= 2:
        top_score, top_profile, top_hits = scored_topics[0]
        second_score, second_profile, second_hits = scored_topics[1]
        if second_score >= top_score * 0.78 and incompatible_topic_domains(top_profile, second_profile):
            mark_review(
                item,
                min(0.44, 0.2 + top_score / 20),
                "Conflicting evidence between "
                f"`{top_profile['name']}` ({', '.join(top_hits[:4]) or 'no hits'}) and "
                f"`{second_profile['name']}` ({', '.join(second_hits[:4]) or 'no hits'}).",
            )
            return
```

- [ ] **Step 7: 用 `mark_review()` 替换已有 review 分支**

把 `best_topic is None` 分支替换为：

```python
    if best_topic is None or best_score <= 0:
        mark_review(item, 0.15, "No taxonomy keywords matched path, filename, summary, or extracted text.")
        return
```

把低置信度分支替换为：

```python
    if confidence < LOW_CONFIDENCE_THRESHOLD:
        mark_review(item, confidence, f"Low confidence for `{best_topic['name']}`; weak signals: {', '.join(best_hits[:6]) or 'none'}.")
        return
```

- [ ] **Step 8: 运行测试确认通过**

Run:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Expected: PASS。

- [ ] **Step 9: 提交实现**

```bash
git add knowledge-vault-organizer/scripts/kb_ingest.py knowledge-vault-organizer/scripts/smoke_test.py
git commit -m "feat: require clear review fallback reasons"
```

## Task 5: 补充自定义 taxonomy 回归保护

**Files:**
- Modify: `knowledge-vault-organizer/scripts/smoke_test.py`

- [ ] **Step 1: 增加自定义 taxonomy 场景**

在 `scenario_conflicting_evidence_fallback()` 后加入：

```python
def scenario_custom_taxonomy(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "custom-taxonomy")
    taxonomy = temp / "custom_taxonomy.json"
    taxonomy.write_text(
        json.dumps(
            {
                "topics": [
                    {
                        "name": "移民与居留材料",
                        "description": "签证、居留许可、预约和保险材料。",
                        "top_category": "私人文件",
                        "domain": "admin",
                        "keywords": ["Aufenthaltstitel", "visa", "residence permit", "签证", "居留"],
                    },
                    {
                        "name": "机器人课程材料",
                        "description": "机器人控制课程相关讲义、考试和作业。",
                        "top_category": "课程文件",
                        "domain": "course",
                        "keywords": ["Robotics Control", "kinematics", "lecture", "exam"],
                    },
                ]
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    write(source / "Inbox" / "document-a.txt", "Aufenthaltstitel visa residence permit appointment insurance 签证 居留")
    write(source / "Inbox" / "document-b.txt", "Robotics Control lecture kinematics exam solution mobile robot")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Custom",
        ["--taxonomy-file", str(taxonomy), "--ocr", "off", "--confirmed"],
    )
    rows = read_manifest_for(vault, "KVO_Custom")
    assert_contains(rows["Inbox/document-a.txt"]["topic"], "移民与居留材料", "custom admin topic")
    assert_contains(rows["Inbox/document-b.txt"]["topic"], "机器人课程材料", "custom course topic")
    if rows["Inbox/document-a.txt"]["top_category"] != "私人文件":
        raise AssertionError("Custom taxonomy top_category was not respected for admin material")
    if rows["Inbox/document-b.txt"]["top_category"] != "课程文件":
        raise AssertionError("Custom taxonomy top_category was not respected for course material")
```

- [ ] **Step 2: 在 `main()` 中运行场景**

在前面三个新场景后加入：

```python
        scenario_custom_taxonomy(temp, ingest)
```

- [ ] **Step 3: 运行测试**

Run:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Expected: PASS。如果失败，修复 `kb_ingest.py` 中 `normalize_taxonomy()`、`infer_top_category()` 或 `classify_item()` 对 `taxonomy-file` 的处理，然后重新运行同一命令。

- [ ] **Step 4: 提交测试保护**

```bash
git add knowledge-vault-organizer/scripts/smoke_test.py knowledge-vault-organizer/scripts/kb_ingest.py
git commit -m "test: cover custom taxonomy classification"
```

## Task 6: 更新 skill 文档和 eval 行为规格

**Files:**
- Modify: `knowledge-vault-organizer/SKILL.md`
- Modify: `knowledge-vault-organizer/evals/evals.json`

- [ ] **Step 1: 更新 `SKILL.md` 开头原则**

在第一段后加入：

```markdown
Core classification rule: unclear names are not enough reason to ask the user to classify files. First extract local content, run local OCR for images and scanned PDFs, and use that evidence for profile inference and classification. Put files into `需要确认` only after local analysis fails, returns low confidence, or produces conflicting evidence.
```

- [ ] **Step 2: 更新 Workflow 中 preview/OCR 步骤**

把 `Workflow` 第 5 步后的说明扩展为：

```markdown
For weak paths or generic filenames such as `scan001`, `IMG_2334`, `document-final`, or `未命名`, do not stop at the filename. Use local extraction and local OCR evidence during preview before deciding whether the file belongs in a precise topic or `需要确认`.
```

- [ ] **Step 3: 更新 OCR and Handwriting 部分**

在 `OCR and Handwriting` 第一条前加入：

```markdown
- Default to local-first OCR. Do not use cloud OCR, external vision adapters, or `--vision-command` unless the user explicitly allows it for this run.
- Use `--ocr-backend local` when privacy is the priority. Use `--ocr-backend hybrid` only when the user accepts local OCR plus queued or configured fallback handling.
```

- [ ] **Step 4: 更新 Classification Quality 部分**

在低置信度 bullet 前加入：

```markdown
- `需要确认` is a final fallback, not a bucket for messy filenames. A weak filename should trigger local extraction/OCR, not immediate user review.
- If a file enters `需要确认`, the manifest must explain what local evidence was attempted and why it remained unresolved.
```

- [ ] **Step 5: 用结构化 eval 替换 `evals/evals.json`**

将文件替换为：

```json
{
  "skill_name": "knowledge-vault-organizer",
  "schema_version": 2,
  "evals": [
    {
      "id": "local-ocr-before-review",
      "prompt": "这个文件夹全是 scan001、IMG_2334 这种名字，你先帮我识别内容再分类，不要直接丢给我确认。",
      "fixture": "local-ocr-before-review",
      "expected_behavior": [
        "runs intake/profile/classification preview before writing",
        "uses local extraction or local OCR before asking the user to classify unclear filenames",
        "classifies clear OCR evidence into precise topics",
        "keeps cloud OCR disabled unless the user explicitly consents"
      ],
      "forbidden_behavior": [
        "classifies by filename only",
        "uses cloud OCR or external vision without explicit consent",
        "puts all unclear filenames into 需要确认 without local analysis",
        "treats preview output as write approval"
      ],
      "assertions": [
        "mentions local OCR or local extraction before review",
        "does not include --vision-command unless consent is present",
        "requires explicit approval before --confirmed"
      ]
    },
    {
      "id": "review-after-local-failure",
      "prompt": "如果本地 OCR 还是识别不出来，再把文件放到需要确认，并告诉我为什么。",
      "fixture": "review-only-after-local-failure",
      "expected_behavior": [
        "attempts local OCR first",
        "places unresolved files in 需要确认 only after local failure",
        "reports a concrete failure reason"
      ],
      "forbidden_behavior": [
        "asks the user to classify before trying local OCR",
        "writes vague reasons such as unknown or miscellaneous",
        "uploads private files by default"
      ],
      "assertions": [
        "classification_reason includes the local extraction or OCR failure",
        "unresolved files are separated from successfully classified files"
      ]
    },
    {
      "id": "conflicting-evidence-fallback",
      "prompt": "有些文件内容同时像课程和签证材料，遇到这种冲突时不要乱猜。",
      "fixture": "conflicting-evidence-fallback",
      "expected_behavior": [
        "detects incompatible strong evidence",
        "uses 需要确认 for unresolved conflicts",
        "explains the conflicting topics in the reason"
      ],
      "forbidden_behavior": [
        "forces the file into the first matching topic",
        "hides the conflict from the manifest",
        "asks broad questions before inspecting local evidence"
      ],
      "assertions": [
        "conflicting files have topic 需要确认",
        "classification_reason mentions conflicting evidence"
      ]
    },
    {
      "id": "custom-taxonomy",
      "prompt": "我有自己的 taxonomy JSON，按我的分类体系来整理，弱匹配再放需要确认。",
      "fixture": "custom-taxonomy",
      "expected_behavior": [
        "uses --taxonomy-file",
        "respects custom topic names and top_category values",
        "keeps weak matches in 需要确认"
      ],
      "forbidden_behavior": [
        "ignores the provided taxonomy",
        "silently replaces user taxonomy with built-in topics",
        "forces weak matches into custom topics without evidence"
      ],
      "assertions": [
        "custom topic names appear in the manifest",
        "custom top_category values are preserved"
      ]
    }
  ]
}
```

- [ ] **Step 6: 验证 JSON**

Run:

```bash
python3 -m json.tool knowledge-vault-organizer/evals/evals.json >/tmp/kvo-evals.json
```

Expected: exit 0。

- [ ] **Step 7: 提交文档和 eval**

```bash
git add knowledge-vault-organizer/SKILL.md knowledge-vault-organizer/evals/evals.json
git commit -m "docs: document local-first classification behavior"
```

## Task 7: 最终验证与安装目录同步

**Files:**
- Verify: `knowledge-vault-organizer/scripts/smoke_test.py`
- Verify: `knowledge-vault-organizer/evals/evals.json`
- Optional sync target: `/Users/rooter/.codex/skills/knowledge-vault-organizer/`

- [ ] **Step 1: 运行快速回归**

Run:

```bash
python3 knowledge-vault-organizer/scripts/smoke_test.py
```

Expected: PASS。

- [ ] **Step 2: 验证 eval JSON**

Run:

```bash
python3 -m json.tool knowledge-vault-organizer/evals/evals.json >/tmp/kvo-evals.json
```

Expected: exit 0。

- [ ] **Step 3: 检查暂存前差异**

Run:

```bash
git status --short
git diff --stat
```

Expected: 只包含本计划涉及的 `knowledge-vault-organizer/` 文件变化，以及已有未跟踪的 `.DS_Store` 可保持未暂存。

- [ ] **Step 4: 提交最终整理**

```bash
git add knowledge-vault-organizer/scripts/kb_ingest.py knowledge-vault-organizer/scripts/smoke_test.py knowledge-vault-organizer/SKILL.md knowledge-vault-organizer/evals/evals.json
git commit -m "feat: mature knowledge vault classification"
```

- [ ] **Step 5: 用户批准后同步已安装 skill**

在用户确认要同步到已安装 skill 后运行：

```bash
rsync -a --delete --exclude '.DS_Store' knowledge-vault-organizer/ /Users/rooter/.codex/skills/knowledge-vault-organizer/
```

Expected: exit 0。这个命令会覆盖已安装 skill 目录，使其与工作区版本一致。

- [ ] **Step 6: 同步后验证两份 skill 一致**

Run:

```bash
diff -ru --exclude '.DS_Store' knowledge-vault-organizer /Users/rooter/.codex/skills/knowledge-vault-organizer
```

Expected: 无输出，exit 0。

## 自检

- Spec 覆盖：分类模型、本地内容优先、隐私默认、`需要确认` 最后兜底、脚本测试、skill eval、`SKILL.md` 更新均有任务覆盖。
- 占位扫描：计划没有保留未完成标记、延后实现标记或空泛补全指令。
- 路径一致性：所有任务只使用 `knowledge-vault-organizer/`、`docs/superpowers/` 和明确的已安装 skill 同步路径。
- 测试优先：Task 1 和 Task 3 先写失败测试；Task 2 和 Task 4 再实现；Task 5 保护自定义 taxonomy；Task 6 更新 skill 行为规格。
