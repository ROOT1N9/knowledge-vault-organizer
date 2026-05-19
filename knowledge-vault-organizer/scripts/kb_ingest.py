#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote


VERSION = 1
AUTO_BEGIN = "<!-- KVO:BEGIN AUTO -->"
AUTO_END = "<!-- KVO:END AUTO -->"

TEXT_EXTS = {"txt", "md", "csv", "tsv", "json", "yaml", "yml", "log", "tex"}
DOC_EXTS = {"pdf", "docx", "rtf"}
IMAGE_EXTS = {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp", "heic", "heif"}
LOCAL_IMAGE_EXTS = {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"}
CODE_DATA_EXTS = {
    "py", "ipynb", "js", "ts", "java", "c", "cpp", "h", "hpp", "m", "mlx", "mat",
    "csv", "tsv", "xlsx", "xls", "json", "xml", "yaml", "yml", "sql", "npz", "npy",
}
ARCHIVE_EXTS = {"zip", "rar", "7z", "tar", "gz", "bz2", "xz"}
IGNORED_NAMES = {".DS_Store", "Thumbs.db"}
IGNORED_DIRS = {".git", ".svn", ".hg", "__pycache__", "node_modules", ".obsidian"}

HANDWRITING_HINTS = [
    "goodnotes", "handwritten", "handwriting", "whiteboard", "notebook", "scan",
    "扫描", "手写", "笔记", "草稿", "白板", "手帳", "ノート",
]

KIND_ORDER = [
    "考试真题与模拟",
    "练习与作业",
    "答案与解答",
    "讲义与教材",
    "手写笔记",
    "扫描与图片",
    "报告与文档",
    "代码与数据",
    "压缩包",
    "其他",
]

REVIEW_TOPIC = "需要确认"
LOW_CONFIDENCE_THRESHOLD = 0.45
TOP_CATEGORY_COURSE = "课程文件"
TOP_CATEGORY_WORK = "工作"
TOP_CATEGORY_PRIVATE = "私人文件"
TOP_CATEGORIES = [TOP_CATEGORY_COURSE, TOP_CATEGORY_WORK, TOP_CATEGORY_PRIVATE, REVIEW_TOPIC]

BUILTIN_TOPICS = [
    {
        "name": "课程学习",
        "description": "课程讲义、教材、考试、作业、实验和复习材料。",
        "keywords": [
            "course", "lecture", "vorlesung", "skript", "slides", "exam", "klausur", "uebung",
            "übung", "assignment", "exercise", "homework", "lab", "tutorial", "semester",
            "课程", "讲义", "课件", "教材", "考试", "作业", "练习", "实验", "复习",
        ],
    },
    {
        "name": "研究项目",
        "description": "论文、报告、项目材料、实验记录、研究数据和技术方案。",
        "keywords": [
            "research", "paper", "thesis", "report", "project", "proposal", "experiment",
            "dataset", "method", "evaluation", "model", "simulation", "论文", "研究",
            "报告", "项目", "实验", "数据集", "仿真", "模型",
        ],
    },
    {
        "name": "行政申请与证件",
        "description": "签证、租房、申请、合同、证件、成绩单和学历证明。",
        "keywords": [
            "visa", "miet", "rent", "contract", "antrag", "application", "certificate",
            "zeugnis", "noten", "transcript", "passport", "residence", "aufenthalt", "insurance", "租房", "签证",
            "申请", "合同", "证件", "成绩", "学历", "保险", "证明",
        ],
    },
    {
        "name": "个人职业材料",
        "description": "简历、作品集、求职、个人陈述和职业发展材料。",
        "keywords": [
            "cv", "resume", "lebenslauf", "portfolio", "cover letter", "motivation",
            "internship", "job", "career", "简历", "求职", "作品集", "实习", "职业",
            "个人陈述",
        ],
    },
    {
        "name": "语言学习",
        "description": "语言考试、词汇、语法、听说读写训练和学习资料。",
        "keywords": [
            "language", "german", "japanese", "english", "goethe", "dsh", "toefl", "ielts",
            "b1", "b2", "c1", "vocabulary", "grammar", "德语", "日语", "英语", "语言",
            "词汇", "语法", "听力", "口语", "阅读", "写作", "德福",
        ],
    },
    {
        "name": "代码数据与实验",
        "description": "代码、脚本、数据文件、模型文件、实验输出和可复现实验资产。",
        "keywords": [
            "code", "script", "python", "matlab", "notebook", "dataset", "data", "csv",
            "json", "model", "log", "simulation", "代码", "脚本", "数据", "模型",
            "日志", "实验输出",
        ],
    },
    {
        "name": "手写扫描与灵感笔记",
        "description": "手写笔记、扫描件、白板、草稿、截图和待 OCR 的视觉材料。",
        "keywords": [
            "goodnotes", "handwritten", "handwriting", "notebook", "scan", "whiteboard",
            "draft", "screenshot", "扫描", "手写", "笔记", "草稿", "白板", "截图",
        ],
    },
    {
        "name": "归档包与待拆解材料",
        "description": "压缩包、导出包和还需要解包或人工确认的大块材料。",
        "keywords": [
            "archive", "zip", "rar", "7z", "export", "backup", "压缩", "归档", "备份",
            "导出",
        ],
    },
]

TOPIC_DESCRIPTIONS = {topic["name"]: topic["description"] for topic in BUILTIN_TOPICS}
TOPIC_DESCRIPTIONS[REVIEW_TOPIC] = "分类置信度较低、缺少可读内容或需要用户确认归属的材料。"

GENERIC_PATH_PARTS = {
    "archive", "archives", "backup", "backups", "desktop", "document", "documents",
    "download", "downloads", "export", "exports", "file", "files", "folder",
    "goodnotes", "import", "imports", "inbox", "material", "materials", "misc",
    "notes", "old", "scan", "scans", "source", "sources", "temp", "tmp",
    "todo", "unsorted", "vault", "work", "资料", "材料", "文件", "文档", "整理",
    "归档", "备份", "导出", "导入", "下载", "桌面", "扫描", "笔记", "杂项",
    "其他", "其它", "未整理", "待整理", "旧", "新",
}

PROFILE_DIMENSIONS = [
    {
        "name": "学生/课程学习者",
        "keywords": [
            "course", "lecture", "slides", "skript", "vorlesung", "semester",
            "exam", "klausur", "uebung", "übung", "assignment", "homework",
            "lab", "tutorial", "课程", "课堂", "讲义", "课件", "考试", "作业",
            "练习", "实验", "复习", "教材",
        ],
    },
    {
        "name": "研究/工程项目参与者",
        "keywords": [
            "research", "paper", "thesis", "report", "project", "proposal",
            "experiment", "dataset", "simulation", "model", "evaluation",
            "prototype", "论文", "研究", "报告", "项目", "实验", "数据集",
            "仿真", "模型", "原型",
        ],
    },
    {
        "name": "代码/数据工作者",
        "keywords": [
            "code", "script", "python", "matlab", "notebook", "dataset", "data",
            "csv", "json", "sql", "model", "log", "代码", "脚本", "数据",
            "日志", "实验输出",
        ],
    },
    {
        "name": "跨国生活/行政办理",
        "keywords": [
            "visa", "passport", "miet", "rent", "contract", "antrag", "resident",
            "residence", "insurance", "certificate", "transcript", "zeugnis",
            "noten", "签证", "护照", "居留", "租房", "合同", "申请", "保险",
            "证件", "证明", "成绩单", "学历",
        ],
    },
    {
        "name": "求职/职业发展",
        "keywords": [
            "cv", "resume", "lebenslauf", "portfolio", "cover letter",
            "motivation", "internship", "job", "career", "interview",
            "简历", "求职", "作品集", "实习", "职业", "面试", "个人陈述",
        ],
    },
    {
        "name": "语言学习者",
        "keywords": [
            "language", "german", "deutsch", "japanese", "english", "goethe",
            "dsh", "toefl", "ielts", "jlpt", "b1", "b2", "c1", "vocabulary",
            "grammar", "德语", "日语", "英语", "语言", "词汇", "语法",
            "听力", "口语", "阅读", "写作", "德福",
        ],
    },
    {
        "name": "财务/税务管理者",
        "keywords": [
            "tax", "steuer", "invoice", "rechnung", "bank", "statement",
            "budget", "finance", "receipt", "税", "税务", "发票", "银行",
            "账单", "预算", "收据", "报销",
        ],
    },
    {
        "name": "医疗/健康资料管理者",
        "keywords": [
            "health", "medical", "doctor", "arzt", "hospital", "diagnosis",
            "prescription", "vaccine", "insurance", "医疗", "健康", "医生",
            "医院", "诊断", "处方", "疫苗", "医保",
        ],
    },
    {
        "name": "创作/媒体整理者",
        "keywords": [
            "photo", "video", "audio", "design", "figma", "psd", "illustrator",
            "camera", "portfolio", "照片", "视频", "音频", "设计", "素材",
            "剪辑", "作品",
        ],
    },
    {
        "name": "私人档案管理者",
        "keywords": [
            "id", "identity", "passport", "diploma", "degree", "graduation",
            "portrait", "photo", "headshot", "certificate photo", "身份证",
            "护照", "户口", "出生证明", "毕业证", "学位证", "证书", "登记照",
            "证件照", "照片", "个人证件", "个人档案",
        ],
    },
]

DOMAIN_HINTS = {
    "course": {
        "description": "围绕具体课程、考试、作业、讲义和复习材料形成的学习主题。",
        "suffix": "课程学习",
        "keywords": PROFILE_DIMENSIONS[0]["keywords"],
    },
    "research": {
        "description": "围绕论文、报告、实验、项目代码和数据形成的研究/工程项目主题。",
        "suffix": "研究项目",
        "keywords": PROFILE_DIMENSIONS[1]["keywords"],
    },
    "code_data": {
        "description": "代码、脚本、数据、模型文件和实验输出。",
        "suffix": "代码与数据",
        "keywords": PROFILE_DIMENSIONS[2]["keywords"],
    },
    "admin": {
        "description": "签证、居留、租房、合同、保险、证件、成绩单等行政办理材料。",
        "suffix": "行政申请与证件",
        "keywords": PROFILE_DIMENSIONS[3]["keywords"],
    },
    "private": {
        "description": "身份证、护照、毕业证、学位证、登记照、证件照和其他个人档案。",
        "suffix": "私人文件",
        "keywords": PROFILE_DIMENSIONS[9]["keywords"],
    },
    "career": {
        "description": "简历、作品集、求职、实习、面试和职业发展材料。",
        "suffix": "职业发展材料",
        "keywords": PROFILE_DIMENSIONS[4]["keywords"],
    },
    "language": {
        "description": "语言考试、词汇、语法、听说读写训练和学习资料。",
        "suffix": "语言学习",
        "keywords": PROFILE_DIMENSIONS[5]["keywords"],
    },
    "finance": {
        "description": "银行、账单、税务、发票、预算和报销材料。",
        "suffix": "财务税务",
        "keywords": PROFILE_DIMENSIONS[6]["keywords"],
    },
    "health": {
        "description": "医疗、健康、诊断、处方、疫苗和医保材料。",
        "suffix": "医疗健康",
        "keywords": PROFILE_DIMENSIONS[7]["keywords"],
    },
    "creative": {
        "description": "图片、视频、音频、设计源文件和作品素材。",
        "suffix": "创作媒体",
        "keywords": PROFILE_DIMENSIONS[8]["keywords"],
    },
    "visual_notes": {
        "description": "手写笔记、扫描件、白板、草稿、截图和待 OCR 的视觉材料。",
        "suffix": "手写扫描",
        "keywords": BUILTIN_TOPICS[6]["keywords"],
    },
    "archive": {
        "description": "压缩包、导出包和需要后续拆解的大块材料。",
        "suffix": "归档包",
        "keywords": BUILTIN_TOPICS[7]["keywords"],
    },
    "general": {
        "description": "无法稳定归入更具体生活/工作场景的综合资料。",
        "suffix": "资料",
        "keywords": [],
    },
}

DOMAIN_TOP_CATEGORY = {
    "course": TOP_CATEGORY_COURSE,
    "language": TOP_CATEGORY_COURSE,
    "research": TOP_CATEGORY_WORK,
    "code_data": TOP_CATEGORY_WORK,
    "career": TOP_CATEGORY_WORK,
    "creative": TOP_CATEGORY_WORK,
    "admin": TOP_CATEGORY_PRIVATE,
    "private": TOP_CATEGORY_PRIVATE,
    "finance": TOP_CATEGORY_PRIVATE,
    "health": TOP_CATEGORY_PRIVATE,
    "visual_notes": TOP_CATEGORY_PRIVATE,
    "archive": TOP_CATEGORY_PRIVATE,
    "general": REVIEW_TOPIC,
}

BUILTIN_TOPIC_DOMAINS = {
    "课程学习": "course",
    "研究项目": "research",
    "行政申请与证件": "admin",
    "个人职业材料": "career",
    "语言学习": "language",
    "代码数据与实验": "code_data",
    "手写扫描与灵感笔记": "visual_notes",
    "归档包与待拆解材料": "archive",
}

UNIVERSAL_SUBTOPICS = [
    {"name": "入口与总览", "keywords": ["overview", "index", "readme", "summary", "总览", "目录", "入口"]},
    {"name": "讲义教材", "keywords": ["lecture", "slides", "skript", "vorlesung", "book", "教材", "讲义", "课件"]},
    {"name": "考试复习", "keywords": ["exam", "klausur", "test", "mock", "probeklausur", "考试", "考卷", "复习"]},
    {"name": "作业练习", "keywords": ["exercise", "assignment", "homework", "uebung", "übung", "作业", "练习"]},
    {"name": "答案解法", "keywords": ["solution", "answer", "lösung", "loesung", "答案", "解答"]},
    {"name": "代码数据", "keywords": ["code", "script", "dataset", "data", "csv", "json", "代码", "脚本", "数据"]},
    {"name": "行政证明", "keywords": ["certificate", "contract", "antrag", "visa", "合同", "证明", "申请", "签证"]},
    {"name": "手写/OCR", "keywords": ["goodnotes", "handwritten", "scan", "扫描", "手写", "白板", "截图"]},
]


@dataclass
class FileItem:
    path: Path
    rel: str
    name: str
    ext: str
    size: int
    mtime_ns: int
    digest: str | None
    topic: str
    kind: str
    top_category: str = REVIEW_TOPIC
    folder_topic: str = ""
    subtopic: str = ""
    document_role: str = ""
    classification_confidence: float = 0.0
    classification_reason: str = ""
    topic_description: str = ""
    topic_path: list[str] = field(default_factory=list)
    link: str = ""
    storage_path: str = ""
    text: str = ""
    summary: str = ""
    keywords: list[str] = field(default_factory=list)
    text_source: str = "none"
    ocr: dict[str, Any] = field(default_factory=dict)
    changed: bool = True


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def slug(text: str) -> str:
    value = norm(text)
    value = re.sub(r"[\\/:*?\"<>|#^\[\]\n\r\t]+", "-", value)
    return value.strip(" .") or "未命名"


def md_escape(text: str) -> str:
    return text.replace("[", "\\[").replace("]", "\\]").replace("|", "\\|")


def wiki(target: str, label: str | None = None) -> str:
    if label and label != target:
        return f"[[{target}|{label}]]"
    return f"[[{target}]]"


def file_url(path: Path) -> str:
    return "file://" + quote(str(path.resolve()), safe="/:")


def md_file_link(target: str, label: str) -> str:
    return f"[{md_escape(label)}]({target})"


def size_human(size: int) -> str:
    value = float(size)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_read_text(path: Path, max_bytes: int = 2_000_000) -> str:
    data = path.read_bytes()[:max_bytes]
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            pass
    for encoding in ["utf-8", "gb18030"]:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def sha256_file(path: Path, size_limit_mb: int) -> str | None:
    if size_limit_mb >= 0 and path.stat().st_size > size_limit_mb * 1024 * 1024:
        return None
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def state_signature(item: FileItem) -> dict[str, Any]:
    return {"size": item.size, "mtime_ns": item.mtime_ns, "sha256": item.digest}


def same_signature(item: FileItem, previous: dict[str, Any] | None) -> bool:
    if not previous:
        return False
    return (
        previous.get("size") == item.size
        and previous.get("mtime_ns") == item.mtime_ns
        and previous.get("sha256") == item.digest
    )


def classify_topic(rel: str, ext: str) -> str:
    lower = rel.lower()
    parts = Path(rel).parts
    if len(parts) > 1 and not parts[0].startswith("."):
        return slug(parts[0])
    if any(k in rel for k in ["德语", "日语", "语言", "德福", "DSH"]) or any(k in lower for k in ["goethe", "language", "japanese", "german"]):
        return "语言学习"
    if any(k in lower for k in ["course", "lecture", "exam", "uebung", "übung", "klausur", "fau", "xupt"]) or any(k in rel for k in ["课程", "考试", "作业", "讲义"]):
        return "课程学习"
    if any(k in lower for k in ["cv", "resume", "miet", "visa", "application", "noten", "certificate", "contract"]) or any(k in rel for k in ["简历", "租房", "签证", "申请", "证件", "成绩", "合同"]):
        return "行政个人"
    if any(k in lower for k in ["paper", "research", "report", "project", "dataset"]) or any(k in rel for k in ["论文", "研究", "报告", "项目", "数据集"]):
        return "研究项目"
    if ext in IMAGE_EXTS:
        return "图片与扫描"
    if ext in CODE_DATA_EXTS:
        return "代码与数据"
    if ext in ARCHIVE_EXTS:
        return "压缩归档"
    return "未分类"


def classify_kind(rel: str, ext: str) -> str:
    lower = rel.lower()
    if ext in ARCHIVE_EXTS:
        return "压缩包"
    if ext in IMAGE_EXTS:
        if has_handwriting_hint(rel):
            return "手写笔记"
        return "扫描与图片"
    if ext in CODE_DATA_EXTS:
        return "代码与数据"
    if any(k in lower for k in ["klausur", "probeklausur", "altklausur", "exam", "mock", "test"]) or any(k in rel for k in ["试题", "考卷", "考试"]):
        return "考试真题与模拟"
    if any(k in lower for k in ["loesung", "lösung", "solution", "answer"]) or any(k in rel for k in ["答案", "解答"]):
        return "答案与解答"
    if any(k in lower for k in ["uebung", "übung", "exercise", "tutorium", "assignment", "lab"]) or any(k in rel for k in ["作业", "练习"]):
        return "练习与作业"
    if any(k in lower for k in ["skript", "script", "lecture", "vorlesung", "slides"]) or any(k in rel for k in ["教材", "讲义", "课件"]):
        return "讲义与教材"
    if has_handwriting_hint(rel):
        return "手写笔记"
    if ext in DOC_EXTS or ext in TEXT_EXTS:
        return "报告与文档"
    return "其他"


def has_handwriting_hint(text: str) -> bool:
    lower = text.lower()
    return any(hint in lower or hint in text for hint in HANDWRITING_HINTS)


def iter_source_files(source: Path) -> list[Path]:
    files: list[Path] = []
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        if path.name in IGNORED_NAMES or path.name.startswith("."):
            continue
        rel_parts = path.relative_to(source).parts
        if any(part.startswith(".") or part in IGNORED_DIRS for part in rel_parts):
            continue
        files.append(path)
    return sorted(files, key=lambda p: p.relative_to(source).as_posix().lower())


def collect(source: Path, hash_size_limit_mb: int) -> list[FileItem]:
    items: list[FileItem] = []
    for path in iter_source_files(source):
        stat = path.stat()
        rel = path.relative_to(source).as_posix()
        ext = path.suffix.lower().lstrip(".") or "[no extension]"
        digest = sha256_file(path, hash_size_limit_mb)
        folder_topic = classify_topic(rel, ext)
        items.append(
            FileItem(
                path=path,
                rel=rel,
                name=norm(path.name),
                ext=ext,
                size=stat.st_size,
                mtime_ns=stat.st_mtime_ns,
                digest=digest,
                topic=folder_topic,
                kind=classify_kind(rel, ext),
                folder_topic=folder_topic,
            )
        )
    return items


def extract_docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as docx:
            names = [name for name in docx.namelist() if name.startswith("word/") and name.endswith(".xml")]
            texts: list[str] = []
            for name in names:
                xml = docx.read(name).decode("utf-8", errors="replace")
                xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
                xml = re.sub(r"</w:p>", "\n", xml)
                plain = re.sub(r"<[^>]+>", "", xml)
                texts.append(html.unescape(plain))
            return "\n".join(texts)
    except Exception:
        return ""


def extract_pdf_text(path: Path, max_pages: int) -> tuple[str, int | None]:
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception:
        return "", None
    try:
        reader = PdfReader(str(path))
        page_count = len(reader.pages)
        texts = []
        for page in reader.pages[:max_pages]:
            texts.append(page.extract_text() or "")
        return "\n".join(texts), page_count
    except Exception:
        return "", None


def extract_text(path: Path, ext: str, max_pages: int) -> tuple[str, dict[str, Any]]:
    if ext in TEXT_EXTS:
        return safe_read_text(path), {"extractor": "plain-text"}
    if ext == "docx":
        return extract_docx_text(path), {"extractor": "docx-xml"}
    if ext == "pdf":
        text, page_count = extract_pdf_text(path, max_pages)
        return text, {"extractor": "pypdf", "page_count": page_count}
    return "", {"extractor": "none"}


def detect_languages(path_text: str, sample_text: str, explicit: str) -> str:
    if explicit != "auto":
        return explicit
    combined = f"{path_text}\n{sample_text[:2000]}"
    langs: list[str] = []
    if re.search(r"[\u4e00-\u9fff]", combined) or any(k in combined for k in ["中文", "汉语", "中国"]):
        langs.append("chi_sim")
    if re.search(r"[\u3040-\u30ff]", combined) or "日语" in combined:
        langs.append("jpn")
    if re.search(r"[äöüÄÖÜß]", combined) or re.search(r"\b(klausur|uebung|übung|skript|miet|antrag|noten)\b", combined, re.I):
        langs.append("deu")
    if "eng" not in langs:
        langs.append("eng")
    return "+".join(langs)


def summarize_text(text: str, fallback: str, max_chars: int = 360) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return fallback
    sentences = re.split(r"(?<=[.!?。！？])\s+", cleaned)
    summary = " ".join(sentences[:3]).strip()
    if len(summary) < 80 and len(sentences) > 3:
        summary = " ".join(sentences[:5]).strip()
    if len(summary) > max_chars:
        return summary[: max_chars - 1].rstrip() + "…"
    return summary


def extract_keywords(rel: str, text: str, limit: int = 8) -> list[str]:
    tokens: list[str] = []
    path_words = re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,}|[\u3040-\u30ff]{2,}", rel)
    text_words = re.findall(r"[A-Za-z][A-Za-z0-9_-]{3,}|[\u4e00-\u9fff]{2,}|[\u3040-\u30ff]{2,}", text[:6000])
    stop = {
        "the", "and", "for", "with", "from", "this", "that", "eine", "einer", "und",
        "der", "die", "das", "von", "mit", "文件", "资料", "扫描", "笔记",
    }
    for word in path_words + text_words:
        value = word.strip("_-").lower()
        if len(value) < 2 or value in stop or value.isdigit():
            continue
        tokens.append(value)
    counts = Counter(tokens)
    return [word for word, _ in counts.most_common(limit)]


def clean_label(text: str) -> str:
    value = Path(text).stem
    value = re.sub(r"[_\-]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip(" .")
    return value


def is_generic_part(part: str) -> bool:
    value = clean_label(part).lower()
    if not value:
        return True
    if value in GENERIC_PATH_PARTS:
        return True
    if re.fullmatch(r"(19|20)\d{2}([_\- ]?(spring|summer|winter|fall|ss|ws|春|夏|秋|冬))?", value):
        return True
    if re.fullmatch(r"\d{1,2}([_\- ]?\d{1,2})?", value):
        return True
    return False


def significant_path_parts(rel: str) -> list[str]:
    parts = [clean_label(part) for part in Path(rel).parts[:-1]]
    return [part for part in parts if not is_generic_part(part)]


def compact_topic_name(label: str, suffix: str) -> str:
    label = clean_label(label)
    if not label:
        return suffix
    if re.search(r"[\u4e00-\u9fff\u3040-\u30ff]", label):
        return f"{label}{suffix}"
    return f"{label} {suffix}"


def keyword_text(item: FileItem, limit: int = 5000) -> str:
    return f"{item.rel}\n{item.name}\n{item.summary}\n{item.text[:limit]}"


def domain_for_item(item: FileItem) -> tuple[str, list[str]]:
    raw = keyword_text(item)
    domain_priority = {
        "private": 10,
        "admin": 9,
        "career": 8,
        "language": 7,
        "health": 6,
        "finance": 6,
        "course": 5,
        "research": 4,
        "code_data": 3,
        "creative": 2,
        "visual_notes": 1,
        "archive": 1,
    }
    candidates: list[tuple[float, int, str, list[str]]] = []
    for domain in ["private", "admin", "career", "language", "health", "finance", "course", "research", "code_data", "creative"]:
        score, hits = count_keyword_hits(raw, DOMAIN_HINTS[domain]["keywords"])
        if domain == "code_data" and item.ext in CODE_DATA_EXTS:
            score += 2.5
            hits.append(item.ext)
        if domain == "creative" and item.ext in IMAGE_EXTS:
            score += 1.0
            hits.append(item.ext)
        if score > 0:
            candidates.append((score, domain_priority[domain], domain, list(dict.fromkeys(hits))[:8]))

    if item.ext in ARCHIVE_EXTS:
        candidates.append((3.0, domain_priority["archive"], "archive", [item.ext]))
    if item.ext in IMAGE_EXTS or has_handwriting_hint(item.rel):
        candidates.append((2.5, domain_priority["visual_notes"], "visual_notes", ["visual/handwriting"]))

    if candidates:
        _, _, domain, hits = max(candidates, key=lambda candidate: (candidate[0], candidate[1]))
        return domain, hits
    return "general", []


def detect_specific_language(text: str) -> str:
    lower = text.lower()
    if "日语" in text or "jlpt" in lower or "japanese" in lower or re.search(r"[\u3040-\u30ff]", text):
        return "日语学习"
    if "德语" in text or "deutsch" in lower or "german" in lower or "goethe" in lower or "dsh" in lower:
        return "德语学习"
    if "英语" in text or "english" in lower or "toefl" in lower or "ielts" in lower:
        return "英语学习"
    return "语言学习"


def admin_topic_name(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ["visa", "resident", "residence", "aufenthalt", "antrag"]) or any(k in text for k in ["签证", "居留", "申请"]):
        return "签证居留与申请办理"
    if any(k in lower for k in ["miet", "rent", "wohnung", "lease"]) or any(k in text for k in ["租房", "房租", "住房"]):
        return "租房合同与住房材料"
    if any(k in lower for k in ["insurance", "krankenkasse"]) or any(k in text for k in ["保险", "医保"]):
        return "保险与保障材料"
    if any(k in lower for k in ["passport", "certificate", "zeugnis", "transcript", "noten"]) or any(k in text for k in ["护照", "证件", "证明", "成绩单", "学历"]):
        return "证件证明与成绩材料"
    return "行政申请与证件"


def private_topic_name(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ["id card", "identity", "passport"]) or any(k in text for k in ["身份证", "护照", "户口", "个人证件"]):
        return "个人证件"
    if any(k in lower for k in ["diploma", "degree", "graduation"]) or any(k in text for k in ["毕业证", "学位证", "学历证书", "毕业材料"]):
        return "学历证书与毕业材料"
    if any(k in lower for k in ["headshot", "portrait", "certificate photo"]) or any(k in text for k in ["登记照", "证件照", "头像", "照片"]):
        return "登记照与个人照片"
    if any(k in lower for k in ["birth certificate", "marriage"]) or any(k in text for k in ["出生证明", "结婚证", "户籍"]):
        return "家庭身份与户籍材料"
    return "私人文件"


def finance_topic_name(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ["tax", "steuer"]) or "税" in text:
        return "税务材料"
    if any(k in lower for k in ["invoice", "rechnung", "receipt"]) or any(k in text for k in ["发票", "收据", "报销"]):
        return "发票收据与报销"
    if "bank" in lower or "银行" in text:
        return "银行账单与财务记录"
    return "财务税务材料"


def health_topic_name(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ["vaccine", "vaccination"]) or "疫苗" in text:
        return "疫苗与健康证明"
    if any(k in lower for k in ["prescription", "diagnosis"]) or any(k in text for k in ["处方", "诊断"]):
        return "诊断处方与就医记录"
    return "医疗健康材料"


def best_context_label(item: FileItem, domain: str) -> str:
    parts = significant_path_parts(item.rel)
    if domain in {"admin", "career", "language", "finance", "health", "archive"}:
        return ""
    if domain == "course" and len(parts) > 1 and parts[0].lower() in {"uni", "university", "college", "school", "课程", "学校"}:
        return parts[1]
    if parts:
        return parts[-1]
    stem = clean_label(item.name)
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9+]{2,}|[\u4e00-\u9fff]{2,}", stem)
    ignored = {"lecture", "slides", "script", "skript", "exam", "klausur", "solution", "answer", "homework", "assignment", "notes", "讲义", "课件", "考试", "答案", "作业", "笔记"}
    useful = [token for token in tokens if token.lower() not in ignored]
    return " ".join(useful[:3])


def suggested_topic_for_item(item: FileItem) -> tuple[str, str, list[str], str]:
    domain, hits = domain_for_item(item)
    text = keyword_text(item)
    if domain == "admin":
        name = admin_topic_name(text)
    elif domain == "private":
        name = private_topic_name(text)
    elif domain == "career":
        name = "求职简历与作品集"
    elif domain == "language":
        name = detect_specific_language(text)
    elif domain == "finance":
        name = finance_topic_name(text)
    elif domain == "health":
        name = health_topic_name(text)
    else:
        label = best_context_label(item, domain)
        name = compact_topic_name(label, DOMAIN_HINTS[domain]["suffix"]) if label else DOMAIN_HINTS[domain]["suffix"]

    path_keywords = significant_path_parts(item.rel)
    stem_keywords = re.findall(r"[A-Za-z][A-Za-z0-9+_-]{2,}|[\u4e00-\u9fff]{2,}|[\u3040-\u30ff]{2,}", Path(item.name).stem)
    keywords = list(dict.fromkeys([name, *path_keywords, *stem_keywords, *hits, item.ext, item.document_role, item.kind]))
    return name, DOMAIN_HINTS[domain]["description"], keywords, domain


def top_category_for_domain(domain: str) -> str:
    return DOMAIN_TOP_CATEGORY.get(domain, REVIEW_TOPIC)


def ordered_top_categories(category_counts: Counter[str]) -> list[str]:
    ordered = [category for category in TOP_CATEGORIES if category != REVIEW_TOPIC and category_counts.get(category)]
    ordered.extend(sorted(category for category in category_counts if category and category not in TOP_CATEGORIES))
    if category_counts.get(REVIEW_TOPIC):
        ordered.append(REVIEW_TOPIC)
    return ordered


def top_category_sort_key(category: str) -> tuple[int, str]:
    if category == REVIEW_TOPIC:
        return (len(TOP_CATEGORIES) + 1, "")
    if category in TOP_CATEGORIES:
        return (TOP_CATEGORIES.index(category), "")
    return (len(TOP_CATEGORIES), category)


def infer_top_category(item: FileItem, topic_profile: dict[str, Any] | None = None) -> str:
    if item.topic == REVIEW_TOPIC:
        return REVIEW_TOPIC
    if topic_profile and topic_profile.get("top_category"):
        return str(topic_profile["top_category"])
    if topic_profile and topic_profile.get("domain"):
        return top_category_for_domain(str(topic_profile["domain"]))
    domain, _ = domain_for_item(item)
    category = top_category_for_domain(domain)
    if category != REVIEW_TOPIC:
        return category
    if any(k in item.topic for k in ["课程", "语言学习", "考试", "讲义"]):
        return TOP_CATEGORY_COURSE
    if any(k in item.topic for k in ["工作", "项目", "代码", "求职", "简历", "作品集", "研究"]):
        return TOP_CATEGORY_WORK
    if any(k in item.topic for k in ["私人", "证件", "证书", "照片", "签证", "居留", "租房", "合同", "财务", "税务", "医疗", "健康"]):
        return TOP_CATEGORY_PRIVATE
    return REVIEW_TOPIC


def human_languages_for_items(items: list[FileItem]) -> list[str]:
    combined = "\n".join(keyword_text(item, limit=1200) for item in items[:800])
    languages: list[str] = []
    if re.search(r"[\u4e00-\u9fff]", combined) or any(k in combined for k in ["中文", "汉语"]):
        languages.append("中文")
    if re.search(r"[\u3040-\u30ff]", combined) or "日语" in combined or "japanese" in combined.lower():
        languages.append("日语")
    if re.search(r"[äöüÄÖÜß]", combined) or re.search(r"\b(deutsch|german|klausur|uebung|übung|miet|antrag|zeugnis)\b", combined, re.I):
        languages.append("德语")
    if re.search(r"\b(the|and|for|course|report|project|invoice|resume|cv)\b", combined, re.I):
        languages.append("英语")
    return languages or ["未明显识别"]


def infer_user_profile(items: list[FileItem]) -> dict[str, Any]:
    combined = "\n".join(keyword_text(item, limit=2000) for item in items[:1000])
    personas: list[dict[str, Any]] = []
    for dimension in PROFILE_DIMENSIONS:
        score, hits = count_keyword_hits(combined, dimension["keywords"])
        ext_bonus = 0.0
        if dimension["name"] == "代码/数据工作者":
            ext_bonus = sum(1 for item in items if item.ext in CODE_DATA_EXTS) * 0.7
        if dimension["name"] == "创作/媒体整理者":
            ext_bonus = sum(1 for item in items if item.ext in IMAGE_EXTS) * 0.3
        total = score + ext_bonus
        if total > 0:
            personas.append(
                {
                    "name": dimension["name"],
                    "score": round(total, 1),
                    "evidence": list(dict.fromkeys(hits))[:8],
                }
            )
    personas = sorted(personas, key=lambda p: p["score"], reverse=True)[:5]
    domain_counts = Counter(domain_for_item(item)[0] for item in items)
    category_counts = Counter(top_category_for_domain(domain_for_item(item)[0]) for item in items)
    domains = [
        {
            "name": DOMAIN_HINTS.get(domain, DOMAIN_HINTS["general"])["suffix"],
            "count": count,
            "domain": domain,
        }
        for domain, count in domain_counts.most_common()
    ]
    topic_seed_counts = Counter(suggested_topic_for_item(item)[0] for item in items)
    return {
        "inferred_at": now_iso(),
        "file_count": len(items),
        "languages": human_languages_for_items(items),
        "personas": personas,
        "top_categories": [{"name": name, "count": count} for name, count in category_counts.most_common() if name != REVIEW_TOPIC],
        "dominant_contexts": domains[:8],
        "suggested_topics": [{"name": name, "count": count} for name, count in topic_seed_counts.most_common(12)],
        "caveat": "这是基于路径、文件名、可提取文本、扩展名和 OCR 计划的工作画像；低置信度材料仍会进入需要确认。",
    }


def build_adaptive_taxonomy(items: list[FileItem], base_topics: list[dict[str, Any]], args: argparse.Namespace) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    profile = infer_user_profile(items)
    dynamic: dict[str, dict[str, Any]] = {}
    for item in items:
        name, description, keywords, domain = suggested_topic_for_item(item)
        entry = dynamic.setdefault(
            name,
            {
                "name": name,
                "description": description,
                "keywords": [],
                "subtopics": list(UNIVERSAL_SUBTOPICS),
                "seed_paths": [],
                "dynamic": True,
                "domain": domain,
                "top_category": top_category_for_domain(domain),
                "specificity": 2.5,
                "_keyword_counts": Counter(),
            },
        )
        entry["seed_paths"].append(item.rel)
        entry["_keyword_counts"].update(keyword for keyword in keywords if keyword)
        entry["specificity"] = max(float(entry.get("specificity", 2.5)), 2.5 + min(len(entry["seed_paths"]), 6) * 0.35)

    ranked = sorted(
        dynamic.values(),
        key=lambda topic: (
            topic["domain"] in {"admin", "career", "language", "finance", "health"},
            len(topic["seed_paths"]),
            topic["specificity"],
        ),
        reverse=True,
    )
    selected: list[dict[str, Any]] = []
    for topic in ranked[: args.max_adaptive_topics]:
        keyword_counts: Counter[str] = topic.pop("_keyword_counts")
        topic["keywords"] = [keyword for keyword, _ in keyword_counts.most_common(40)]
        selected.append(topic)
    profile["active_topics"] = [
        {
            "name": topic["name"],
            "count": len(topic.get("seed_paths", [])),
            "domain": topic.get("domain", ""),
            "top_category": topic.get("top_category", REVIEW_TOPIC),
        }
        for topic in selected
    ]
    return selected + base_topics, profile


def print_profile_report(profile: dict[str, Any]) -> None:
    print("推断用户画像:")
    print("  语言: " + ", ".join(profile.get("languages", [])))
    personas = profile.get("personas", [])
    if personas:
        print("  可能身份/场景:")
        for persona in personas:
            evidence = ", ".join(persona.get("evidence", [])) or "extension/path signals"
            print(f"  - {persona['name']} (score {persona['score']}): {evidence}")
    else:
        print("  可能身份/场景: 未明显识别")
    contexts = profile.get("dominant_contexts", [])
    top_categories = profile.get("top_categories", [])
    if top_categories:
        print("  顶层分类骨架:")
        for category in top_categories[:4]:
            print(f"  - {category['name']}: {category['count']} files")
    if contexts:
        print("  主要资料场景:")
        for context in contexts[:6]:
            print(f"  - {context['name']}: {context['count']} files")
    active_topics = profile.get("active_topics") or profile.get("suggested_topics", [])
    if active_topics:
        print("  建议主题:")
        for topic in active_topics[:10]:
            print(f"  - {topic['name']}: {topic['count']} files")


def normalize_taxonomy(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict) and isinstance(data.get("top_level"), list):
        return normalize_hierarchical_taxonomy(data["top_level"])

    raw_topics: list[Any]
    if isinstance(data, dict) and isinstance(data.get("topics"), list):
        raw_topics = data["topics"]
    elif isinstance(data, dict):
        raw_topics = [{"name": name, **(value if isinstance(value, dict) else {"keywords": value})} for name, value in data.items()]
    elif isinstance(data, list):
        raw_topics = data
    else:
        raw_topics = []

    topics: list[dict[str, Any]] = []
    for raw in raw_topics:
        if isinstance(raw, str):
            topics.append({"name": raw, "description": "", "keywords": [raw], "subtopics": []})
        elif isinstance(raw, dict) and raw.get("name"):
            topic_name = str(raw["name"])
            keywords = raw.get("keywords", [])
            if isinstance(keywords, str):
                keywords = [keywords]
            subtopics = raw.get("subtopics", [])
            normalized_subtopics: list[dict[str, Any]] = []
            if isinstance(subtopics, dict):
                subtopics = [{"name": name, "keywords": value} for name, value in subtopics.items()]
            if isinstance(subtopics, list):
                for sub in subtopics:
                    if isinstance(sub, str):
                        normalized_subtopics.append({"name": sub, "keywords": [sub]})
                    elif isinstance(sub, dict) and sub.get("name"):
                        sub_keywords = sub.get("keywords", [])
                        if isinstance(sub_keywords, str):
                            sub_keywords = [sub_keywords]
                        normalized_subtopics.append({"name": str(sub["name"]), "keywords": [str(k) for k in sub_keywords]})
            fallback_domain = BUILTIN_TOPIC_DOMAINS.get(topic_name, "")
            topics.append(
                {
                    "name": topic_name,
                    "description": str(raw.get("description", "")),
                    "keywords": [str(k) for k in keywords],
                    "subtopics": normalized_subtopics,
                    "top_category": str(raw.get("top_category", "")) or (top_category_for_domain(fallback_domain) if fallback_domain else ""),
                    "domain": str(raw.get("domain", "")) or fallback_domain,
                }
            )
    return topics


def taxonomy_keywords(raw: dict[str, Any], name: str) -> list[str]:
    values: list[Any] = [name]
    for field_name in ["keywords", "aliases"]:
        field_value = raw.get(field_name, [])
        if isinstance(field_value, str):
            values.append(field_value)
        elif isinstance(field_value, list):
            values.extend(field_value)
    return [str(value) for value in values if str(value).strip()]


def normalize_hierarchical_taxonomy(nodes: list[Any]) -> list[dict[str, Any]]:
    topics: list[dict[str, Any]] = []

    def visit(raw: Any, path: list[str], inherited_keywords: list[str]) -> None:
        if isinstance(raw, str):
            raw = {"name": raw}
        if not isinstance(raw, dict) or not raw.get("name"):
            return
        name = str(raw["name"])
        node_keywords = taxonomy_keywords(raw, name)
        children = raw.get("children", [])
        if isinstance(children, dict):
            children = [{"name": child_name, **(value if isinstance(value, dict) else {"keywords": value})} for child_name, value in children.items()]
        if isinstance(children, list) and children:
            next_path = [*path, name]
            next_keywords = [*inherited_keywords, *node_keywords]
            for child in children:
                visit(child, next_path, next_keywords)
            return
        subtopics = raw.get("subtopics", [])
        normalized_subtopics: list[dict[str, Any]] = []
        if isinstance(subtopics, dict):
            subtopics = [{"name": sub_name, "keywords": value} for sub_name, value in subtopics.items()]
        if isinstance(subtopics, list):
            for sub in subtopics:
                if isinstance(sub, str):
                    normalized_subtopics.append({"name": sub, "keywords": [sub]})
                elif isinstance(sub, dict) and sub.get("name"):
                    sub_keywords = sub.get("keywords", [])
                    if isinstance(sub_keywords, str):
                        sub_keywords = [sub_keywords]
                    normalized_subtopics.append({"name": str(sub["name"]), "keywords": [str(k) for k in sub_keywords]})
        top_category = str(raw.get("top_category", "")) or (path[0] if path else "")
        topics.append(
            {
                "name": name,
                "description": str(raw.get("description", "")),
                "keywords": list(dict.fromkeys([*inherited_keywords, *node_keywords])),
                "subtopics": normalized_subtopics,
                "top_category": top_category,
                "domain": str(raw.get("domain", "")),
                "hierarchy_path": list(path),
                "strict_taxonomy": True,
            }
        )

    for node in nodes:
        visit(node, [], [])
    return topics


def load_taxonomy(args: argparse.Namespace) -> list[dict[str, Any]]:
    if args.taxonomy_mode == "folder":
        return []
    if args.taxonomy_file:
        path = Path(args.taxonomy_file).expanduser()
        if not path.exists():
            raise SystemExit(f"Taxonomy file does not exist: {path}")
        return normalize_taxonomy(json.loads(path.read_text(encoding="utf-8")))
    if args.taxonomy_mode == "custom":
        raise SystemExit("--taxonomy-file is required when --taxonomy-mode custom.")
    return normalize_taxonomy(BUILTIN_TOPICS)


def count_keyword_hits(text: str, keywords: list[str]) -> tuple[float, list[str]]:
    lower = text.lower()
    score = 0.0
    hits: list[str] = []
    for keyword in keywords:
        key = keyword.strip()
        if not key:
            continue
        key_lower = key.lower()
        if re.fullmatch(r"[a-z0-9_+-]+(?:\s+[a-z0-9_+-]+)*", key_lower):
            pattern = rf"(?<![a-z0-9_]){re.escape(key_lower)}(?![a-z0-9_])"
            count = len(re.findall(pattern, lower))
        else:
            count = lower.count(key_lower)
        if count:
            hits.append(key)
            score += min(3, count)
    return score, hits


def classify_document_role(rel: str, text: str, ext: str, kind: str) -> str:
    combined = f"{rel}\n{text[:3000]}".lower()
    if any(k in combined for k in ["lecture", "slides", "skript", "vorlesung", "教材", "讲义"]):
        return "讲义与教材"
    if any(k in combined for k in ["goethe", "dsh", "toefl", "ielts", "vocabulary", "grammar", "deutsch", "japanese", "德语", "日语", "词汇", "语法"]):
        return "语言学习材料"
    if kind in {"考试真题与模拟"} or any(k in combined for k in ["exam", "klausur", "test", "考试", "考卷"]):
        return "考试与测评"
    if kind in {"答案与解答"} or any(k in combined for k in ["solution", "answer", "lösung", "答案", "解答"]):
        return "答案与解法"
    if kind in {"练习与作业"} or any(k in combined for k in ["exercise", "assignment", "uebung", "übung", "作业", "练习"]):
        return "练习与作业"
    if kind in {"讲义与教材"}:
        return "讲义与教材"
    if kind in {"手写笔记"}:
        return "手写/OCR笔记"
    if ext in CODE_DATA_EXTS:
        return "代码与数据"
    if ext in ARCHIVE_EXTS:
        return "压缩归档"
    if any(k in combined for k in ["cv", "resume", "lebenslauf", "简历"]):
        return "简历与职业材料"
    if any(k in combined for k in ["report", "paper", "thesis", "论文", "报告"]):
        return "论文报告"
    if any(k in combined for k in ["contract", "certificate", "visa", "antrag", "合同", "证件", "签证", "申请"]):
        return "行政证明"
    if ext in IMAGE_EXTS:
        return "图片扫描"
    return kind


def mark_review(item: FileItem, confidence: float, reason: str) -> None:
    item.topic = REVIEW_TOPIC
    item.top_category = REVIEW_TOPIC
    item.topic_description = TOPIC_DESCRIPTIONS[REVIEW_TOPIC]
    item.topic_path = []
    item.subtopic = "需要人工确认"
    item.classification_confidence = round(confidence, 2)
    item.classification_reason = reason


def local_ocr_unresolved_reason(item: FileItem, args: argparse.Namespace) -> str:
    if not item.ocr.get("needed"):
        return ""
    backend = item.ocr.get("backend", "none")
    status = item.ocr.get("status", "skipped")
    error = item.ocr.get("error") or "no usable OCR text"
    confidence = item.ocr.get("confidence")
    low_confidence = isinstance(confidence, (int, float)) and float(confidence) < args.ocr_min_confidence
    if backend == "local":
        fallback = item.ocr.get("fallback_backend")
        fallback_status = item.ocr.get("fallback_status")
        if low_confidence and not (fallback == "vision" and fallback_status == "ok" and item.text.strip()):
            details = f"confidence={float(confidence):.1f}; threshold={args.ocr_min_confidence:.1f}"
            if fallback:
                details += f"; fallback={fallback}/{fallback_status or 'unknown'}"
            return f"Local OCR low confidence: {details}"
        if item.text.strip():
            return ""
        if fallback:
            return (
                f"Local OCR did not produce usable text: status={status}; error={error}; "
                f"fallback={fallback}/{fallback_status or 'unknown'}"
            )
        return f"Local OCR did not produce usable text: status={status}; error={error}"
    if item.text.strip():
        return ""
    if backend == "vision" and status in {"queued", "planned", "error", "empty"}:
        return f"Vision OCR did not produce usable text: status={status}; error={error}"
    return ""


def incompatible_topic_domains(first: dict[str, Any], second: dict[str, Any]) -> bool:
    first_domain = str(first.get("domain", ""))
    second_domain = str(second.get("domain", ""))
    first_category = str(first.get("top_category", ""))
    second_category = str(second.get("top_category", ""))
    if not first_category:
        if not first_domain:
            return False
        first_category = top_category_for_domain(first_domain)
    if not second_category:
        if not second_domain:
            return False
        second_category = top_category_for_domain(second_domain)
    if first_domain and second_domain and first_domain == second_domain and first_category == second_category:
        return False
    return first_category != second_category and REVIEW_TOPIC not in {first_category, second_category}


def choose_subtopic(topic: str, role: str, rel: str, text: str, taxonomy_topics: list[dict[str, Any]]) -> str:
    combined = f"{rel}\n{text[:3000]}"
    for profile in taxonomy_topics:
        if profile["name"] != topic:
            continue
        best_subtopic = ""
        best_score = 0.0
        for subtopic in profile.get("subtopics", []):
            score, _ = count_keyword_hits(combined, subtopic.get("keywords", []))
            if score > best_score:
                best_score = score
                best_subtopic = subtopic["name"]
        if best_subtopic:
            return best_subtopic

    if topic == "课程学习":
        if role in {"考试与测评", "答案与解法"}:
            return "考试复习"
        if role == "练习与作业":
            return "作业练习"
        if role == "讲义与教材":
            return "讲义教材"
        return "课程笔记"
    if topic == "研究项目":
        if role == "代码与数据":
            return "代码数据"
        if role == "论文报告":
            return "论文报告"
        return "研究材料"
    if topic == "行政申请与证件":
        if any(k in combined.lower() for k in ["miet", "rent", "租"]):
            return "租房材料"
        if any(k in combined.lower() for k in ["visa", "antrag", "签证", "申请"]):
            return "申请办理"
        return "证件证明"
    if topic == "语言学习":
        if "日语" in combined or "japanese" in combined.lower():
            return "日语"
        if "德语" in combined or "german" in combined.lower() or "goethe" in combined.lower():
            return "德语"
        return "语言训练"
    if topic == "代码数据与实验":
        return "代码" if role == "代码与数据" else "实验资产"
    if topic == "手写扫描与灵感笔记":
        return "手写/OCR"
    if topic == REVIEW_TOPIC:
        return "需要人工确认"
    return role


def classify_item(item: FileItem, taxonomy_topics: list[dict[str, Any]], args: argparse.Namespace) -> None:
    text = item.text or item.summary
    role = classify_document_role(item.rel, text, item.ext, item.kind)
    item.document_role = role
    unresolved_reason = local_ocr_unresolved_reason(item, args)
    if unresolved_reason:
        mark_review(item, 0.18, unresolved_reason)
        return
    no_current_visual_text = (
        not item.text.strip()
        and (item.ext in IMAGE_EXTS or item.ext == "pdf")
        and args.ocr != "force"
        and (args.ocr == "off" or args.summary_depth == "metadata" or item.ocr.get("status") in {"skipped", "empty", "error"})
    )
    if no_current_visual_text:
        mark_review(item, 0.2, "No reliable classification evidence: image/PDF has no current text/OCR evidence.")
        return
    no_current_scan_text = (
        not item.text.strip()
        and item.ext not in CODE_DATA_EXTS | ARCHIVE_EXTS | IMAGE_EXTS | {"pdf"}
        and has_handwriting_hint(item.rel)
        and args.ocr != "force"
    )
    if no_current_scan_text:
        mark_review(item, 0.2, "No reliable classification evidence: scan/handwriting filename has no current extracted text/OCR evidence.")
        return

    if args.taxonomy_mode == "folder":
        item.topic = item.folder_topic or REVIEW_TOPIC
        item.topic_description = "按原始文件夹结构生成的主题。"
        item.subtopic = choose_subtopic(item.topic, role, item.rel, text, taxonomy_topics)
        item.top_category = infer_top_category(item)
        item.classification_confidence = 0.62 if item.folder_topic else 0.2
        item.classification_reason = f"folder-mode: original folder/topic `{item.folder_topic or 'none'}`"
        return

    combined = f"{item.rel}\n{item.name}\n{item.summary}\n{text[:8000]}"
    path_text = f"{item.rel}\n{item.name}"
    best_topic: dict[str, Any] | None = None
    best_score = 0.0
    best_hits: list[str] = []
    scored_topics: list[tuple[float, dict[str, Any], list[str]]] = []
    for profile in taxonomy_topics:
        text_score, text_hits = count_keyword_hits(combined, profile.get("keywords", []))
        path_score, path_hits = count_keyword_hits(path_text, profile.get("keywords", []))
        evidence_score = text_score + (path_score * 1.4)
        score = evidence_score
        seed_paths = set(profile.get("seed_paths", []))
        if item.rel in seed_paths:
            score += 8.0
            text_hits.append("adaptive-profile-cluster")
        elif profile.get("dynamic") and (text_score or path_score):
            score += float(profile.get("specificity", 0.0))
        if profile["name"] == "代码数据与实验" and item.ext in CODE_DATA_EXTS:
            score += 3.0
            text_hits.append(item.ext)
        if profile["name"] == "归档包与待拆解材料" and item.ext in ARCHIVE_EXTS:
            score += 3.0
            text_hits.append(item.ext)
        if profile["name"] == "手写扫描与灵感笔记" and (item.ext in IMAGE_EXTS or has_handwriting_hint(item.rel)):
            score += 2.5
            text_hits.append("visual/handwriting")
        if evidence_score > 0:
            scored_topics.append((evidence_score, profile, list(dict.fromkeys(path_hits + text_hits))))
        if score > best_score:
            best_topic = profile
            best_score = score
            best_hits = list(dict.fromkeys(path_hits + text_hits))

    if best_topic is None or best_score <= 0:
        mark_review(item, 0.15, "No taxonomy keywords matched path, filename, summary, or extracted text.")
        return

    if best_topic.get("dynamic") and best_topic.get("domain") == "general":
        content_score, _ = count_keyword_hits(item.text[:8000], best_topic.get("keywords", []))
        if content_score <= 0:
            mark_review(item, 0.22, "No reliable classification evidence after local extraction/OCR; only generic path/name signals matched.")
            return

    conflict_topics = [candidate for candidate in scored_topics if not candidate[1].get("dynamic")]
    if len(conflict_topics) < 2:
        conflict_topics = scored_topics
    conflict_topics.sort(key=lambda candidate: candidate[0], reverse=True)
    if len(conflict_topics) >= 2:
        top_score, top_profile, top_hits = conflict_topics[0]
        second_score, second_profile, second_hits = conflict_topics[1]
        if second_score >= top_score * 0.78 and incompatible_topic_domains(top_profile, second_profile):
            mark_review(
                item,
                min(0.44, 0.2 + top_score / 20),
                "Conflicting evidence between "
                f"`{top_profile['name']}` ({', '.join(top_hits[:4]) or 'no hits'}) and "
                f"`{second_profile['name']}` ({', '.join(second_hits[:4]) or 'no hits'}).",
            )
            return

    confidence = min(0.95, 0.25 + best_score / 12)
    if not item.text.strip() and item.ext not in CODE_DATA_EXTS | ARCHIVE_EXTS | IMAGE_EXTS:
        confidence = min(confidence, 0.42)
    if confidence < LOW_CONFIDENCE_THRESHOLD:
        mark_review(item, confidence, f"Low confidence for `{best_topic['name']}`; weak signals: {', '.join(best_hits[:6]) or 'none'}.")
        return

    item.topic = best_topic["name"]
    item.top_category = infer_top_category(item, best_topic)
    item.topic_description = best_topic.get("description") or TOPIC_DESCRIPTIONS.get(item.topic, "")
    item.topic_path = list(best_topic.get("hierarchy_path", []))
    item.subtopic = choose_subtopic(item.topic, role, item.rel, text, taxonomy_topics)
    item.classification_confidence = round(confidence, 2)
    item.classification_reason = f"Matched {item.topic} using: {', '.join(best_hits[:8]) or 'extension/path signal'}."


def apply_classification(items: list[FileItem], taxonomy_topics: list[dict[str, Any]], args: argparse.Namespace) -> None:
    for item in items:
        classify_item(item, taxonomy_topics, args)


def should_ocr(item: FileItem, text: str, meta: dict[str, Any], args: argparse.Namespace) -> tuple[bool, str]:
    if args.ocr == "off":
        return False, "ocr-off"
    if args.ocr == "force" and item.ext in IMAGE_EXTS | {"pdf"}:
        return True, "forced"
    if item.ext in IMAGE_EXTS:
        return True, "image"
    if item.ext == "pdf":
        page_count = meta.get("page_count") or 1
        density = len(text.strip()) / max(page_count, 1)
        if len(text.strip()) < args.pdf_text_min_chars or density < args.pdf_text_min_chars:
            return True, "low-pdf-text-density"
    return False, "text-present"


def choose_backend(item: FileItem, reason: str, args: argparse.Namespace) -> tuple[str, str]:
    if args.ocr_backend == "vision":
        return "vision", "backend-forced-vision"
    if args.ocr_backend == "local":
        return "local", reason
    if item.ext in LOCAL_IMAGE_EXTS or item.ext == "pdf":
        return "local", reason
    if args.ocr_backend == "hybrid":
        return "vision", "unsupported-local-format"
    return "local", "unsupported-local-format"


def find_node(explicit: str | None) -> str | None:
    candidates = []
    if explicit:
        candidates.append(explicit)
    candidates.extend(
        [
            os.environ.get("NODE"),
            "/Users/rooter/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node",
            shutil.which("node"),
        ]
    )
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def run_local_ocr_command(input_path: Path, langs: str, reason: str, args: argparse.Namespace, temp_dir: Path) -> dict[str, Any]:
    out_txt = temp_dir / f"{hashlib.sha1(str(input_path).encode()).hexdigest()}-local-command.txt"
    try:
        command = [
            token.format(input=str(input_path), output=str(out_txt), langs=langs, reason=reason)
            for token in shlex.split(args.local_ocr_command)
        ]
    except Exception as exc:
        return {"status": "error", "text": "", "confidence": None, "error": f"bad-local-ocr-command: {exc}"}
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


def local_ocr_image(image: Path, langs: str, args: argparse.Namespace, temp_dir: Path) -> dict[str, Any]:
    if args.local_ocr_command:
        return run_local_ocr_command(image, langs, "local-command", args, temp_dir)
    node = find_node(args.node)
    if not node:
        return {"status": "error", "text": "", "confidence": None, "error": "node-not-found"}
    worker = Path(__file__).with_name("ocr_worker.js")
    out_json = temp_dir / f"{hashlib.sha1(str(image).encode()).hexdigest()}.json"
    command = [
        node,
        str(worker),
        "--input",
        str(image),
        "--output",
        str(out_json),
        "--langs",
        langs,
        "--timeout-ms",
        str(args.ocr_timeout_ms),
    ]
    try:
        subprocess.run(command, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=(args.ocr_timeout_ms / 1000) + 20)
    except Exception as exc:
        return {"status": "error", "text": "", "confidence": None, "error": str(exc)}
    if not out_json.exists():
        return {"status": "error", "text": "", "confidence": None, "error": "worker-produced-no-output"}
    try:
        return json.loads(out_json.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "error", "text": "", "confidence": None, "error": f"bad-worker-json: {exc}"}


def render_pdf_pages(path: Path, max_pages: int, temp_dir: Path) -> tuple[list[Path], str | None]:
    try:
        from pdf2image import convert_from_path  # type: ignore
    except Exception as exc:
        return [], f"pdf2image-unavailable: {exc}"
    try:
        images = convert_from_path(str(path), first_page=1, last_page=max_pages)
    except Exception as exc:
        return [], f"pdf-render-failed: {exc}"
    rendered: list[Path] = []
    for idx, image in enumerate(images, start=1):
        out = temp_dir / f"{slug(path.stem)}-page-{idx}.png"
        image.save(out)
        rendered.append(out)
    return rendered, None


def run_local_ocr(item: FileItem, langs: str, args: argparse.Namespace) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="kvo-ocr-") as tmp:
        temp_dir = Path(tmp)
        if item.ext == "pdf":
            pages, error = render_pdf_pages(item.path, args.ocr_max_pages, temp_dir)
            if error:
                return {"status": "error", "text": "", "confidence": None, "error": error}
            texts: list[str] = []
            confidences: list[float] = []
            errors: list[str] = []
            statuses: list[str] = []
            for page in pages:
                result = local_ocr_image(page, langs, args, temp_dir)
                statuses.append(result.get("status", "error"))
                if result.get("text"):
                    texts.append(result["text"])
                if isinstance(result.get("confidence"), (int, float)):
                    confidences.append(float(result["confidence"]))
                if result.get("status") != "ok":
                    errors.append(result.get("error") or "unknown-page-error")
            confidence = sum(confidences) / len(confidences) if confidences else None
            status = "ok" if texts else "error"
            if not texts and statuses and all(status == "empty" for status in statuses):
                return {
                    "status": "empty",
                    "text": "",
                    "confidence": 0.0,
                    "error": "; ".join(errors) if errors else "local-ocr-produced-empty-output",
                }
            return {"status": status, "text": "\n\n".join(texts), "confidence": confidence, "error": "; ".join(errors) if errors else None}
        return local_ocr_image(item.path, langs, args, temp_dir)


