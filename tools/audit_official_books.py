#!/usr/bin/env python3
"""Download and inspect candidate textbook PDFs without retaining or publishing the files."""
from __future__ import annotations

import ast
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import quote, urlparse

import fitz
import requests

ROOT = Path(__file__).resolve().parents[1]
BOT_SOURCE = ROOT / "bot.py"
MAX_BYTES = 160 * 1024 * 1024
MIN_BYTES = 100 * 1024
CHUNK_BYTES = 1024 * 1024


def literal_assignment(tree: ast.Module, name: str):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise RuntimeError(f"Missing literal assignment: {name}")


def load_manifest():
    tree = ast.parse(BOT_SOURCE.read_text(encoding="utf-8"), filename=str(BOT_SOURCE))
    books = list(literal_assignment(tree, "SIXTH_SCIENTIFIC_BOOKS"))
    pending = literal_assignment(tree, "SIXTH_SCIENTIFIC_BOOKS_PENDING")
    known = {str(item.get("drive_id") or "") for item in books}
    for item in pending:
        file_id = str(item.get("backup_drive_id") or "")
        if file_id and file_id not in known:
            books.append({
                "drive_id": file_id,
                "subject": item["subject"],
                "title": item["title"],
                "pages": item.get("backup_pages"),
                "page_claim_values": item.get("page_claim_values", []),
                "year": item.get("year"),
                "edition_label": item.get("edition_label", ""),
            })
            known.add(file_id)
    markers = literal_assignment(tree, "_BOOK_MARKERS")
    return books, markers


def allowed_google_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return (
        host in {"drive.google.com", "drive.usercontent.google.com", "docs.google.com"}
        or host.endswith(".googleusercontent.com")
    )


