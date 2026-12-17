#!/usr/bin/env python3
"""Convert curriculum PDFs into page-preserving, review-gated JSON."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from pypdf import PdfReader

try:
    import fitz  # PyMuPDF, needed only when OCR is requested
except ImportError:  # pragma: no cover - optional unless --ocr is used
    fitz = None


def clean_text(value: str) -> str:
    """Normalize Arabic presentation forms while preserving page text."""
    value = unicodedata.normalize("NFKC", value or "").replace("\x00", "")
    value = re.sub(r"[\u200b-\u200f\ufeff]", "", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = "\n".join(line.rstrip() for line in value.splitlines())
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def extraction_warnings(text: str) -> list[str]:
    """Return warnings for text streams that cannot be trusted as-is."""
    warnings: list[str] = []
    if any(unicodedata.category(char) == "Co" for char in text):
        warnings.append("private_use_font_glyphs")
    if "\ufffd" in text:
        warnings.append("replacement_characters")
    return warnings


def printed_page_number(text: str) -> int | None:
    """Find a standalone printed page number near the top or bottom."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    candidates = lines[:8] + lines[-8:]
    digit_map = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    for line in candidates:
        match = re.fullmatch(r"[\[\(]?([0-9٠-٩]{1,3})[\]\)]?", line)
        if match:
            return int(match.group(1).translate(digit_map))
    return None


def normalize_printed_page_numbers(pages: list[dict[str, Any]]) -> int:
    """Null out isolated page-number guesses that conflict with the book sequence."""
    offsets = [
        page["printed_page"] - page["pdf_page"]
        for page in pages
        if page.get("printed_page") is not None
    ]
    if not offsets:
        return 0
    common_offset, _ = Counter(offsets).most_common(1)[0]
    rejected = 0
    for page in pages:
        printed = page.get("printed_page")
        if printed is not None and printed - page["pdf_page"] != common_offset:
            page["printed_page"] = None
            page["quality_flags"].append("printed_page_outlier_ignored")
            rejected += 1
    return rejected


def run_ocr(page: Any, language: str, dpi: int) -> str:
    if fitz is None:
        raise RuntimeError("PyMuPDF is required for --ocr")
    if not shutil.which("tesseract"):
        raise RuntimeError("--ocr was requested but tesseract is not installed")
    pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
    proc = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", language, "--psm", "6"],
        input=pix.tobytes("png"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[-1000:])
    return clean_text(proc.stdout.decode("utf-8", "replace"))


def convert_book(
    book_id: str,
    title: str,
    subject: str,
    source: Path,
    output_dir: Path,
    use_ocr: bool = False,
    ocr_language: str = "ara+eng",
    dpi: int = 180,
    force_ocr: bool = False,
) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", book_id or ""):
        raise ValueError("book_id must contain only ASCII letters, digits, '_' or '-' and start with a letter or digit")
    destination = output_dir / f"{book_id}.json"
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing JSON: {destination}")
    if not source.is_file():
        raise FileNotFoundError(source)
    if use_ocr and fitz is None:
        raise RuntimeError("PyMuPDF is required for --ocr")

    reader = PdfReader(str(source), strict=False)
    rendered_doc = fitz.open(source) if use_ocr else None
    pages: list[dict[str, Any]] = []
    counts = {"pypdf_text": 0, "ocr_unreviewed": 0, "none": 0, "requires_ocr": 0}

    try:
        for index, pdf_page in enumerate(reader.pages, start=1):
            text = clean_text(pdf_page.extract_text() or "")
            warnings = extraction_warnings(text)
            extraction_method = "pypdf_text" if len(text) >= 35 else "none"
            if extraction_method == "none":
                warnings.append("no_extractable_text")
            if force_ocr and extraction_method != "none":
                warnings.append("force_ocr_requested")
            requires_ocr = extraction_method == "none" or bool(warnings) or force_ocr

            if use_ocr and requires_ocr:
                assert rendered_doc is not None
                ocr_text = run_ocr(rendered_doc[index - 1], ocr_language, dpi)
                if len(ocr_text) >= 35:
                    text = ocr_text
                    extraction_method = "ocr_unreviewed"
                    requires_ocr = False
                    warnings = [*warnings, "ocr_output_unreviewed"]
                else:
                    warnings.append("ocr_returned_insufficient_text")
                    requires_ocr = True

            if extraction_method == "none":
                counts["none"] += 1
            elif extraction_method == "pypdf_text":
                counts["pypdf_text"] += 1
            else:
                counts["ocr_unreviewed"] += 1
            if requires_ocr:
                counts["requires_ocr"] += 1

            pages.append(
                {
                    "pdf_page": index,
                    "printed_page": printed_page_number(text),
                    "text": text,
                    "extraction_method": extraction_method,
                    "requires_ocr": requires_ocr,
                    "needs_review": True,
                    "approved": False,
                    "quality_flags": warnings,
                    "char_count": len(text),
                }
            )
    finally:
        if rendered_doc is not None:
            rendered_doc.close()

    rejected_page_numbers = normalize_printed_page_numbers(pages)
    payload = {
        "schema_version": "1.1",
        "book_id": book_id,
        "title": title,
        "grade": "السادس العلمي / السادس الإعدادي",
        "subject": subject,
        "source_file": source.name,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "pdf_page_count": len(reader.pages),
        "extraction_method_default": "pypdf + NFKC normalization",
        "extraction_summary": {
            "pypdf_text_pages": counts["pypdf_text"],
            "ocr_unreviewed_pages": counts["ocr_unreviewed"],
            "no_text_pages": counts["none"],
            "pages_requiring_ocr": counts["requires_ocr"],
            "extracted_characters": sum(page["char_count"] for page in pages),
            "approved_pages": 0,
            "printed_page_outliers_ignored": rejected_page_numbers,
        },
        "pages": pages,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "book_id": book_id,
        "json_file": destination.name,
        "pdf_pages": len(reader.pages),
        **payload["extraction_summary"],
    }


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
    parser.add_argument("--ocr", action="store_true",
                        help="OCR pages with no text or suspicious glyphs; output remains unreviewed")
    parser.add_argument("--force-ocr", action="store_true",
                        help="OCR every page (use for PDFs with a known broken text layer)")
    parser.add_argument("--ocr-language", default="ara+eng")
    parser.add_argument("--dpi", type=int, default=180)
    args = parser.parse_args(argv)
    if args.dpi < 100 or args.dpi > 400:
        parser.error("--dpi must be between 100 and 400")
    try:
        results = [
            convert_book(*book, args.output_dir, args.ocr or args.force_ocr,
                         args.ocr_language, args.dpi, args.force_ocr)
            for book in args.book
        ]
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"status": "ok", "books": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