def cache_name(item: FileItem, suffix: str = "txt") -> str:
    seed = f"{item.rel}|{item.size}|{item.mtime_ns}|{item.digest or ''}"
    short = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
    return f"{short}-{slug(Path(item.name).stem)}.{suffix}"


def read_cache_text(cache_path: Path) -> str:
    if not cache_path.exists():
        return ""
    return cache_path.read_text(encoding="utf-8", errors="replace")


def run_vision_command(item: FileItem, langs: str, reason: str, output: Path, args: argparse.Namespace) -> dict[str, Any]:
    if not args.vision_command:
        return {"status": "queued", "text": "", "confidence": None, "error": "no-vision-command"}
    formatted = args.vision_command.format(input=str(item.path), output=str(output), langs=langs, reason=reason)
    command = shlex.split(formatted)
    try:
        proc = subprocess.run(command, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=args.vision_timeout_ms / 1000)
    except Exception as exc:
        return {"status": "error", "text": "", "confidence": None, "error": str(exc)}
    if proc.returncode != 0:
        return {"status": "error", "text": "", "confidence": None, "error": proc.stderr.strip() or proc.stdout.strip() or f"exit-{proc.returncode}"}
    if output.exists():
        text = output.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            return {"status": "empty", "text": "", "confidence": 0.0, "error": "vision-command-produced-empty-output"}
        return {"status": "ok", "text": text, "confidence": None, "error": None}
    return {"status": "error", "text": "", "confidence": None, "error": "vision-command-produced-no-output"}


