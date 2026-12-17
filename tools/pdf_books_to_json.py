#!/usr/bin/env python3
"""Convert curriculum PDFs into page-preserving JSON for reviewed ingestion."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None


def clean_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value or "").replace("\x00", "")
    value = re.sub(r"[\u200b-\u200f\ufeff]", "", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def printed_page_number(text: str) -> int | None:
    for line in (line.strip() for line in text.splitlines()[:6]):
        match = re.fullmatch(r"[\[\(]?([0-9٠-٩]{1,3})[\]\)]?", line)
        if match:
            digits = match.group(1).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
            return int(digits)
    return None


def run_ocr(page: Any, language: str, dpi: int) -> str:
    if not shutil.which("tesseract"):
        raise RuntimeError("--ocr was requested but tesseract is not installed")
    pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
    proc = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", language, "--psm", "6"],
        input=pix.tobytes("png"), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[-1000:])
    return clean_text(proc.stdout.decode("utf-8", "replace"))


def convert_book(book_id: str, title: str, subject: str, source: Path,
                 output_dir: Path, use_ocr: bool = False,
                 ocr_language: str = "ara+eng", dpi: int = 180) -> dict[str, Any]:
    if fitz is None:
        raise RuntimeError("PyMuPDF is required. Install it with: pip install PyMuPDF")
    if not source.is_file():
        raise FileNotFoundError(source)
    pages: list[dict[str, Any]] = []
    counts = {"pdf_text": 0, "ocr_unreviewed": 0, "none": 0}
    with fitz.open(source) as document:
        for index, page in enumerate(document, start=1):
            text = clean_text(page.get_text("text", sort=True))
            method = "pdf_text" if len(text) >= 35 else "none"
            if method == "none" and use_ocr:
                text = run_ocr(page, ocr_language, dpi)
                method = "ocr_unreviewed" if text else "none"
            counts[method] += 1
            pages.append({
                "pdf_page": index,
                "printed_page": printed_page_number(text),
                "text": text,
                "extraction_method": method,
                "requires_ocr": method == "none",
                "needs_review": method == "ocr_unreviewed",
                "char_count": len(text),
            })
        page_count = len(document)
    payload = {
        "schema_version": "1.0",
        "book_id": book_id,
        "title": title,
        "grade": "السادس العلمي / السادس الإعدادي",
        "subject": subject,
        "source_file": source.name,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "pdf_page_count": page_count,
        "extraction_summary": counts,
        "pages": pages,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / f"{book_id}.json"
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"book_id": book_id, "json_file": destination.name, "pdf_pages": page_count, **counts}


def parse_book(value: str) -> tuple[str, str, str, Path]:
    parts = value.split("|", 3)
    if len(parts) != 4 or not all(part.strip() for part in parts):
        raise argparse.ArgumentTypeError("book must be ID|TITLE|SUBJECT|PDF_PATH")
    return parts[0].strip(), parts[1].strip(), parts[2].strip(), Path(parts[3]).expanduser()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book", action="append", type=parse_book, required=True,
                        help="Repeat: ID|TITLE|SUBJECT|PDF_PATH")
    parser.add_argument("--output-dir", type=Path, default=Path("data/book_json"))
    parser.add_argument("--ocr", action="store_true", help="OCR image-only pages; output remains unreviewed")
    parser.add_argument("--ocr-language", default="ara+eng")
    parser.add_argument("--dpi", type=int, default=180)
    args = parser.parse_args(argv)
    if args.dpi < 100 or args.dpi > 400:
        parser.error("--dpi must be between 100 and 400")
    try:
        results = [convert_book(*book, args.output_dir, args.ocr, args.ocr_language, args.dpi)
                   for book in args.book]
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"status": "ok", "books": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
