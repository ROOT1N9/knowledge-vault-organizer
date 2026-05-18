#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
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