def maybe_ocr(item: FileItem, extracted_text: str, extract_meta: dict[str, Any], out: Path, args: argparse.Namespace, queue: list[dict[str, Any]], dry: bool) -> tuple[str, dict[str, Any]]:
    needed, reason = should_ocr(item, extracted_text, extract_meta, args)
    langs = detect_languages(item.rel, extracted_text, args.ocr_languages)
    ocr_info: dict[str, Any] = {
        "needed": needed,
        "reason": reason,
        "backend": "none",
        "status": "skipped",
        "confidence": None,
        "languages": langs,
        "cache": "",
        "error": "",
    }
    if not needed:
        return extracted_text, ocr_info

    backend, backend_reason = choose_backend(item, reason, args)
    ocr_info["backend"] = backend
    ocr_info["reason"] = backend_reason
    cache_path = out / "90_系统" / "ocr_cache" / cache_name(item)
    ocr_info["cache"] = cache_path.as_posix()

    if dry:
        if backend == "local":
            result = run_local_ocr(item, langs, args)
            ocr_info.update(status=result.get("status", "error"), confidence=result.get("confidence"), error=result.get("error") or "")
            text = result.get("text") or ""
            low_conf = isinstance(result.get("confidence"), (int, float)) and float(result["confidence"]) < args.ocr_min_confidence
            if args.ocr_backend == "hybrid" and (not text or low_conf):
                fallback_reason = "local-empty" if not text else "local-low-confidence"
                vision_cache = out / "90_系统" / "ocr_cache" / cache_name(item, "vision.txt")
                ocr_info["fallback_backend"] = "vision"
                ocr_info["fallback_cache"] = vision_cache.as_posix()
                cached_vision_text = read_cache_text(vision_cache)
                if cached_vision_text.strip():
                    ocr_info["status"] = "ok"
                    ocr_info["confidence"] = None
                    ocr_info["cache"] = vision_cache.as_posix()
                    ocr_info["fallback_status"] = "ok"
                    ocr_info["fallback_error"] = ""
                    return cached_vision_text, ocr_info
                ocr_info["fallback_status"] = "queued"
                ocr_info["fallback_error"] = "preview-only"
                queue.append(vision_queue_entry(item, langs, fallback_reason, vision_cache))
            if text:
                return text, ocr_info
            return extracted_text, ocr_info
        ocr_info["status"] = "planned"
        if backend == "vision":
            queue.append(vision_queue_entry(item, langs, backend_reason, cache_path))
        return extracted_text, ocr_info

    cache_path.parent.mkdir(parents=True, exist_ok=True)

    if backend == "vision":
        result = run_vision_command(item, langs, backend_reason, cache_path, args)
        ocr_info.update(status=result["status"], confidence=result.get("confidence"), error=result.get("error") or "")
        if result["status"] == "queued":
            queue.append(vision_queue_entry(item, langs, backend_reason, cache_path))
        if result.get("text"):
            cache_path.write_text(result["text"], encoding="utf-8")
            return result["text"], ocr_info
        return extracted_text, ocr_info

    result = run_local_ocr(item, langs, args)
    ocr_info.update(status=result.get("status", "error"), confidence=result.get("confidence"), error=result.get("error") or "")
    text = result.get("text") or ""
    low_conf = isinstance(result.get("confidence"), (int, float)) and float(result["confidence"]) < args.ocr_min_confidence
    if text:
        cache_path.write_text(text, encoding="utf-8")
    if args.ocr_backend == "hybrid" and (not text or low_conf):
        fallback_reason = "local-empty" if not text else "local-low-confidence"
        vision_cache = out / "90_系统" / "ocr_cache" / cache_name(item, "vision.txt")
        ocr_info["fallback_backend"] = "vision"
        ocr_info["fallback_cache"] = vision_cache.as_posix()
        cached_vision_text = read_cache_text(vision_cache)
        if cached_vision_text.strip():
            ocr_info["status"] = "ok"
            ocr_info["confidence"] = None
            ocr_info["cache"] = vision_cache.as_posix()
            ocr_info["fallback_status"] = "ok"
            ocr_info["fallback_error"] = ""
            return cached_vision_text, ocr_info
        vision_result = run_vision_command(item, langs, fallback_reason, vision_cache, args)
        ocr_info["fallback_status"] = vision_result["status"]
        ocr_info["fallback_error"] = vision_result.get("error") or ""
        if vision_result["status"] == "queued":
            queue.append(vision_queue_entry(item, langs, fallback_reason, vision_cache))
        if vision_result.get("text"):
            vision_cache.write_text(vision_result["text"], encoding="utf-8")
            ocr_info["status"] = "ok"
            ocr_info["confidence"] = vision_result.get("confidence")
            ocr_info["cache"] = vision_cache.as_posix()
            return vision_result["text"], ocr_info
    return text or extracted_text, ocr_info


