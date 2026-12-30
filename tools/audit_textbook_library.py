#!/usr/bin/env python3
"""Read-only diagnostic for the live textbook index.

Reports book/source metadata, chunk coverage, subject mismatches and aggregate
matches for a few curriculum retrieval probes. Never emits chunk text, student
messages, student identifiers, credentials, or answer contents.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

PROBES = (
    {
        "id": "molarity",
        "label": "المولارية",
        "expected_subject": "chemistry",
        "terms": ("المولارية", "المولاريه"),
    },
    {
        "id": "eddy_currents",
        "label": "التيارات الدوامية",
        "expected_subject": "physics",
        "terms": ("التيارات الدوامية", "التيارات الدوامه", "تيارات دوامية"),
    },
    {
        "id": "faraday_lenz",
        "label": "فاراداي ولنز والفيض المغناطيسي",
        "expected_subject": "physics",
        "terms": ("فاراداي", "فارداي", "قانون لنز", "الفيض المغناطيسي"),
    },
)


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {
        row[1]
        for row in connection.execute(f'PRAGMA table_info("{table}")')
    }


def _optional_int(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def audit_database(database_path: str | Path) -> dict:
    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database file not found: {path}")

    connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA query_only=ON")
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if not {"sources", "chunks"}.issubset(tables):
            missing = sorted({"sources", "chunks"} - tables)
            raise ValueError(
                "Missing required database tables: " + ", ".join(missing)
            )

        source_columns = _columns(connection, "sources")
        chunk_columns = _columns(connection, "chunks")
        if not {"id", "title", "kind"}.issubset(source_columns):
            raise ValueError("The sources table does not match the bot schema")
        if not {"source_id", "page", "raw", "subject", "norm"}.issubset(chunk_columns):
            raise ValueError("The chunks table does not match the bot schema")

        optional_source_columns = ("subject", "year", "pages", "chunks")
        selected_columns = ["id", "title", "kind"]
        selected_columns.extend(
            name for name in optional_source_columns if name in source_columns
        )
        source_rows = connection.execute(
            "SELECT "
            + ", ".join(f'"{name}"' for name in selected_columns)
            + " FROM sources WHERE kind = ? ORDER BY title COLLATE NOCASE, id",
            ("book",),
        ).fetchall()

        chunk_stats = {}
        for row in connection.execute(
            """
            SELECT source_id,
                   COUNT(*) AS actual_chunks,
                   SUM(CASE WHEN raw IS NULL OR TRIM(raw) = '' THEN 1 ELSE 0 END) AS empty_chunks,
                   COUNT(DISTINCT CASE
                       WHEN page IS NOT NULL AND CAST(page AS INTEGER) > 0
                       THEN CAST(page AS INTEGER) END) AS indexed_pages,
                   MIN(CASE WHEN CAST(page AS INTEGER) > 0 THEN CAST(page AS INTEGER) END) AS first_page,
                   MAX(CASE WHEN CAST(page AS INTEGER) > 0 THEN CAST(page AS INTEGER) END) AS last_page
            FROM chunks
            GROUP BY source_id
            """
        ):
            chunk_stats[row["source_id"]] = dict(row)

        chunk_subjects = {}
        for row in connection.execute(
            """
            SELECT source_id, subject
            FROM chunks
            GROUP BY source_id, subject
            ORDER BY source_id, subject
            """
        ):
            subject = (row["subject"] or "").strip()
            if subject:
                chunk_subjects.setdefault(row["source_id"], []).append(subject)

        orphan_chunks = connection.execute(
            """
            SELECT COUNT(*)
            FROM chunks c
            LEFT JOIN sources s ON s.id = c.source_id
            WHERE s.id IS NULL
            """
        ).fetchone()[0]
        empty_chunks_all_sources = connection.execute(
            "SELECT COUNT(*) FROM chunks WHERE raw IS NULL OR TRIM(raw) = ''"
        ).fetchone()[0]

        schema_row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name='chunks' LIMIT 1"
        ).fetchone()
        chunks_storage = (schema_row["sql"] or "") if schema_row else ""
        fts5_available = "fts5" in chunks_storage.lower()

        books = []
        totals = {
            "book_sources": len(source_rows),
            "books_with_chunks": 0,
            "books_without_chunks": 0,
            "books_with_chunk_count_mismatch": 0,
            "books_missing_edition_year": 0,
            "empty_book_chunks": 0,
            "orphan_chunks": int(orphan_chunks),
            "actual_book_chunks": 0,
        }
        subject_counts = {}

        for source in source_rows:
            source_id = source["id"]
            stats = chunk_stats.get(source_id, {})
            actual_count = int(stats.get("actual_chunks") or 0)
            empty_count = int(stats.get("empty_chunks") or 0)
            indexed_pages = int(stats.get("indexed_pages") or 0)
            declared_count = (
                _optional_int(source["chunks"])
                if "chunks" in source_columns else None
            )
            edition_year = (
                _optional_int(source["year"])
                if "year" in source_columns else None
            )
            declared_pages = (
                _optional_int(source["pages"])
                if "pages" in source_columns else None
            )
            source_subject = (
                (source["subject"] or "").strip()
                if "subject" in source_columns else ""
            )
            subjects = chunk_subjects.get(source_id, [])
            warnings = []

            totals["actual_book_chunks"] += actual_count
            totals["empty_book_chunks"] += empty_count
            if actual_count:
                totals["books_with_chunks"] += 1
            else:
                totals["books_without_chunks"] += 1
                warnings.append("no_indexed_chunks")
            if "year" in source_columns and not edition_year:
                totals["books_missing_edition_year"] += 1
                warnings.append("missing_edition_year")
            if declared_count is not None and declared_count != actual_count:
                totals["books_with_chunk_count_mismatch"] += 1
                warnings.append("source_chunk_count_mismatch")
            if empty_count:
                warnings.append("empty_chunks")
            if actual_count and not indexed_pages:
                warnings.append("no_valid_page_numbers")
            if source_subject and subjects and any(
                value != source_subject for value in subjects
            ):
                warnings.append("subject_mismatch")
            if not source_subject and len(subjects) > 1:
                warnings.append("mixed_chunk_subjects")
            if not source_subject and not subjects and actual_count:
                warnings.append("missing_subject_metadata")

            resolved_subject = (
                source_subject
                or (subjects[0] if len(subjects) == 1 else "")
            )
            if resolved_subject:
                bucket = subject_counts.setdefault(
                    resolved_subject,
                    {"books": 0, "chunks": 0, "indexed_pages": 0},
                )
                bucket["books"] += 1
                bucket["chunks"] += actual_count
                bucket["indexed_pages"] += indexed_pages

            books.append(
                {
                    "source_id": source_id,
                    "title": source["title"] or "",
                    "subject": resolved_subject,
                    "edition_year": edition_year,
                    "declared_pages": declared_pages,
                    "declared_chunks": declared_count,
                    "actual_chunks": actual_count,
                    "indexed_pages": indexed_pages,
                    "first_indexed_page": stats.get("first_page"),
                    "last_indexed_page": stats.get("last_page"),
                    "empty_chunks": empty_count,
                    "chunk_subjects": subjects,
                    "warnings": warnings,
                }
            )

        probe_results = []
        for probe in PROBES:
            matches_by_source = {}
            for term in probe["terms"]:
                pattern = "%" + term.replace("%", "\\%").replace("_", "\\_") + "%"
                rows = connection.execute(
                    """
                    SELECT s.id AS source_id, s.title, s.subject, COUNT(*) AS passages
                    FROM chunks c
                    JOIN sources s ON s.id = c.source_id
                    WHERE s.kind = 'book'
                      AND (c.norm LIKE ? ESCAPE '\\' OR c.raw LIKE ? ESCAPE '\\')
                    GROUP BY s.id, s.title, s.subject
                    """,
                    (pattern, pattern),
                ).fetchall()
                for row in rows:
                    entry = matches_by_source.setdefault(
                        row["source_id"],
                        {
                            "source_id": row["source_id"],
                            "title": row["title"] or "",
                            "subject": row["subject"] or "",
                            "passages": 0,
                            "matched_terms": [],
                        },
                    )
                    entry["passages"] = max(
                        entry["passages"], int(row["passages"] or 0)
                    )
                    if term not in entry["matched_terms"]:
                        entry["matched_terms"].append(term)

            matches = sorted(
                matches_by_source.values(),
                key=lambda item: (item["subject"], item["title"]),
            )
            probe_results.append(
                {
                    "id": probe["id"],
                    "label": probe["label"],
                    "expected_subject": probe["expected_subject"],
                    "matching_book_count": len(matches),
                    "matching_books": matches[:12],
                }
            )

        return {
            "audit_version": 2,
            "read_only": True,
            "privacy": "aggregate_book_metadata_and_probe_counts_only",
            "storage": {
                "chunks_table_uses_fts5": fts5_available,
                "chunks_table_type": "fts5" if fts5_available else "ordinary_sqlite_table",
            },
            "summary": {
                **totals,
                "empty_chunks_all_sources": int(empty_chunks_all_sources),
            },
            "subjects": subject_counts,
            "books": books,
            "retrieval_probes": probe_results,
        }
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit the textbook index without modifying the SQLite database."
    )
    parser.add_argument(
        "--database",
        default=os.environ.get("DATABASE_PATH", "teacher_bot.sqlite3"),
        help="SQLite path (defaults to DATABASE_PATH or teacher_bot.sqlite3)",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args(argv)

    try:
        report = audit_database(args.database)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Textbook library audit failed: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    summary = report["summary"]
    print("Textbook library audit (READ ONLY)")
    print(f"Book sources: {summary['book_sources']}")
    print(f"Books with indexed chunks: {summary['books_with_chunks']}")
    print(f"Books without indexed chunks: {summary['books_without_chunks']}")
    print(f"Book chunk-count mismatches: {summary['books_with_chunk_count_mismatch']}")
    print(f"Orphan chunks: {summary['orphan_chunks']}")
    print(f"Empty chunks: {summary['empty_chunks_all_sources']}")
    print(f"FTS5 storage: {report['storage']['chunks_table_uses_fts5']}")

    print("\nRetrieval probes:")
    for probe in report["retrieval_probes"]:
        print(
            f"- {probe['label']} ({probe['expected_subject']}): "
            f"{probe['matching_book_count']} matching book(s)"
        )
        for book in probe["matching_books"]:
            print(
                f"  [{book['subject'] or 'unknown'}] {book['title']}: "
                f"{book['passages']} matching passage(s)"
            )

    print("\nBook warnings:")
    for book in report["books"]:
        if book["warnings"]:
            print(
                f"- [{book['subject'] or 'unknown'}] {book['title']}: "
                + ", ".join(book["warnings"])
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
