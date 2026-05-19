#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(command: list[str]) -> str:
    proc = subprocess.run(command, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise AssertionError(
            "Command failed:\n"
            + " ".join(command)
            + "\nSTDOUT:\n"
            + proc.stdout
            + "\nSTDERR:\n"
            + proc.stderr
        )
    return proc.stdout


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


def write_empty_vision_adapter(root: Path) -> Path:
    adapter = root / "empty_vision_adapter.py"
    adapter.write_text(
        textwrap.dedent(
            r'''
            #!/usr/bin/env python3
            from __future__ import annotations

            import argparse
            from pathlib import Path

            parser = argparse.ArgumentParser()
            parser.add_argument("--input", required=True)
            parser.add_argument("--output", required=True)
            parser.add_argument("--langs", default="eng")
            parser.add_argument("--reason", default="")
            args = parser.parse_args()

            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_text("", encoding="utf-8")
            '''
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    adapter.chmod(0o755)
    return adapter


def write_visa_vision_adapter(root: Path) -> Path:
    adapter = root / "visa_vision_adapter.py"
    adapter.write_text(
        textwrap.dedent(
            r'''
            #!/usr/bin/env python3
            from __future__ import annotations

            import argparse
            from pathlib import Path

            parser = argparse.ArgumentParser()
            parser.add_argument("--input", required=True)
            parser.add_argument("--output", required=True)
            parser.add_argument("--langs", default="eng")
            parser.add_argument("--reason", default="")
            args = parser.parse_args()

            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_text(
                "Aufenthaltstitel visa application residence permit appointment passport insurance 签证 居留 申请",
                encoding="utf-8",
            )
            '''
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    adapter.chmod(0o755)
    return adapter


def make_fixture(root: Path) -> tuple[Path, Path]:
    source = root / "source"
    vault = root / "vault"
    vault.mkdir(parents=True)
    write(
        source / "University" / "Robotics Control" / "Vorlesung mobile robots.txt",
        "Robotics Control course lecture slides about kinematics, localization, and mobile robot planning.",
    )
    write(
        source / "University" / "Robotics Control" / "Klausur Loesung kinematics.txt",
        "Klausur solution for the Robotics Control exam. Includes exercises and answers.",
    )
    write(
        source / "Admin" / "Visa" / "RP Antrag Aufenthalt.txt",
        "Aufenthaltstitel visa application checklist, passport, insurance, appointment, and certificate copies.",
    )
    write(
        source / "Private" / "ID" / "身份证 passport ID card.txt",
        "Personal identity document archive: 身份证, passport, ID card, and residence number reference.",
    )
    write(
        source / "Private" / "Diploma" / "毕业证 degree certificate.txt",
        "Graduation diploma and degree certificate. 毕业证 学位证 学历证书.",
    )
    write(
        source / "Private" / "Photo" / "登记照 headshot.txt",
        "Registration photo and certificate photo archive. 登记照 证件照 portrait headshot.",
    )
    write(
        source / "Career" / "CV" / "Lebenslauf robotics internship.txt",
        "Lebenslauf CV resume for robotics internship applications, portfolio links, and cover letter draft.",
    )
    write(
        source / "Language" / "Japanese" / "JLPT N5 vocabulary.txt",
        "Japanese language study notes for JLPT N5 vocabulary, grammar, reading, and listening practice.",
    )
    write(
        source / "Projects" / "SignalModel" / "simulation results.csv",
        "experiment,dataset,model,evaluation\nbaseline,signal-data,kalman,0.81\n",
    )
    image = source / "GoodNotes" / "Robotics handwritten notes.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    image.write_bytes(b"not-a-real-png; smoke test only")
    return source, vault


def read_manifest(vault: Path) -> dict[str, dict[str, str]]:
    manifest = vault / "KVO_Test" / "90_系统" / "完整文件清单.csv"
    if not manifest.exists():
        raise AssertionError(f"Manifest was not written: {manifest}")
    with manifest.open(newline="", encoding="utf-8") as fh:
        return {row["relative_path"]: row for row in csv.DictReader(fh)}


def assert_contains(value: str, needle: str, label: str) -> None:
    if needle not in value:
        raise AssertionError(f"{label}: expected `{needle}` in `{value}`")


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


def read_state_for(vault: Path, knowledge_folder: str) -> dict[str, Any]:
    state = vault / knowledge_folder / "90_系统" / ".knowledge-vault-state.json"
    if not state.exists():
        raise AssertionError(f"State file was not written: {state}")
    return json.loads(state.read_text(encoding="utf-8"))


def write_hierarchical_taxonomy(root: Path) -> Path:
    taxonomy = root / "hierarchical_taxonomy.json"
    taxonomy.write_text(
        json.dumps(
            {
                "top_level": [
                    {
                        "name": "10_学习文件",
                        "children": [
                            {
                                "name": "10_FAU课程",
                                "children": [
                                    {
                                        "name": "Robotics Control",
                                        "description": "FAU Robotics Control 课程资料。",
                                        "keywords": ["FAU", "Robotics Control", "mobile robot", "kinematics", "Vorlesung"],
                                        "aliases": ["机器人控制"],
                                    }
                                ],
                            },
                            {
                                "name": "20_XUPT本科",
                                "children": [
                                    {
                                        "name": "Mechatronics",
                                        "description": "XUPT 本科机电相关课程。",
                                        "keywords": ["XUPT", "Mechatronic", "component", "本科"],
                                    }
                                ],
                            },
                            {
                                "name": "30_语言学习",
                                "children": [
                                    {
                                        "name": "日语学习",
                                        "description": "日语考试、词汇和语法资料。",
                                        "keywords": ["JLPT", "Japanese", "日语", "vocabulary"],
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "name": "20_工作文件",
                        "children": [
                            {
                                "name": "10_求职简历与作品集",
                                "keywords": ["Lebenslauf", "CV", "resume", "portfolio", "求职", "简历"],
                            }
                        ],
                    },
                    {
                        "name": "30_个人资料",
                        "children": [
                            {
                                "name": "10_行政申请租房证件",
                                "children": [
                                    {
                                        "name": "签证居留与申请办理",
                                        "keywords": ["Aufenthaltstitel", "visa", "residence permit", "Antrag", "签证", "居留"],
                                    }
                                ],
                            }
                        ],
                    },
                ],
                "fallback": {"review_topic": "需要确认"},
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return taxonomy


def scenario_hierarchical_taxonomy_outputs_nested_notes(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "hierarchical-taxonomy-outputs-nested-notes")
    taxonomy = write_hierarchical_taxonomy(temp)
    write(source / "FAU" / "Robotics" / "Vorlesung mobile robot.txt", "FAU Robotics Control Vorlesung mobile robot kinematics lecture.")
    write(source / "XUPT" / "本科" / "Mechatronic component.txt", "XUPT Mechatronic component undergraduate 本科 course notes.")
    write(source / "Language" / "Japanese" / "JLPT N5 vocabulary.txt", "Japanese JLPT N5 vocabulary grammar 日语 词汇.")
    write(source / "Admin" / "Visa" / "Aufenthalt Antrag.txt", "Aufenthaltstitel visa residence permit Antrag passport insurance 签证 居留.")
    write(source / "Career" / "CV" / "Lebenslauf portfolio.txt", "Lebenslauf CV resume portfolio robotics internship.")
    write(source / "Inbox" / "new-unclear-topic.txt", "qzx wubba unrelated weak signal")

    preview = run_ingest(
        ingest,
        source,
        vault,
        "KVO_Hierarchy",
        ["--taxonomy-mode", "custom", "--taxonomy-file", str(taxonomy), "--ocr", "off", "--classification-preview"],
    )
    assert_contains(preview, "当前分级树", "hierarchical preview tree")
    assert_contains(preview, "10_学习文件", "hierarchical preview top level")
    assert_contains(preview, "建议新增类目", "hierarchical preview suggestions")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Hierarchy",
        ["--taxonomy-mode", "custom", "--taxonomy-file", str(taxonomy), "--ocr", "off", "--confirmed"],
    )
    root = vault / "KVO_Hierarchy"
    expected_notes = [
        root / "10_学习文件" / "10_FAU课程" / "Robotics Control.md",
        root / "10_学习文件" / "20_XUPT本科" / "Mechatronics.md",
        root / "10_学习文件" / "30_语言学习" / "日语学习.md",
        root / "20_工作文件" / "10_求职简历与作品集.md",
        root / "30_个人资料" / "10_行政申请租房证件" / "签证居留与申请办理.md",
        root / "90_系统" / "user_taxonomy.json",
    ]
    for note in expected_notes:
        if not note.exists():
            raise AssertionError(f"Expected hierarchical output note: {note}")
    flat_topics = root / "10_主题"
    if flat_topics.exists():
        raise AssertionError(f"Hierarchical taxonomy should not write flat 10_主题 output: {flat_topics}")

    rows = read_manifest_for(vault, "KVO_Hierarchy")
    if rows["Inbox/new-unclear-topic.txt"]["topic"] != "需要确认":
        raise AssertionError(f"Unknown taxonomy item should require review, got {rows['Inbox/new-unclear-topic.txt']['topic']}")
    if rows["FAU/Robotics/Vorlesung mobile robot.txt"]["top_category"] != "10_学习文件":
        raise AssertionError("FAU course did not keep the user taxonomy top level")
    if rows["Career/CV/Lebenslauf portfolio.txt"]["top_category"] != "20_工作文件":
        raise AssertionError("Career file did not keep the user taxonomy top level")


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


def scenario_default_ocr_backend_is_local(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "default-ocr-backend-is-local")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Default_Local",
        [
            "--ocr",
            "auto",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Default_Local")["Inbox/scan001.png"]
    state = read_state_for(vault, "KVO_Default_Local")
    ocr = state["files"]["Inbox/scan001.png"]["ocr"]
    assert_contains(row["topic"], "签证居留", "default local OCR topic")
    if ocr["backend"] != "local":
        raise AssertionError(f"Expected default OCR backend to be local, got {ocr['backend']}")
    if row["ocr_status"] != "ok":
        raise AssertionError(f"Expected default local OCR status ok, got {row['ocr_status']}")


def scenario_default_local_refreshes_old_vision_cache(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "default-local-refreshes-old-vision-cache")
    adapter = write_local_ocr_adapter(temp)
    path = source / "GoodNotes" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Refresh_Old_Vision",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "vision",
            "--confirmed",
        ],
    )
    old_state = read_state_for(vault, "KVO_Refresh_Old_Vision")
    old_ocr = old_state["files"]["GoodNotes/scan001.png"]["ocr"]
    if old_ocr["backend"] != "vision" or old_ocr["status"] != "queued":
        raise AssertionError(f"Expected old run to create queued vision state, got {old_ocr}")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Refresh_Old_Vision",
        [
            "--ocr",
            "auto",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Refresh_Old_Vision")["GoodNotes/scan001.png"]
    state = read_state_for(vault, "KVO_Refresh_Old_Vision")
    ocr = state["files"]["GoodNotes/scan001.png"]["ocr"]
    assert_contains(row["topic"], "签证居留", "refreshed local OCR topic")
    if ocr["backend"] != "local" or ocr["status"] != "ok":
        raise AssertionError(f"Expected default local rerun to refresh old queued vision OCR, got {ocr}")
    stale_queue = vault / "KVO_Refresh_Old_Vision" / "90_系统" / "vision_ocr_queue.jsonl"
    if stale_queue.exists():
        raise AssertionError(f"Expected resolved local rerun to remove stale vision queue: {stale_queue}")


def scenario_local_rerun_ignores_old_vision_text(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "local-rerun-ignores-old-vision-text")
    local_adapter = write_local_ocr_adapter(temp)
    vision_adapter = write_visa_vision_adapter(temp)
    path = source / "Inbox" / "unknown-empty.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Local_Ignores_Old_Vision",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "vision",
            "--vision-command",
            f"{sys.executable} {vision_adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    first_row = read_manifest_for(vault, "KVO_Local_Ignores_Old_Vision")["Inbox/unknown-empty.png"]
    assert_contains(first_row["topic"], "签证居留", "initial vision OCR topic")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Local_Ignores_Old_Vision",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "local",
            "--local-ocr-command",
            f"{sys.executable} {local_adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Local_Ignores_Old_Vision")["Inbox/unknown-empty.png"]
    state = read_state_for(vault, "KVO_Local_Ignores_Old_Vision")
    ocr = state["files"]["Inbox/unknown-empty.png"]["ocr"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected local rerun to ignore old vision text and require review, got {row['topic']}")
    if ocr.get("backend") != "local":
        raise AssertionError(f"Expected local rerun to refresh old vision state, got {ocr}")


def scenario_metadata_no_ocr_does_not_reuse_old_ocr(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "metadata-no-ocr-does-not-reuse-old-ocr")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Metadata_No_OCR",
        [
            "--ocr",
            "auto",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    first_row = read_manifest_for(vault, "KVO_Metadata_No_OCR")["Inbox/scan001.png"]
    assert_contains(first_row["topic"], "签证居留", "initial OCR content topic")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Metadata_No_OCR",
        [
            "--summary-depth",
            "metadata",
            "--ocr",
            "off",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Metadata_No_OCR")["Inbox/scan001.png"]
    state = read_state_for(vault, "KVO_Metadata_No_OCR")
    record = state["files"]["Inbox/scan001.png"]
    if "签证居留" in row["topic"]:
        raise AssertionError(f"Metadata/no-OCR rerun reused old OCR-derived topic: {row['topic']}")
    if row["topic"] != "需要确认":
        raise AssertionError(f"Metadata/no-OCR rerun classified generic image without evidence: {row['topic']}")
    if record["text_source"] != "none":
        raise AssertionError(f"Metadata/no-OCR rerun reused old text source: {record['text_source']}")
    if record["ocr"].get("status") != "skipped" or record["ocr"].get("needed"):
        raise AssertionError(f"Metadata/no-OCR rerun reused old OCR state: {record['ocr']}")


def scenario_ocr_off_generic_image_requires_review(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "ocr-off-generic-image-requires-review")
    path = source / "Inbox" / "IMG_0001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_OCR_Off_Generic_Image",
        ["--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_OCR_Off_Generic_Image")["Inbox/IMG_0001.png"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected OCR-off generic image to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "No reliable", "OCR-off generic image reason")


def scenario_ocr_off_generic_pdf_requires_review(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "ocr-off-generic-pdf-requires-review")
    path = source / "Inbox" / "scan001.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"%PDF-1.4\n% empty smoke fixture\n")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_OCR_Off_Generic_PDF",
        ["--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_OCR_Off_Generic_PDF")["Inbox/scan001.pdf"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected OCR-off generic PDF to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "No reliable", "OCR-off generic PDF reason")


def scenario_ocr_off_empty_scan_text_requires_review(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "ocr-off-empty-scan-text-requires-review")
    path = source / "Inbox" / "scan001.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_OCR_Off_Empty_Scan_Text",
        ["--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_OCR_Off_Empty_Scan_Text")["Inbox/scan001.txt"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected OCR-off empty scan-like text file to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "No reliable", "OCR-off empty scan-like text reason")


def scenario_gb18030_text_classifies_locally(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "gb18030-text-classifies-locally")
    path = source / "Inbox" / "材料.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("签证 居留 申请 保险 证明".encode("gb18030"))
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_GB18030_Text",
        ["--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_GB18030_Text")["Inbox/材料.txt"]
    assert_contains(row["topic"], "签证居留", "GB18030 Chinese text topic")
    if row["topic"] == "需要确认":
        raise AssertionError("GB18030 Chinese text was not decoded into usable local evidence")


def scenario_cached_low_confidence_refreshes_for_hybrid_preview(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "cached-low-confidence-refreshes-for-hybrid-preview")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Cached_Low_Confidence",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "local",
            "--ocr-min-confidence",
            "99",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    preview = run_ingest(
        ingest,
        source,
        vault,
        "KVO_Cached_Low_Confidence",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "hybrid",
            "--ocr-min-confidence",
            "99",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--classification-preview",
        ],
    )
    assert_contains(preview, "OCR candidates planned: 1", "cached low confidence OCR refresh")
    assert_contains(preview, "Vision/handwriting queue planned: 1", "cached low confidence fallback queue")


def scenario_hybrid_consumes_filled_vision_cache(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "hybrid-consumes-filled-vision-cache")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")
    common = [
        "--ocr",
        "auto",
        "--ocr-backend",
        "hybrid",
        "--ocr-min-confidence",
        "99",
        "--local-ocr-command",
        f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
        "--confirmed",
    ]
    run_ingest(ingest, source, vault, "KVO_Hybrid_Filled_Vision_Cache", common)
    queue_path = vault / "KVO_Hybrid_Filled_Vision_Cache" / "90_系统" / "vision_ocr_queue.jsonl"
    if not queue_path.exists():
        raise AssertionError("Expected hybrid run to write a vision OCR queue")
    entries = [json.loads(line) for line in queue_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(entries) != 1:
        raise AssertionError(f"Expected one queued vision OCR entry, got {len(entries)}")
    target_cache = Path(entries[0]["target_cache"])
    target_cache.parent.mkdir(parents=True, exist_ok=True)
    target_cache.write_text(
        "Aufenthaltstitel visa application residence permit appointment passport insurance 签证 居留 申请",
        encoding="utf-8",
    )

    run_ingest(ingest, source, vault, "KVO_Hybrid_Filled_Vision_Cache", common)
    row = read_manifest_for(vault, "KVO_Hybrid_Filled_Vision_Cache")["Inbox/scan001.png"]
    assert_contains(row["topic"], "签证居留", "filled vision cache topic")
    state = read_state_for(vault, "KVO_Hybrid_Filled_Vision_Cache")
    ocr = state["files"]["Inbox/scan001.png"]["ocr"]
    if ocr.get("fallback_status") != "ok":
        raise AssertionError(f"Expected filled vision cache to be consumed as fallback ok, got {ocr}")
    if queue_path.exists():
        raise AssertionError(f"Expected consumed vision cache rerun to remove queue: {queue_path}")


def scenario_hybrid_preview_plans_fallback(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "hybrid-preview-plans-fallback")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "unknown-empty.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")

    preview = run_ingest(
        ingest,
        source,
        vault,
        "KVO_Hybrid_Preview",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "hybrid",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--classification-preview",
        ],
    )
    assert_contains(preview, "Vision/handwriting queue planned: 1", "hybrid preview fallback queue")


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


def scenario_weak_extracted_text_requires_review(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "weak-extracted-text-requires-review")
    write(source / "Inbox" / "document-final.txt", "zxqv wubba qqq rrr")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Weak_Text",
        ["--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_Weak_Text")["Inbox/document-final.txt"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected weak extracted text to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "No reliable", "weak evidence reason")


def scenario_low_confidence_local_ocr_requires_review(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "low-confidence-local-ocr-requires-review")
    adapter = write_local_ocr_adapter(temp)
    path = source / "Inbox" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Low_Confidence_OCR",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "local",
            "--ocr-min-confidence",
            "99",
            "--local-ocr-command",
            f"{sys.executable} {adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Low_Confidence_OCR")["Inbox/scan001.png"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected low-confidence local OCR to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "low confidence", "low confidence OCR reason")


def scenario_empty_vision_fallback_does_not_rescue_low_confidence_ocr(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "empty-vision-fallback-low-confidence")
    local_adapter = write_local_ocr_adapter(temp)
    vision_adapter = write_empty_vision_adapter(temp)
    path = source / "Inbox" / "scan001.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture-image-bytes")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Empty_Vision_Fallback",
        [
            "--ocr",
            "auto",
            "--ocr-backend",
            "hybrid",
            "--ocr-min-confidence",
            "99",
            "--local-ocr-command",
            f"{sys.executable} {local_adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--vision-command",
            f"{sys.executable} {vision_adapter} --input {{input}} --output {{output}} --langs {{langs}} --reason {{reason}}",
            "--confirmed",
        ],
    )
    row = read_manifest_for(vault, "KVO_Empty_Vision_Fallback")["Inbox/scan001.png"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected empty vision fallback to keep low-confidence OCR in review, got {row['topic']}")
    assert_contains(row["classification_reason"], "low confidence", "empty fallback low confidence reason")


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
                        "top_category": "移民事务",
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
    if rows["Inbox/document-a.txt"]["top_category"] != "移民事务":
        raise AssertionError("Custom taxonomy non-built-in top_category was not respected for admin material")
    if rows["Inbox/document-b.txt"]["top_category"] != "课程文件":
        raise AssertionError("Custom taxonomy top_category was not respected for course material")


def scenario_custom_taxonomy_conflict_without_domains(temp: Path, ingest: Path) -> None:
    source, vault = scenario_root(temp, "custom-taxonomy-conflict-without-domains")
    taxonomy = temp / "custom_taxonomy_conflict.json"
    taxonomy.write_text(
        json.dumps(
            {
                "topics": [
                    {
                        "name": "Topic Alpha",
                        "description": "Alpha category materials.",
                        "top_category": "AlphaCat",
                        "keywords": ["alpha-signal", "alpha-evidence"],
                    },
                    {
                        "name": "Topic Beta",
                        "description": "Beta category materials.",
                        "top_category": "BetaCat",
                        "keywords": ["beta-signal", "beta-evidence"],
                    },
                ]
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    write(source / "Inbox" / "mixed-custom.txt", "alpha-signal alpha-evidence beta-signal beta-evidence")
    run_ingest(
        ingest,
        source,
        vault,
        "KVO_Custom_Conflict",
        ["--taxonomy-file", str(taxonomy), "--ocr", "off", "--confirmed"],
    )
    row = read_manifest_for(vault, "KVO_Custom_Conflict")["Inbox/mixed-custom.txt"]
    if row["topic"] != "需要确认":
        raise AssertionError(f"Expected conflicting custom top categories to require review, got {row['topic']}")
    assert_contains(row["classification_reason"], "Conflicting evidence", "custom taxonomy conflict reason")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a deterministic smoke test for knowledge-vault-organizer.")
    parser.add_argument("--keep", action="store_true", help="Keep the temporary fixture folder for inspection.")
    args = parser.parse_args()

    skill_dir = Path(__file__).resolve().parents[1]
    ingest = skill_dir / "scripts" / "kb_ingest.py"
    temp = Path(tempfile.mkdtemp(prefix="kvo-smoke-"))
    try:
        source, vault = make_fixture(temp)
        base = [
            sys.executable,
            str(ingest),
            "--source",
            str(source),
            "--vault",
            str(vault),
            "--knowledge-folder",
            "KVO_Test",
            "--ocr",
            "off",
        ]

        profile_preview = run([*base, "--profile-preview"])
        if "推断用户画像" not in profile_preview or "建议主题" not in profile_preview:
            raise AssertionError("Profile preview did not include the inferred profile and suggested topics.")

        classification_preview = run([*base, "--classification-preview"])
        if "Robotics Control" not in classification_preview or "签证居留" not in classification_preview or "个人证件" not in classification_preview:
            raise AssertionError("Classification preview did not show the expected precise topics.")

        run([*base, "--confirmed"])
        rows = read_manifest(vault)
        topics = {row["topic"] for row in rows.values()}
        if len(topics) < 5:
            raise AssertionError(f"Expected at least 5 precise topics, got: {sorted(topics)}")

        assert_contains(rows["University/Robotics Control/Vorlesung mobile robots.txt"]["topic"], "Robotics Control", "course topic")
        assert_contains(rows["Admin/Visa/RP Antrag Aufenthalt.txt"]["topic"], "签证居留", "admin topic")
        assert_contains(rows["Career/CV/Lebenslauf robotics internship.txt"]["topic"], "求职简历", "career topic")
        assert_contains(rows["Language/Japanese/JLPT N5 vocabulary.txt"]["topic"], "日语", "language topic")
        assert_contains(rows["Projects/SignalModel/simulation results.csv"]["topic"], "SignalModel", "project topic")
        assert_contains(rows["Private/ID/身份证 passport ID card.txt"]["topic"], "个人证件", "private ID topic")
        assert_contains(rows["Private/Diploma/毕业证 degree certificate.txt"]["topic"], "学历证书", "private diploma topic")
        assert_contains(rows["Private/Photo/登记照 headshot.txt"]["topic"], "登记照", "private photo topic")

        expected_categories = {
            "University/Robotics Control/Vorlesung mobile robots.txt": "课程文件",
            "Career/CV/Lebenslauf robotics internship.txt": "工作",
            "Private/ID/身份证 passport ID card.txt": "私人文件",
        }
        for rel, expected_category in expected_categories.items():
            if rows[rel]["top_category"] != expected_category:
                raise AssertionError(f"{rel}: expected top category {expected_category}, got {rows[rel]['top_category']}")

        state_path = vault / "KVO_Test" / "90_系统" / ".knowledge-vault-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        personas = [persona["name"] for persona in state.get("profile", {}).get("personas", [])]
        if not {"学生/课程学习者", "求职/职业发展"}.intersection(personas):
            raise AssertionError(f"Expected useful personas in profile, got: {personas}")

        scenario_hierarchical_taxonomy_outputs_nested_notes(temp, ingest)
        scenario_local_ocr_before_review(temp, ingest)
        scenario_default_ocr_backend_is_local(temp, ingest)
        scenario_default_local_refreshes_old_vision_cache(temp, ingest)
        scenario_local_rerun_ignores_old_vision_text(temp, ingest)
        scenario_metadata_no_ocr_does_not_reuse_old_ocr(temp, ingest)
        scenario_ocr_off_generic_image_requires_review(temp, ingest)
        scenario_ocr_off_generic_pdf_requires_review(temp, ingest)
        scenario_ocr_off_empty_scan_text_requires_review(temp, ingest)
        scenario_gb18030_text_classifies_locally(temp, ingest)
        scenario_cached_low_confidence_refreshes_for_hybrid_preview(temp, ingest)
        scenario_hybrid_consumes_filled_vision_cache(temp, ingest)
        scenario_hybrid_preview_plans_fallback(temp, ingest)
        scenario_review_only_after_local_failure(temp, ingest)
        scenario_conflicting_evidence_fallback(temp, ingest)
        scenario_weak_extracted_text_requires_review(temp, ingest)
        scenario_low_confidence_local_ocr_requires_review(temp, ingest)
        scenario_empty_vision_fallback_does_not_rescue_low_confidence_ocr(temp, ingest)
        scenario_custom_taxonomy(temp, ingest)
        scenario_custom_taxonomy_conflict_without_domains(temp, ingest)

        print("[PASS] knowledge-vault-organizer smoke test")
        print(f"Fixture: {temp}")
        print("Topics: " + ", ".join(sorted(topics)))
        return 0
    finally:
        if args.keep:
            print(f"Kept fixture: {temp}")
        else:
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