def vision_queue_entry(item: FileItem, langs: str, reason: str, cache_path: Path) -> dict[str, Any]:
    return {
        "relative_path": item.rel,
        "absolute_path": str(item.path),
        "languages": langs,
        "reason": reason,
        "target_cache": cache_path.as_posix(),
    }


def copy_or_link(item: FileItem, source: Path, out: Path, args: argparse.Namespace, dry: bool) -> None:
    if args.storage_mode == "index":
        item.link = file_url(item.path)
        item.storage_path = str(item.path)
        return
    target = out / "90_系统" / "source_files" / item.rel
    item.storage_path = target.as_posix()
    rel_from_topic = Path(os.path.relpath(target, out / "10_主题")).as_posix()
    rel_link = quote(rel_from_topic, safe="/:")
    item.link = rel_link
    if dry:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.stat().st_size != item.size or target.stat().st_mtime_ns != item.mtime_ns:
        shutil.copy2(item.path, target)


def should_reuse_previous_processing(prev: dict[str, Any], args: argparse.Namespace, cached_text: str) -> bool:
    ocr = dict(prev.get("ocr", {}))
    if args.summary_depth == "metadata" and args.ocr != "force":
        return False
    if args.ocr == "off" and ocr.get("needed"):
        return False
    if not ocr.get("needed"):
        return True
    if args.ocr_backend == "local" and (
        ocr.get("backend") == "vision" or ocr.get("fallback_backend") == "vision"
    ):
        return False
    confidence = ocr.get("confidence")
    low_confidence = isinstance(confidence, (int, float)) and float(confidence) < args.ocr_min_confidence
    if args.ocr_backend == "hybrid" and ocr.get("backend") == "local" and low_confidence:
        fallback_ok = ocr.get("fallback_backend") == "vision" and ocr.get("fallback_status") == "ok"
        if not (fallback_ok and cached_text.strip()):
            return False
    if cached_text.strip():
        return True
    status = str(ocr.get("status", "skipped"))
    if args.ocr_backend in {"local", "hybrid"} and status != "ok":
        return False
    return True