def download_pdf(file_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{15,80}", file_id):
        raise RuntimeError("invalid Drive file ID")
    session = requests.Session()
    session.headers.update({"User-Agent": "UstazTextbookAudit/1.0"})
    temp_path = None
    try:
        url = "https://drive.google.com/uc?export=download&id=" + quote(file_id)
        for attempt in range(2):
            with session.get(url, stream=True, allow_redirects=True, timeout=(20, 120)) as response:
                if not allowed_google_host(response.url):
                    raise RuntimeError("download redirected outside Google Drive")
                response.raise_for_status()
                length = response.headers.get("Content-Length", "")
                if length.isdigit() and int(length) > MAX_BYTES:
                    raise RuntimeError(f"file exceeds {MAX_BYTES // (1024 * 1024)} MiB")

                iterator = response.iter_content(chunk_size=CHUNK_BYTES)
                first = next(iterator, b"")
                if not first.startswith(b"%PDF-"):
                    html_parts = [first]
                    html_size = len(first)
                    for part in iterator:
                        html_parts.append(part)
                        html_size += len(part)
                        if html_size >= 3 * 1024 * 1024:
                            break
                    html = b"".join(html_parts).decode("utf-8", errors="ignore")
                    token = ""
                    for cookie in session.cookies:
                        if cookie.name.startswith("download_warning"):
                            token = cookie.value
                            break
                    if not token:
                        match = re.search(
                            r"""name=["']confirm["']\s+value=["']([^"']+)""", html
                        ) or re.search(r"[?&]confirm=([A-Za-z0-9_-]+)", html)
                        if match:
                            token = match.group(1)
                    if token and attempt == 0:
                        url = (
                            "https://drive.google.com/uc?export=download&id="
                            + quote(file_id) + "&confirm=" + quote(token)
                        )
                        continue
                    raise RuntimeError("Drive did not return a PDF or a usable confirmation token")

                with tempfile.NamedTemporaryFile(
                    prefix="ustaz-book-audit-", suffix=".pdf", delete=False
                ) as output:
                    temp_path = Path(output.name)
                    size = len(first)
                    output.write(first)
                    if size > MAX_BYTES:
                        raise RuntimeError("file exceeds download size limit")
                    for part in iterator:
                        if not part:
                            continue
                        size += len(part)
                        if size > MAX_BYTES:
                            raise RuntimeError("file exceeds download size limit")
                        output.write(part)
                if size < MIN_BYTES:
                    raise RuntimeError("downloaded file is too small to be a textbook PDF")
                with temp_path.open("rb") as handle:
                    if handle.read(5) != b"%PDF-":
                        raise RuntimeError("download is not a valid PDF")
                return temp_path
        raise RuntimeError("download attempts exhausted")
    except Exception:
        if temp_path:
            temp_path.unlink(missing_ok=True)
        raise
    finally:
        session.close()


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    for old, new in {
        "أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي",
    }.items():
        value = value.replace(old, new)
    return re.sub(r"\s+", " ", value).lower()



def ocr_cover_pages(path: Path, subject: str) -> tuple[str, int]:
    """OCR a small number of image-only opening pages on the ephemeral CI runner."""
    languages = {
        "english": "eng",
        "french": "ara+fra+eng",
    }.get(subject, "ara+eng")
    output = []
    processed = 0
    with fitz.open(str(path)) as doc:
        for index in range(min(8, len(doc))):
            page = doc[index]
            native_text = page.get_text("text") or ""
            if len(native_text.strip()) >= 80:
                continue
            pixmap = page.get_pixmap(matrix=fitz.Matrix(1.25, 1.25), alpha=False)
            try:
                result = subprocess.run(
                    ["tesseract", "stdin", "stdout", "-l", languages, "--psm", "6"],
                    input=pixmap.tobytes("png"),
                    capture_output=True,
                    timeout=35,
                    check=False,
                )
            except (FileNotFoundError, subprocess.TimeoutExpired):
                break
            processed += 1
            if result.returncode == 0 and result.stdout:
                output.append(result.stdout.decode("utf-8", errors="ignore"))
    return " ".join(output), processed

def audit_one(item: dict, markers: dict) -> dict:
    path = None
    try:
        path = download_pdf(str(item["drive_id"]))
        size_mb = path.stat().st_size / (1024 * 1024)
        with fitz.open(str(path)) as doc:
            actual_pages = len(doc)
            # Search further into the book so scanned covers/front matter do not cause false mismatches.
            page_samples = [
                doc[index].get_text("text") or ""
                for index in range(min(50, actual_pages))
            ]
            sample = " ".join(page_samples)
            extractable_pages = sum(bool(value.strip()) for value in page_samples)
            metadata = doc.metadata or {}
            pdf_title = str(metadata.get("title") or "").strip()[:100]
            pdf_author = str(metadata.get("author") or "").strip()[:80]
        sample_norm = normalize(sample)
        subject_markers = markers.get(item["subject"], ())
        text_marker_match = None
        if len(sample_norm.strip()) >= 100 and subject_markers:
            text_marker_match = any(
                normalize(marker) in sample_norm for marker in subject_markers
            )

        ocr_sample, ocr_pages = "", 0
        if text_marker_match is not True:
            ocr_sample, ocr_pages = ocr_cover_pages(path, item["subject"])
        ocr_norm = normalize(ocr_sample)
        ocr_marker_match = bool(subject_markers) and any(
            normalize(marker) in ocr_norm for marker in subject_markers
        )
        metadata_norm = normalize(" ".join((pdf_title, pdf_author)))
        metadata_marker_match = bool(subject_markers) and any(
            normalize(marker) in metadata_norm for marker in subject_markers
        )
        marker_match = text_marker_match is True or ocr_marker_match

        metadata_years = [
            int(value) for value in re.findall(
                r"(?<!\d)(?:19|20)\d{2}(?!\d)", " ".join((pdf_title, pdf_author))
            )
        ]
        metadata_years = sorted(set(metadata_years))

        expected = item.get("pages")
        claims = [
            int(value) for value in item.get("page_claim_values", [])
            if str(value).isdigit() and 20 <= int(value) <= 1000
        ]
        if expected:
            page_match = abs(actual_pages - int(expected)) <= 2
            page_note = f"{actual_pages}/{int(expected)}"
        else:
            page_match = bool(claims and actual_pages in claims)
            page_note = f"{actual_pages} (claims: {'/'.join(map(str, claims)) or 'unknown'})"

        issues = []
        if not page_match:
            issues.append("page-count conflict")
        if not marker_match and not metadata_marker_match:
            issues.append("subject marker not found in text/OCR/metadata")
        elif not marker_match and metadata_marker_match:
            issues.append("subject appears in PDF metadata only")
        if metadata_years and item.get("year") and int(item["year"]) not in metadata_years:
            issues.append("PDF metadata year differs from listed edition")
        return {
            "title": item["title"],
            "subject": item["subject"],
            "status": "needs_review" if issues else "preflight_match",
            "pages": actual_pages,
            "page_note": page_note,
            "size_mb": round(size_mb, 1),
            "extractable_pages": extractable_pages,
            "text_chars": len(sample_norm.strip()),
            "ocr_pages": ocr_pages,
            "ocr_marker": ocr_marker_match,
            "metadata_marker": metadata_marker_match,
            "metadata_years": metadata_years,
            "pdf_title": pdf_title,
            "pdf_author": pdf_author,
            "marker": "text" if text_marker_match is True else (
                "ocr" if ocr_marker_match else (
                    "metadata-only" if metadata_marker_match else "not-found"
                )
            ),
            "issues": "; ".join(issues),
            "file_id": item["drive_id"],
        }
    except Exception as error:
        return {
            "title": item["title"],
            "subject": item["subject"],
            "status": "download_failed",
            "pages": None,
            "page_note": "",
            "size_mb": None,
            "extractable_pages": None,
            "text_chars": None,
            "ocr_pages": 0,
            "ocr_marker": False,
            "metadata_marker": False,
            "metadata_years": [],
            "pdf_title": "",
            "pdf_author": "",
            "marker": "",
            "issues": str(error)[:220],
            "file_id": item["drive_id"],
        }
    finally:
        if path:
            path.unlink(missing_ok=True)


def main():
    books, markers = load_manifest()
    results = []
    for index, item in enumerate(books, 1):
        print(f"[{index}/{len(books)}] {item['title']}", flush=True)
        result = audit_one(item, markers)
        results.append(result)
        print(
            f"{result['status']}: pages={result['page_note']} "
            f"size={result['size_mb']}MB marker={result['marker']} "
            f"text_pages={result['extractable_pages']}/50 chars={result['text_chars']} "
            f"ocr_pages={result['ocr_pages']} ocr_marker={result['ocr_marker']} "
            f"metadata_marker={result['metadata_marker']} metadata_years={result['metadata_years']} "
            f"pdf_title={result['pdf_title']!r} pdf_author={result['pdf_author']!r} "
            f"detail={result['issues']}",
            flush=True,
        )

    headings = [
        "| الكتاب | المادة | النتيجة | الصفحات الفعلية | الحجم MB | صفحات بنص/50 | صفحات OCR | بيانات PDF | مؤشر المادة | ملاحظات |",
        "|---|---|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for result in results:
        headings.append(
            "| {title} | {subject} | {status} | {pages} {note} | {size} | {text_pages} | {ocr_pages} | {metadata} | {marker} | {issues} |".format(
                title=str(result["title"]).replace("|", "/"),
                subject=result["subject"],
                status=result["status"],
                pages=result["pages"] if result["pages"] is not None else "—",
                note=f"({result['page_note']})" if result["page_note"] else "",
                size=result["size_mb"] if result["size_mb"] is not None else "—",
                text_pages=f"{result['extractable_pages']} ({result['text_chars']} chars)" if result["extractable_pages"] is not None else "—",
                ocr_pages=result["ocr_pages"],
                metadata=("; ".join(x for x in (result["pdf_title"], result["pdf_author"]) if x) or "—").replace("|", "/"),
                marker=result["marker"] or "—",
                issues=(result["issues"] or "—").replace("|", "/"),
            )
        )
    summary = "\n".join(headings)
    print("\n" + summary, flush=True)
    github_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if github_summary:
        with open(github_summary, "a", encoding="utf-8") as handle:
            handle.write("# Ustaz textbook PDF preflight\n\n")
            handle.write("PDFs are downloaded sequentially, inspected, and deleted; no book files or extracted book text are uploaded as artifacts.\n\n")
            handle.write(summary + "\n")

    matches = sum(result["status"] == "preflight_match" for result in results)
    print(f"\nPRE-FLIGHT MATCHES: {matches}/{len(results)}", flush=True)


if __name__ == "__main__":
    main()
