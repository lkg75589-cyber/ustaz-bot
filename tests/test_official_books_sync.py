import ast
import html
import re
import unittest
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_sync_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted_functions = {"official_student_book_spec", "_official_book_url"}
    wanted_classes = {"_OfficialBookAnchorParser"}
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_functions:
            nodes.append(node)
        elif isinstance(node, ast.ClassDef) and node.name in wanted_classes:
            nodes.append(node)

    namespace = {
        "re": re,
        "html": html,
        "HTMLParser": HTMLParser,
        "urljoin": urljoin,
        "urlparse": urlparse,
        "RuntimeError": RuntimeError,
        "_OFFICIAL_BOOK_HOSTS": {
            "manahj.edu.iq", "www.manahj.edu.iq", "epedu.gov.iq",
            "www.epedu.gov.iq", "drive.google.com",
            "drive.usercontent.google.com", "docs.google.com",
        },
        "ar_norm": lambda value: (value or "").replace("ة", "ه").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").lower(),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class OfficialBookSyncTests(unittest.TestCase):
    def test_accepts_explicit_2027_student_book(self):
        helpers = load_sync_helpers()
        result = helpers["official_student_book_spec"](
            "كتاب الرياضيات السادس العلمي 2027",
            "https://manahj.edu.iq/files/math-2027.pdf",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["subject"], "math")
        self.assertEqual(result["year"], 2027)

    def test_does_not_inherit_2027_from_an_unrelated_page_heading(self):
        helpers = load_sync_helpers()
        result = helpers["official_student_book_spec"](
            "كتاب الرياضيات السادس العلمي",
            "https://manahj.edu.iq/files/math-current.pdf",
        )
        self.assertIsNone(result)

    def test_rejects_teacher_guides_enrichment_and_old_editions(self):
        helpers = load_sync_helpers()
        cases = [
            ("كتاب دليل مدرس الفيزياء السادس العلمي 2027", "https://manahj.edu.iq/physics-2027.pdf"),
            ("كتاب الفيزياء السادس العلمي المتميزين 2027", "https://manahj.edu.iq/physics-2027.pdf"),
            ("ملزمة كيمياء السادس العلمي 2027", "https://manahj.edu.iq/chemistry-2027.pdf"),
            ("كتاب الكيمياء السادس العلمي 2026", "https://manahj.edu.iq/chemistry-2026.pdf"),
            ("كتاب التاريخ السادس الادبي 2027", "https://manahj.edu.iq/history-2027.pdf"),
        ]
        for label, href in cases:
            with self.subTest(label=label):
                self.assertIsNone(helpers["official_student_book_spec"](label, href))

    def test_arabic_parts_are_separate_sources(self):
        helpers = load_sync_helpers()
        first = helpers["official_student_book_spec"](
            "كتاب العربي الجزء الاول السادس العلمي 2027",
            "https://manahj.edu.iq/arabic-part1-2027.pdf",
        )
        second = helpers["official_student_book_spec"](
            "كتاب العربي الجزء الثاني السادس العلمي 2027",
            "https://manahj.edu.iq/arabic-part2-2027.pdf",
        )
        self.assertEqual(first["title"], "كتاب العربي الجزء الاول السادس الاعدادي 2027")
        self.assertEqual(second["title"], "كتاب العربي الجزء الثاني السادس الاعدادي 2027")

    def test_student_and_activity_english_are_distinguished(self):
        helpers = load_sync_helpers()
        student = helpers["official_student_book_spec"](
            "كتاب الانكليزي الطالب السادس العلمي 2027",
            "https://manahj.edu.iq/english-2027.pdf",
        )
        activity = helpers["official_student_book_spec"](
            "كتاب الانكليزي النشاط السادس العلمي 2027",
            "https://manahj.edu.iq/english-activity-2027.pdf",
        )
        self.assertIn("كتاب الانكليزي السادس", student["title"])
        self.assertIn("نشاط", activity["title"])

    def test_parser_extracts_anchor_label_and_href(self):
        helpers = load_sync_helpers()
        parser = helpers["_OfficialBookAnchorParser"]()
        parser.feed('<a href="/files/math-2027.pdf">كتاب <b>الرياضيات</b> السادس العلمي 2027</a>')
        self.assertEqual(parser.items, [
            ("كتاب الرياضيات السادس العلمي 2027", "/files/math-2027.pdf")
        ])

    def test_only_https_official_or_drive_hosts_are_allowed(self):
        helpers = load_sync_helpers()
        allow = helpers["_official_book_url"]
        self.assertEqual(
            allow("/files/book.pdf", "https://manahj.edu.iq/index.html"),
            "https://manahj.edu.iq/files/book.pdf",
        )
        self.assertEqual(
            allow("https://drive.google.com/file/d/Abc123/view", "https://manahj.edu.iq/"),
            "https://drive.google.com/uc?export=download&id=Abc123",
        )
        with self.assertRaises(RuntimeError):
            allow("https://example.com/book.pdf", "https://manahj.edu.iq/")
        with self.assertRaises(RuntimeError):
            allow("http://manahj.edu.iq/book.pdf", "https://manahj.edu.iq/")


if __name__ == "__main__":
    unittest.main()