def process_items(items: list[FileItem], source: Path, out: Path, previous_state: dict[str, Any], taxonomy_topics: list[dict[str, Any]], args: argparse.Namespace, dry: bool) -> tuple[list[FileItem], list[dict[str, Any]], dict[str, int], dict[str, Any]]:
    previous_files = previous_state.get("files", {}) if previous_state else {}
    queue: list[dict[str, Any]] = []
    stats = {"new": 0, "changed": 0, "unchanged": 0, "deleted": 0, "ocr_planned_or_run": 0}
    current_rels = {item.rel for item in items}
    stats["deleted"] = len(set(previous_files) - current_rels)

    for item in items:
        copy_or_link(item, source, out, args, dry)
        prev = previous_files.get(item.rel)
        item.changed = not same_signature(item, prev)
        if not prev:
            stats["new"] += 1
        elif item.changed:
            stats["changed"] += 1
        else:
            stats["unchanged"] += 1

        if prev and not item.changed and not args.rebuild:
            cached_text = ""
            cached_ocr = dict(prev.get("ocr", {}))
            cache = cached_ocr.get("cache")
            if cache:
                cached_text = read_cache_text(Path(cache))
            if not should_reuse_previous_processing(prev, args, cached_text):
                prev = None

        if prev and not item.changed and not args.rebuild:
            item.summary = prev.get("summary", "")
            item.keywords = list(prev.get("keywords", []))
            item.text_source = prev.get("text_source", "cached")
            item.ocr = dict(prev.get("ocr", {}))
            item.text = cached_text
            item.document_role = prev.get("document_role", "")
            continue

        if args.summary_depth == "metadata" and args.ocr != "force":
            extracted, meta = "", {"extractor": "metadata-only"}
            full_text = ""
            ocr_info = {
                "needed": False,
                "reason": "metadata-only",
                "backend": "none",
                "status": "skipped",
                "confidence": None,
                "languages": detect_languages(item.rel, "", args.ocr_languages),
                "cache": "",
                "error": "",
            }
        else:
            extracted, meta = extract_text(item.path, item.ext, args.pdf_max_pages)
            full_text, ocr_info = maybe_ocr(item, extracted, meta, out, args, queue, dry)
        if ocr_info.get("needed"):
            stats["ocr_planned_or_run"] += 1
        item.text = full_text
        item.ocr = ocr_info
        if full_text:
            item.text_source = "ocr" if ocr_info.get("needed") and ocr_info.get("status") in {"ok", "planned"} else "extracted"
        else:
            item.text_source = "none"
        fallback = f"{Path(item.name).stem} ({item.kind})"
        item.summary = summarize_text(full_text, fallback)
        item.keywords = extract_keywords(item.rel, full_text)

    profile: dict[str, Any] = {}
    classifier_topics = taxonomy_topics
    if args.taxonomy_mode == "adaptive" and not args.taxonomy_file:
        classifier_topics, profile = build_adaptive_taxonomy(items, taxonomy_topics, args)
    else:
        profile = infer_user_profile(items)
    apply_classification(items, classifier_topics, args)
    return items, queue, stats, profile


