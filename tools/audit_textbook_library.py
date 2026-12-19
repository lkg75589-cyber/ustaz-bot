#!/usr/bin/env python3
"""Read-only, privacy-preserving audit of the bot's indexed textbook library.

The report contains source metadata and aggregate index health only. It never
reads or emits student conversations, question text, or chunk contents.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}


def audit_database(database_path: str | Path) -> dict:
    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database file not found: {path}")

    # SQLite URI read-only mode plus query_only is a double guard against writes.
    connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA query_only=ON")
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if not {"sources", "chunks"}.issubset(tables):
            missing = sorted({"sources", "chunks"} - tables)
            raise ValueError("Missing required database tables: " + ", ".join(missing))

        source_columns = _columns(connection, "sources")
        chunk_columns = _columns(connection, "chunks")
        required_sources = {"id", "title", "kind"}
        required_chunks = {"source_id", "page", "raw", "subject"}
        if not required_sources.issubset(source_columns):
            raise ValueError("The sources table does not match the expected bot schema")
        if not required_chunks.issubset(chunk_columns):
            raise ValueError("The chunks table does not match the expected bot schema")

        optional_source = {
            name: name in source_columns for name in ("subject", "year", "pages")
        }
        source_select = ["id", "title", "kind"]
        source_select.extend(name for name, exists in optional_source.items() if exists)
        source_rows = connection.execute(
            "SELECT " + ", ".join(f'"{name}"' for name in source_select)
            + ' FROM sources WHERE kind = ? ORDER BY title COLLATE NOCASE, id',
            ("book",),
        ).fetchall()

        chunk_stats: dict[int, dict] = {}
        for row in connection.execute(
            """
            SELECT source_id,
                   COUNT(*) AS chunk_count,
                   SUM(CASE WHEN raw IS NULL OR TRIM(raw) = '' THEN 1 ELSE 0 END) AS empty_chunks,
                   COUNT(DISTINCT CASE WHEN page > 0 THEN page END) AS indexed_pages,
                   MIN(CASE WHEN page > 0 THEN page END) AS first_page,
                   MAX(CASE WHEN page > 0 THEN page END) AS last_page
            FROM chunks
            GROUP BY source_id
            """
        ):
            chunk_stats[row["source_id"]] = dict(row)

        chunk_subjects: dict[int, list[str]] = {}
        for row in connection.execute(
            """
            SELECT source_id, subject, COUNT(*) AS chunks
            FROM chunks
            GROUP BY source_id, subject
            ORDER BY source_id, subject
            """
        ):
            key = row["source_id"]
            subject = (row["subject"] or "").strip()
            if subject:
                chunk_subjects.setdefault(key, []).append(subject)

        orphan_chunks = connection.execute(
            """
            SELECT COUNT(*) FROM chunks c
            LEFT JOIN sources s ON s.id = c.source_id
            WHERE s.id IS NULL
            """
        ).fetchone()[0]
        empty_all_chunks = connection.execute(
            "SELECT COUNT(*) FROM chunks WHERE raw IS NULL OR TRIM(raw) = ''"
        ).fetchone()[0]

        books = []
        totals = {
            "book_sources": len(source_rows),
            "books_with_chunks": 0,
            "books_without_chunks": 0,
            "books_missing_year": 0,
            "books_missing_page_count": 0,
            "empty_book_chunks": 0,
            "orphan_chunks": int(orphan_chunks),
        }
        subject_counts: dict[str, dict[str, int]] = {}

        for source in source_rows:
            source_id = source["id"]
            stats = chunk_stats.get(source_id, {})
            count = int(stats.get("chunk_count") or 0)
            empty = int(stats.get("empty_chunks") or 0)
            indexed_pages = int(stats.get("indexed_pages") or 0)
            year = source["year"] if optional_source["year"] else None
            declared_pages = source["pages"] if optional_source["pages"] else None
            source_subject = (
                (source["subject"] or "").strip()
                if optional_source["subject"] else ""
            )
            subjects = chunk_subjects.get(source_id, [])
            warnings = []

            if count:
                totals["books_with_chunks"] += 1
            else:
                totals["books_without_chunks"] += 1
                warnings.append("no_indexed_chunks")
            if optional_source["year"] and not year:
                totals["books_missing_year"] += 1
                warnings.append("missing_edition_year")
            if optional_source["pages"] and not declared_pages:
                totals["books_missing_page_count"] += 1
                warnings.append("missing_declared_page_count")
            if empty:
                warnings.append("empty_chunks")
                totals["empty_book_chunks"] += empty
            if not indexed_pages and count:
                warnings.append("no_valid_page_numbers")
            if source_subject and subjects and any(x != source_subject for x in subjects):
                warnings.append("subject_mismatch")
            if not source_subject and len(subjects) > 1:
                warnings.append("mixed_chunk_subjects")
            if not source_subject and not subjects and count:
                warnings.append("missing_subject_metadata")

            subject = source_subject or (subjects[0] if len(subjects) == 1 else "")
            if subject:
                bucket = subject_counts.setdefault(
                    subject, {"books": 0, "chunks": 0, "indexed_pages": 0}
                )
                bucket["books"] += 1
                bucket["chunks"] += count
                bucket["indexed_pages"] += indexed_pages

            books.append({
                "source_id": source_id,
                "title": source["title"] or "",
                "subject": subject,
                "edition_year": year,
                "declared_pages": declared_pages,
                "chunk_count": count,
                "indexed_pages": indexed_pages,
                "first_indexed_page": stats.get("first_page"),
                "last_indexed_page": stats.get("last_page"),
                "empty_chunks": empty,
                "chunk_subjects": subjects,
                "warnings": warnings,
            })

        return {
            "audit_version": 1,
            "read_only": True,
            "privacy": "aggregate_book_metadata_only_no_student_content",
            "summary": {
                **totals,
                "empty_chunks_all_sources": int(empty_all_chunks),
            },
            "subjects": subject_counts,
            "books": books,
        }
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit textbook source and chunk coverage without modifying SQLite."
    )
    parser.add_argument(
        "--database",
        default=os.environ.get("DATABASE_PATH", "teacher_bot.sqlite3"),
        help="SQLite database path (defaults to DATABASE_PATH or teacher_bot.sqlite3)",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args(argv)

    try:
        report = audit_database(args.database)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Textbook library audit failed: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        summary = report["summary"]
        print("Textbook library audit (READ ONLY)")
        print(f"Books: {summary['book_sources']}")
        print(f"Books with indexed chunks: {summary['books_with_chunks']}")
        print(f"Books without indexed chunks: {summary['books_without_chunks']}")
        print(f"Orphan chunks: {summary['orphan_chunks']}")
        print(f"Empty chunks (all sources): {summary['empty_chunks_all_sources']}")
        print("\nPer-book findings:")
        for book in report["books"]:
            warning_text = ", ".join(book["warnings"]) or "OK"
            print(
                f"- [{book['subject'] or 'unknown'}] {book['title']} "
                f"(year={book['edition_year'] or 'unknown'}, "
                f"chunks={book['chunk_count']}, pages={book['indexed_pages']}): "
                f"{warning_text}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