def frontmatter(title: str, tags: list[str]) -> str:
    tag_lines = "\n".join(f"  - {tag}" for tag in tags)
    return f"---\ntitle: {title}\ncreated: {datetime.now().strftime('%Y-%m-%d')}\ntags:\n{tag_lines}\n---\n\n"


def generated_note(title: str, tags: list[str], auto_content: str) -> str:
    return frontmatter(title, tags) + f"# {title}\n\n{AUTO_BEGIN}\n{auto_content.rstrip()}\n{AUTO_END}\n"


def merge_note(path: Path, title: str, tags: list[str], auto_content: str) -> str:
    generated = generated_note(title, tags, auto_content)
    if not path.exists():
        return generated
    existing = path.read_text(encoding="utf-8", errors="replace")
    begin = existing.find(AUTO_BEGIN)
    end = existing.find(AUTO_END)
    if begin == -1 or end == -1 or end < begin:
        return generated
    begin_end = begin + len(AUTO_BEGIN)
    return existing[:begin_end] + "\n" + auto_content.rstrip() + "\n" + existing[end:]


def write_note(path: Path, title: str, tags: list[str], auto_content: str, dry: bool) -> None:
    if dry:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(merge_note(path, title, tags, auto_content), encoding="utf-8")


def key_file_score(item: FileItem) -> tuple[float, int]:
    role_weight = {
        "讲义与教材": 5,
        "论文报告": 5,
        "考试与测评": 4,
        "练习与作业": 4,
        "手写/OCR笔记": 3,
        "代码与数据": 2,
        "压缩归档": 0,
    }.get(item.document_role, 2)
    text_weight = 1 if item.text_source in {"extracted", "ocr", "cached"} else 0
    return (item.classification_confidence, role_weight + text_weight)


def table_rows(items: list[FileItem], limit: int = 200) -> str:
    rows = ["| 文件 | 大类 | 角色 | 子主题 | 摘要 | 置信度 | OCR | 大小 |", "|---|---|---|---|---|---:|---|---:|"]
    for item in items[:limit]:
        ocr_status = item.ocr.get("status", "skipped") if item.ocr else "skipped"
        label = item.name
        rows.append(
            f"| {md_file_link(item.link, label)} | {item.top_category or REVIEW_TOPIC} | {item.document_role or item.kind} | {item.subtopic or '-'} | {md_escape(item.summary)} | {item.classification_confidence:.2f} | {ocr_status} | {size_human(item.size)} |"
        )
    if len(items) > limit:
        rows.append(f"| ... | 另有 {len(items) - limit} 个文件 | 见完整 CSV 清单 |  |  |  |  |  |")
    return "\n".join(rows)


def build_home(items: list[FileItem], stats: dict[str, int], queue: list[dict[str, Any]], args: argparse.Namespace, profile: dict[str, Any]) -> str:
    topic_counts = Counter(item.topic for item in items)
    category_counts = Counter(item.top_category for item in items)
    ext_counts = Counter(item.ext for item in items)
    review_count = topic_counts.get(REVIEW_TOPIC, 0)
    entry_topics = [topic for topic, _ in topic_counts.most_common() if topic != REVIEW_TOPIC][:5]
    auto = [
        f"- 文件数量：{len(items)}",
        f"- 合计大小：{size_human(sum(item.size for item in items))}",
        f"- 存储模式：`{args.storage_mode}`",
        f"- 分类模式：`{args.taxonomy_mode}`",
        f"- 需要确认：{review_count}",
        f"- OCR 候选：{stats['ocr_planned_or_run']}",
        f"- 视觉/手写队列：{len(queue)}",
        f"- 增量状态：新增 {stats['new']}，修改 {stats['changed']}，未变 {stats['unchanged']}，删除 {stats['deleted']}",
        "",
        "## 推断用户画像",
        "",
        "- 语言：" + "、".join(profile.get("languages", [])),
        "- 可能身份/场景：" + "、".join(persona["name"] for persona in profile.get("personas", [])[:4]) if profile.get("personas") else "- 可能身份/场景：未明显识别",
        "- 主要资料场景：" + "、".join(f"{context['name']} {context['count']}" for context in profile.get("dominant_contexts", [])[:5]),
        "- 顶层分类：" + "、".join(f"{category} {category_counts[category]}" for category in ordered_top_categories(category_counts)),
        "",
        "## 推荐入口",
        "",
    ]
    auto.extend(f"- {wiki(topic)}：{topic_counts[topic]} 个文件" for topic in entry_topics)
    if review_count:
        auto.append(f"- {wiki(REVIEW_TOPIC)}：优先处理低置信度分类")
    auto.extend([
        "",
        "## 导航",
        "",
        f"- {wiki('主题总览')}",
        "- [[完整文件清单]]",
        "",
        "## 顶层分类",
        "",
    ])
    for category in ordered_top_categories(category_counts):
        auto.append(f"- {category}：{category_counts[category]} 个文件")
    auto.extend([
        "",
        "## 主题",
        "",
    ])
    for topic, count in sorted(topic_counts.items()):
        auto.append(f"- {wiki(topic)}：{count} 个文件")
    auto.extend(["", "## 下一步", ""])
    if review_count:
        auto.append(f"- 先打开 {wiki(REVIEW_TOPIC)}，确认或重跑 taxonomy。")
    auto.append("- 从推荐入口进入主题页，优先看“建议先读”。")
    auto.append("- 需要改变分类体系时，先运行 `--classification-preview` 或提供 `--taxonomy-file`。")
    auto.extend(["", "## 主要扩展名", ""])
    auto.extend(f"- `{ext}`：{count}" for ext, count in ext_counts.most_common(12))
    return "\n".join(auto)


def build_overview(items: list[FileItem]) -> str:
    by_topic: dict[str, list[FileItem]] = defaultdict(list)
    for item in items:
        by_topic[item.topic].append(item)
    rows = [
        f"> 导航：{wiki('00_首页', '首页')}",
        "",
        "| 大类 | 主题 | 文件数 | 说明 | 平均置信度 | 需要确认 | 主要角色 |",
        "|---|---|---:|---|---:|---:|---|",
    ]
    for topic, topic_items in sorted(by_topic.items(), key=lambda kv: (top_category_sort_key(kv[1][0].top_category), kv[0])):
        roles = ", ".join(f"{role} {count}" for role, count in Counter(i.document_role or i.kind for i in topic_items).most_common(4))
        avg_conf = sum(i.classification_confidence for i in topic_items) / max(len(topic_items), 1)
        review_count = sum(1 for item in topic_items if item.topic == REVIEW_TOPIC or item.classification_confidence < LOW_CONFIDENCE_THRESHOLD)
        description = topic_items[0].topic_description or TOPIC_DESCRIPTIONS.get(topic, "")
        rows.append(f"| {topic_items[0].top_category or REVIEW_TOPIC} | {wiki(topic)} | {len(topic_items)} | {md_escape(description)} | {avg_conf:.2f} | {review_count} | {roles} |")
    return "\n".join(rows)


def uses_hierarchical_output(items: list[FileItem]) -> bool:
    return any(item.topic_path for item in items)


def topic_note_path(out: Path, topic: str, items: list[FileItem], hierarchical_output: bool) -> Path:
    if hierarchical_output:
        if topic == REVIEW_TOPIC:
            return out / "00_导航" / f"{slug(REVIEW_TOPIC)}.md"
        path = list(items[0].topic_path)
        return out.joinpath(*[slug(part) for part in path], f"{slug(topic)}.md")
    return out / "10_主题" / f"{slug(topic)}.md"


def build_topic(topic: str, items: list[FileItem]) -> str:
    role_counts = Counter(item.document_role or item.kind for item in items)
    keyword_counts = Counter(keyword for item in items for keyword in item.keywords)
    subtopic_counts = Counter(item.subtopic or "未分子主题" for item in items)
    reasons = Counter(item.classification_reason for item in items if item.classification_reason)
    description = items[0].topic_description or TOPIC_DESCRIPTIONS.get(topic, "")
    review_items = [item for item in items if topic == REVIEW_TOPIC or item.classification_confidence < LOW_CONFIDENCE_THRESHOLD]
    ocr_items = [item for item in items if item.ocr.get("needed") or item.document_role in {"手写/OCR笔记", "图片扫描"}]
    key_items = sorted([item for item in items if item not in review_items], key=key_file_score, reverse=True)[:8]
    auto = [
        f"> 导航：{wiki('00_首页', '首页')} · {wiki('主题总览')}",
        "",
        f"- 顶层分类：{items[0].top_category or REVIEW_TOPIC}",
        f"- 主题说明：{description or '暂无说明'}",
        f"- 文件数量：{len(items)}",
        f"- 合计大小：{size_human(sum(item.size for item in items))}",
        f"- OCR 候选：{sum(1 for item in items if item.ocr.get('needed'))}",
        f"- 平均分类置信度：{sum(item.classification_confidence for item in items) / max(len(items), 1):.2f}",
        f"- 需要确认：{len(review_items)}",
        f"- 关键词：{', '.join(keyword for keyword, _ in keyword_counts.most_common(10)) or '暂无'}",
        "",
        "## 为什么放在这里",
        "",
    ]
    auto.extend(f"- {reason}（{count}）" for reason, count in reasons.most_common(5))
    auto.extend(["", "## 建议先读", ""])
    auto.append(table_rows(key_items, limit=8) if key_items else "暂无高置信度入口文件。")
    auto.extend(["", "## 子主题", ""])
    auto.extend(f"- {subtopic}：{count}" for subtopic, count in subtopic_counts.most_common())
    auto.extend(["", "## 资料角色", ""])
    auto.extend(f"- {role}：{count}" for role, count in role_counts.most_common())
    if ocr_items:
        auto.extend(["", "## OCR/手写/视觉材料", "", table_rows(sorted(ocr_items, key=lambda i: i.rel.lower()), limit=80)])
    if review_items:
        auto.extend(["", "## 需要确认", "", table_rows(sorted(review_items, key=lambda i: i.rel.lower()), limit=120)])
    auto.extend([
        "",
    ]
    )
    by_kind: dict[str, list[FileItem]] = defaultdict(list)
    for item in items:
        if item in review_items:
            continue
        by_kind[item.document_role or item.kind].append(item)
    for kind in KIND_ORDER:
        if kind in by_kind:
            auto.extend(["", f"## {kind}", "", table_rows(sorted(by_kind[kind], key=lambda i: i.rel.lower()))])
    for kind in sorted(set(by_kind) - set(KIND_ORDER)):
        auto.extend(["", f"## {kind}", "", table_rows(sorted(by_kind[kind], key=lambda i: i.rel.lower()))])
    return "\n".join(auto)


def write_csv_manifest(path: Path, items: list[FileItem], args: argparse.Namespace, dry: bool) -> None:
    if dry:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "top_category", "topic", "subtopic", "document_role", "classification_confidence", "classification_reason",
            "kind", "name", "extension", "size_bytes", "mtime_ns", "relative_path",
            "absolute_path", "storage_mode", "storage_path", "link", "text_source", "ocr_status", "summary",
        ])
        for item in items:
            writer.writerow([
                item.top_category,
                item.topic,
                item.subtopic,
                item.document_role,
                item.classification_confidence,
                item.classification_reason,
                item.kind,
                item.name,
                item.ext,
                item.size,
                item.mtime_ns,
                item.rel,
                str(item.path),
                args.storage_mode,
                item.storage_path,
                item.link,
                item.text_source,
                item.ocr.get("status", "skipped") if item.ocr else "skipped",
                item.summary,
            ])


def state_record(item: FileItem) -> dict[str, Any]:
    record = {
        "relative_path": item.rel,
        "absolute_path": str(item.path),
        "name": item.name,
        "extension": item.ext,
        "top_category": item.top_category,
        "topic": item.topic,
        "subtopic": item.subtopic,
        "document_role": item.document_role,
        "classification_confidence": item.classification_confidence,
        "classification_reason": item.classification_reason,
        "topic_description": item.topic_description,
        "topic_path": item.topic_path,
        "folder_topic": item.folder_topic,
        "kind": item.kind,
        "size": item.size,
        "mtime_ns": item.mtime_ns,
        "sha256": item.digest,
        "storage_path": item.storage_path,
        "link": item.link,
        "text_source": item.text_source,
        "summary": item.summary,
        "keywords": item.keywords,
        "ocr": item.ocr,
    }
    return record


def write_state(path: Path, source: Path, out: Path, items: list[FileItem], args: argparse.Namespace, dry: bool, profile: dict[str, Any]) -> None:
    if dry:
        return
    state = {
        "version": VERSION,
        "generated_at": now_iso(),
        "source": str(source),
        "knowledge_folder": str(out),
        "storage_mode": args.storage_mode,
        "summary_depth": args.summary_depth,
        "taxonomy_mode": args.taxonomy_mode,
        "taxonomy_file": args.taxonomy_file,
        "profile": profile,
        "files": {item.rel: state_record(item) for item in items},
        "markers": {"begin": AUTO_BEGIN, "end": AUTO_END},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_user_taxonomy(out: Path, args: argparse.Namespace, dry: bool) -> None:
    if dry or not args.taxonomy_file:
        return
    source = Path(args.taxonomy_file).expanduser()
    if not source.exists():
        return
    target = out / "90_系统" / "user_taxonomy.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")


def write_queue(path: Path, queue: list[dict[str, Any]], dry: bool) -> None:
    if dry:
        return
    if not queue:
        if path.exists():
            path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for entry in queue:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def ensure_out(out: Path, dry: bool) -> None:
    if dry:
        return
    (out / "00_导航").mkdir(parents=True, exist_ok=True)
    (out / "90_系统" / "ocr_cache").mkdir(parents=True, exist_ok=True)


def require_arg(value: str | None, flag: str, mode: str) -> str:
    if value:
        return value
    raise SystemExit(f"{flag} is required for {mode}.")


def resolve_output(vault: Path, knowledge_folder: str) -> Path:
    out = (vault / knowledge_folder).resolve()
    vault_resolved = vault.resolve()
    if out != vault_resolved and vault_resolved not in out.parents:
        raise SystemExit(f"Knowledge folder must stay inside the vault: {knowledge_folder}")
    return out


def backup_root(vault: Path) -> Path:
    return vault / ".knowledge-vault-backups"


def backup_stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def unique_backup_path(vault: Path, knowledge_folder: str, reason: str) -> Path:
    root = backup_root(vault)
    base = f"{slug(knowledge_folder)}-{backup_stamp()}-{slug(reason)}"
    candidate = root / base
    counter = 2
    while candidate.exists():
        candidate = root / f"{base}-{counter}"
        counter += 1
    return candidate


def create_backup(target: Path, vault: Path, knowledge_folder: str, reason: str) -> Path | None:
    if not target.exists():
        return None
    destination = unique_backup_path(vault, knowledge_folder, reason)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(target, destination, copy_function=shutil.copy2)
    return destination


def find_backups(vault: Path, knowledge_folder: str) -> list[Path]:
    root = backup_root(vault)
    if not root.exists():
        return []
    prefix = f"{slug(knowledge_folder)}-"
    return sorted([path for path in root.iterdir() if path.is_dir() and path.name.startswith(prefix)], reverse=True)


def list_backups_command(args: argparse.Namespace) -> int:
    vault = Path(require_arg(args.vault, "--vault", "--list-backups")).expanduser().resolve()
    backups = find_backups(vault, args.knowledge_folder)
    print("[BACKUPS] Knowledge Vault Organizer")
    print(f"Vault: {vault}")
    print(f"Knowledge folder: {args.knowledge_folder}")
    if not backups:
        print("No backups found.")
        return 0
    for backup in backups:
        print(backup)
    return 0


def restore_backup_command(args: argparse.Namespace) -> int:
    if not args.confirmed:
        raise SystemExit("Refusing to restore without --confirmed. Review the selected backup with --list-backups first, then rerun with --confirmed.")
    vault = Path(require_arg(args.vault, "--vault", "--restore-backup")).expanduser().resolve()
    backup = Path(args.restore_backup).expanduser().resolve()
    out = resolve_output(vault, args.knowledge_folder)
    if not backup.exists() or not backup.is_dir():
        raise SystemExit(f"Backup folder does not exist: {backup}")
    if not vault.exists():
        raise SystemExit(f"Vault folder does not exist: {vault}")

    current_backup = create_backup(out, vault, args.knowledge_folder, "pre-restore")
    if out.exists():
        shutil.rmtree(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(backup, out, copy_function=shutil.copy2)
    print("[RESTORED] Knowledge Vault Organizer")
    print(f"Restored backup: {backup}")
    print(f"Target folder: {out}")
    if current_backup:
        print(f"Pre-restore backup: {current_backup}")
    return 0


def print_intake_report(args: argparse.Namespace) -> int:
    source = Path(require_arg(args.source, "--source", "--intake")).expanduser().resolve()
    vault = Path(args.vault).expanduser().resolve() if args.vault else None
    if not source.exists() or not source.is_dir():
        raise SystemExit(f"Source folder does not exist: {source}")

    items = collect(source, 0)
    ext_counts = Counter(item.ext for item in items)
    topic_counts = Counter(item.topic for item in items)
    kind_counts = Counter(item.kind for item in items)
    ocr_candidates = [item for item in items if item.ext in IMAGE_EXTS or item.ext == "pdf"]
    handwriting_candidates = [item for item in items if has_handwriting_hint(item.rel)]

    print("[INTAKE] Knowledge Vault Organizer")
    print(f"Source: {source}")
    print(f"Files: {len(items)} ({size_human(sum(item.size for item in items))})")
    print("Top extensions: " + (", ".join(f"{ext} {count}" for ext, count in ext_counts.most_common(12)) or "none"))
    print("Provisional folder/type topics: " + (", ".join(f"{topic} {count}" for topic, count in topic_counts.most_common(8)) or "none"))
    print("Top kinds: " + (", ".join(f"{kind} {count}" for kind, count in kind_counts.most_common(8)) or "none"))
    print(f"OCR/scan candidates: {len(ocr_candidates)}")
    print(f"Handwriting hint candidates: {len(handwriting_candidates)}")

    if vault:
        out = resolve_output(vault, args.knowledge_folder)
        state_path = out / "90_系统" / ".knowledge-vault-state.json"
        backups = find_backups(vault, args.knowledge_folder)
        print(f"Vault: {vault} ({'exists' if vault.exists() else 'missing'})")
        print(f"Knowledge folder: {out} ({'exists' if out.exists() else 'new'})")
        print(f"Existing state file: {'yes' if state_path.exists() else 'no'}")
        print(f"Available backups: {len(backups)}")
    else:
        print("Vault: not provided")
        print(f"Knowledge folder name: {args.knowledge_folder}")

    print("")
    print("Recommended defaults:")
    print("- storage mode: index")
    print("- summary depth: content")
    print("- OCR backend: local")
    print("- handwriting: auto")
    print("- backup: auto")
    print("- taxonomy mode: adaptive")
    print("")
    print("Ask the user before writing:")
    if not vault:
        print("- Which Obsidian vault should receive the generated knowledge folder?")
    print("- What is the user's current role or main work direction?")
    print("- Is this source mainly course files, work files, private files, or a mix?")
    print("- For sensitive private documents, should content extraction/OCR be limited to metadata only?")
    print("- Is `index` mode acceptable, or should files be copied into the vault?")
    print("- Should OCR/handwriting use local-only processing or allow a vision/API adapter?")
    print("- Is the knowledge folder name correct?")
    print("- Run --classification-preview and ask whether the proposed knowledge themes match the user's mental model.")
    print("- After dry-run, do they approve the real write with --confirmed?")
    return 0


def print_hierarchical_taxonomy_tree(taxonomy_topics: list[dict[str, Any]]) -> None:
    hierarchical = [topic for topic in taxonomy_topics if topic.get("hierarchy_path")]
    if not hierarchical:
        return
    print("当前分级树:")
    printed: set[tuple[str, ...]] = set()
    for topic in sorted(hierarchical, key=lambda t: tuple([*t.get("hierarchy_path", []), t["name"]])):
        path = [str(part) for part in topic.get("hierarchy_path", [])]
        for idx, part in enumerate(path, start=1):
            prefix = tuple(path[:idx])
            if prefix not in printed:
                print(f"{'  ' * (idx - 1)}- {part}")
                printed.add(prefix)
        print(f"{'  ' * len(path)}- {topic['name']}")
    print("")


def print_suggested_new_categories(items: list[FileItem], taxonomy_topics: list[dict[str, Any]]) -> None:
    if not any(topic.get("strict_taxonomy") for topic in taxonomy_topics):
        return
    suggestions = Counter()
    for item in items:
        if item.topic == REVIEW_TOPIC:
            suggestion, _, _, _ = suggested_topic_for_item(item)
            if suggestion and suggestion != REVIEW_TOPIC:
                suggestions[suggestion] += 1
    print("建议新增类目（仅预览，不会自动写入）:")
    if not suggestions:
        print("- 无")
        print("")
        return
    for name, count in suggestions.most_common(8):
        print(f"- {name}: {count} files")
    print("")


def classification_preview_command(args: argparse.Namespace) -> int:
    source = Path(require_arg(args.source, "--source", "--classification-preview")).expanduser().resolve()
    vault = Path(args.vault).expanduser().resolve() if args.vault else source
    out = resolve_output(vault, args.knowledge_folder) if args.vault else source / ".knowledge-vault-preview"
    if not source.exists() or not source.is_dir():
        raise SystemExit(f"Source folder does not exist: {source}")
    taxonomy_topics = load_taxonomy(args)
    previous_state = load_state(out / "90_系统" / ".knowledge-vault-state.json") if args.vault else {}
    items = collect(source, args.hash_size_limit_mb)
    items, queue, stats, profile = process_items(items, source, out, previous_state, taxonomy_topics, args, dry=True)
    by_topic: dict[str, list[FileItem]] = defaultdict(list)
    for item in items:
        by_topic[item.topic].append(item)

    print("[CLASSIFICATION PREVIEW] Knowledge Vault Organizer")
    print(f"Source: {source}")
    print(f"Taxonomy mode: {args.taxonomy_mode}")
    print(f"Files: {len(items)} ({size_human(sum(item.size for item in items))})")
    print(f"OCR candidates planned: {stats['ocr_planned_or_run']}")
    print(f"Vision/handwriting queue planned: {len(queue)}")
    print("")
    print_profile_report(profile)
    print("")
    print_hierarchical_taxonomy_tree(taxonomy_topics)
    category_counts = Counter(item.top_category for item in items)
    print("Top-level categories:")
    for category in ordered_top_categories(category_counts):
        print(f"- {category}: {category_counts[category]} files")
    print("")
    print("Proposed knowledge themes:")
    for topic, topic_items in sorted(by_topic.items(), key=lambda kv: (top_category_sort_key(kv[1][0].top_category), kv[0] == REVIEW_TOPIC, kv[0])):
        avg_conf = sum(i.classification_confidence for i in topic_items) / max(len(topic_items), 1)
        description = topic_items[0].topic_description or TOPIC_DESCRIPTIONS.get(topic, "")
        print(f"- [{topic_items[0].top_category}] {topic}: {len(topic_items)} files, avg confidence {avg_conf:.2f}")
        if description:
            print(f"  about: {description}")
        for item in sorted(topic_items, key=lambda i: i.classification_confidence, reverse=True)[:5]:
            print(f"  - {item.rel} [{item.document_role}, {item.classification_confidence:.2f}] {item.classification_reason}")
    review_count = len(by_topic.get(REVIEW_TOPIC, []))
    print("")
    print(f"Needs user review: {review_count}")
    if review_count:
        for item in by_topic[REVIEW_TOPIC][:10]:
            print(f"- {item.rel}: {item.classification_reason}")
    print("")
    print_suggested_new_categories(items, taxonomy_topics)
    print("")
    print("Next step: ask the user whether these themes are useful. If not, adjust with --taxonomy-file or choose --taxonomy-mode folder/custom before dry-run.")
    return 0


def profile_preview_command(args: argparse.Namespace) -> int:
    source = Path(require_arg(args.source, "--source", "--profile-preview")).expanduser().resolve()
    vault = Path(args.vault).expanduser().resolve() if args.vault else source
    out = resolve_output(vault, args.knowledge_folder) if args.vault else source / ".knowledge-vault-preview"
    if not source.exists() or not source.is_dir():
        raise SystemExit(f"Source folder does not exist: {source}")
    taxonomy_topics = load_taxonomy(args)
    previous_state = load_state(out / "90_系统" / ".knowledge-vault-state.json") if args.vault else {}
    items = collect(source, args.hash_size_limit_mb)
    items, queue, stats, profile = process_items(items, source, out, previous_state, taxonomy_topics, args, dry=True)

    print("[PROFILE PREVIEW] Knowledge Vault Organizer")
    print(f"Source: {source}")
    print(f"Files: {len(items)} ({size_human(sum(item.size for item in items))})")
    print(f"OCR candidates planned: {stats['ocr_planned_or_run']}")
    print(f"Vision/handwriting queue planned: {len(queue)}")
    print("")
    print_profile_report(profile)
    print("")
    print("Next step: run --classification-preview to inspect exact topic placement before any dry-run/write.")
    return 0


def build(args: argparse.Namespace) -> int:
    source = Path(require_arg(args.source, "--source", "build")).expanduser().resolve()
    vault = Path(require_arg(args.vault, "--vault", "build")).expanduser().resolve()
    out = resolve_output(vault, args.knowledge_folder)
    if not source.exists() or not source.is_dir():
        raise SystemExit(f"Source folder does not exist: {source}")
    if not args.dry_run and not vault.exists():
        raise SystemExit(f"Vault folder does not exist: {vault}")
    if not args.dry_run and not args.confirmed:
        raise SystemExit("Refusing to write without --confirmed. Run --intake and --dry-run first, summarize the plan for the user, then rerun with --confirmed after approval.")

    state_path = out / "90_系统" / ".knowledge-vault-state.json"
    previous_state = {} if args.rebuild else load_state(state_path)
    taxonomy_topics = load_taxonomy(args)
    items = collect(source, args.hash_size_limit_mb)
    backup_path = None
    if not args.dry_run and args.backup == "auto":
        backup_path = create_backup(out, vault, args.knowledge_folder, "pre-write")
    ensure_out(out, args.dry_run)
    items, queue, stats, profile = process_items(items, source, out, previous_state, taxonomy_topics, args, args.dry_run)

    by_topic: dict[str, list[FileItem]] = defaultdict(list)
    for item in items:
        by_topic[item.topic].append(item)

    write_note(out / "00_首页.md", "00_首页", ["knowledge-vault", "home"], build_home(items, stats, queue, args, profile), args.dry_run)
    write_note(out / "00_导航" / "主题总览.md", "主题总览", ["knowledge-vault", "overview"], build_overview(items), args.dry_run)
    hierarchical_output = uses_hierarchical_output(items)
    for topic, topic_items in sorted(by_topic.items()):
        sorted_topic_items = sorted(topic_items, key=lambda i: i.rel.lower())
        write_note(topic_note_path(out, topic, sorted_topic_items, hierarchical_output), topic, ["knowledge-vault", slug(topic)], build_topic(topic, sorted_topic_items), args.dry_run)
    write_csv_manifest(out / "90_系统" / "完整文件清单.csv", items, args, args.dry_run)
    write_user_taxonomy(out, args, args.dry_run)
    write_queue(out / "90_系统" / "vision_ocr_queue.jsonl", queue, args.dry_run)
    write_state(state_path, source, out, items, args, args.dry_run, profile)

    print_summary(source, out, items, stats, queue, args, backup_path, profile)
    return 0


def print_summary(source: Path, out: Path, items: list[FileItem], stats: dict[str, int], queue: list[dict[str, Any]], args: argparse.Namespace, backup_path: Path | None, profile: dict[str, Any]) -> None:
    mode = "DRY RUN" if args.dry_run else "DONE"
    print(f"[{mode}] Knowledge Vault Organizer")
    print(f"Source: {source}")
    print(f"Vault output: {out}")
    print(f"Files: {len(items)} ({size_human(sum(item.size for item in items))})")
    print(f"Storage mode: {args.storage_mode}")
    print(f"Taxonomy mode: {args.taxonomy_mode}")
    print("Profile: " + ", ".join(persona["name"] for persona in profile.get("personas", [])[:3]) if profile.get("personas") else "Profile: not obvious")
    print(f"Changes: new={stats['new']} changed={stats['changed']} unchanged={stats['unchanged']} deleted={stats['deleted']}")
    print(f"Needs review: {sum(1 for item in items if item.topic == REVIEW_TOPIC or item.classification_confidence < LOW_CONFIDENCE_THRESHOLD)}")
    print(f"OCR candidates: {stats['ocr_planned_or_run']}")
    print(f"Vision/handwriting queue: {len(queue)}")
    print(f"Entry note: {out / '00_首页.md'}")
    print(f"Manifest: {out / '90_系统' / '完整文件清单.csv'}")
    print(f"Backup: {backup_path if backup_path else 'none'}")
    if queue:
        print(f"Vision queue: {out / '90_系统' / 'vision_ocr_queue.jsonl'}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build an Obsidian-first knowledge vault from a messy local folder.")
    parser.add_argument("--source", help="Source folder to index.")
    parser.add_argument("--vault", help="Target Obsidian vault folder.")
    parser.add_argument("--knowledge-folder", default="资料整理知识库", help="Generated folder inside the vault.")
    parser.add_argument("--storage-mode", choices=["index", "copy"], default="index", help="Link originals or copy files into the vault.")
    parser.add_argument("--summary-depth", choices=["metadata", "content"], default="content", help="Use metadata only or extracted/OCR text summaries.")
    parser.add_argument("--ocr", choices=["off", "auto", "force"], default="auto", help="OCR behavior.")
    parser.add_argument("--ocr-backend", choices=["hybrid", "local", "vision"], default="local", help="OCR backend routing.")
    parser.add_argument("--ocr-languages", default="auto", help="Tesseract language list or auto.")
    parser.add_argument("--local-ocr-command", help="Local OCR command template using {input}, {output}, {langs}, and {reason}. The command must write recognized text to {output}.")
    parser.add_argument("--handwriting", choices=["off", "auto", "force"], default="auto", help="Flag handwriting candidates for local OCR or explicitly approved fallback.")
    parser.add_argument("--intake", action="store_true", help="Inspect source/vault and print questions/recommended defaults without writing.")
    parser.add_argument("--profile-preview", action="store_true", help="Infer user profile, languages, dominant contexts, and suggested topics without writing.")
    parser.add_argument("--classification-preview", action="store_true", help="Preview content-aware knowledge themes without writing.")
    parser.add_argument("--taxonomy-mode", choices=["adaptive", "folder", "custom"], default="adaptive", help="How to choose knowledge topics.")
    parser.add_argument("--taxonomy-file", help="JSON taxonomy file for custom or user-approved topics.")
    parser.add_argument("--max-adaptive-topics", type=int, default=36, help="Maximum dynamic topics inferred in adaptive taxonomy mode.")
    parser.add_argument("--confirmed", action="store_true", help="Required for any real write or restore after user approval.")
    parser.add_argument("--backup", choices=["auto", "off"], default="auto", help="Back up existing generated folder before real writes.")
    parser.add_argument("--list-backups", action="store_true", help="List backups for the vault and knowledge folder without writing.")
    parser.add_argument("--restore-backup", help="Restore the selected backup folder into the knowledge folder. Requires --confirmed.")
    parser.add_argument("--dry-run", action="store_true", help="Report planned writes and OCR routing without writing.")
    parser.add_argument("--rebuild", action="store_true", help="Ignore previous state and regenerate generated sections.")
    parser.add_argument("--hash-size-limit-mb", type=int, default=128, help="Hash files up to this size; -1 hashes all files.")
    parser.add_argument("--pdf-max-pages", type=int, default=8, help="Maximum PDF pages for text extraction.")
    parser.add_argument("--pdf-text-min-chars", type=int, default=80, help="Minimum extracted chars per PDF page before OCR is considered.")
    parser.add_argument("--ocr-max-pages", type=int, default=4, help="Maximum PDF pages rendered for local OCR.")
    parser.add_argument("--ocr-min-confidence", type=float, default=55.0, help="Local OCR confidence below this queues vision fallback in hybrid mode.")
    parser.add_argument("--ocr-timeout-ms", type=int, default=120000, help="Local OCR worker timeout.")
    parser.add_argument("--vision-command", help="External vision OCR command template using {input}, {output}, {langs}, and {reason}.")
    parser.add_argument("--vision-timeout-ms", type=int, default=180000, help="External vision OCR command timeout.")
    parser.add_argument("--node", help="Path to node executable for scripts/ocr_worker.js.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_backups:
        return list_backups_command(args)
    if args.restore_backup:
        return restore_backup_command(args)
    if args.intake:
        return print_intake_report(args)
    if args.profile_preview:
        return profile_preview_command(args)
    if args.classification_preview:
        return classification_preview_command(args)
    return build(args)


if __name__ == "__main__":
    raise SystemExit(main())
