import json
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from tools.pdf_books_to_json import (
    clean_text,
    convert_book,
    extraction_warnings,
    normalize_printed_page_numbers,
    printed_page_number,
)


def create_test_pdf(path: Path, text: str | None = None) -> None:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    if text:
        font = DictionaryObject()
        font.update({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        font_ref = writer._add_object(font)
        resources = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})
        })
        page[NameObject("/Resources")] = resources
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    with path.open("wb") as handle:
        writer.write(handle)


class PdfBooksToJsonTests(unittest.TestCase):
    def test_converts_text_pdf_and_preserves_page_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "book.pdf"
            create_test_pdf(
                source,
                "12\nThis is a sufficiently long textbook passage for extraction.",
            )
            result = convert_book("physics", "الفيزياء", "الفيزياء", source, root / "out")
            payload = json.loads((root / "out" / "physics.json").read_text(encoding="utf-8"))
            self.assertEqual(result["pdf_pages"], 1)
            self.assertEqual(payload["pages"][0]["pdf_page"], 1)
            self.assertIn("textbook passage", payload["pages"][0]["text"])
            self.assertEqual(payload["pages"][0]["extraction_method"], "pypdf_text")
            self.assertFalse(payload["pages"][0]["requires_ocr"])
            self.assertFalse(payload["pages"][0]["approved"])
            self.assertTrue(payload["pages"][0]["needs_review"])
            self.assertEqual(
                payload["extraction_summary"]["extracted_characters"],
                len(payload["pages"][0]["text"]),
            )

    def test_image_only_page_is_explicitly_marked_for_ocr(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "scan.pdf"
            create_test_pdf(source)
            convert_book("biology", "الأحياء", "الأحياء", source, root / "out")
            payload = json.loads((root / "out" / "biology.json").read_text(encoding="utf-8"))
            self.assertTrue(payload["pages"][0]["requires_ocr"])
            self.assertIn("no_extractable_text", payload["pages"][0]["quality_flags"])
            self.assertEqual(payload["pages"][0]["text"], "")

    def test_arabic_presentation_forms_are_normalized(self):
        self.assertEqual(clean_text("ﺟﻤﻬﻮرﻳﺔ"), "جمهورية")

    def test_private_use_glyphs_and_replacement_chars_are_flagged(self):
        warnings = extraction_warnings("نص تجريبي \uf8ff مع رمز \ufffd")
        self.assertIn("private_use_font_glyphs", warnings)
        self.assertIn("replacement_characters", warnings)

    def test_force_ocr_marks_text_pages_for_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "book.pdf"
            create_test_pdf(source, "A sufficiently long page of textbook content for testing.")
            convert_book("physics", "الفيزياء", "الفيزياء", source, root / "out", force_ocr=True)
            payload = json.loads((root / "out" / "physics.json").read_text(encoding="utf-8"))
            self.assertTrue(payload["pages"][0]["requires_ocr"])
            self.assertIn("force_ocr_requested", payload["pages"][0]["quality_flags"])

    def test_rejects_path_like_book_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "book.pdf"
            create_test_pdf(source, "A sufficiently long textbook passage for extraction.")
            with self.assertRaisesRegex(ValueError, "book_id"):
                convert_book("../outside", "Title", "physics", source, root / "out")
            self.assertFalse((root / "outside.json").exists())

    def test_refuses_to_overwrite_existing_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "book.pdf"
            output = root / "out"
            create_test_pdf(source, "A sufficiently long textbook passage for extraction.")
            output.mkdir()
            existing = output / "physics.json"
            existing.write_text('{"approved": true}\\n', encoding="utf-8")
            with self.assertRaises(FileExistsError):
                convert_book("physics", "Title", "physics", source, output)
            self.assertEqual(existing.read_text(encoding="utf-8"), '{"approved": true}\\n')

    def test_printed_page_number_can_be_at_bottom(self):
        self.assertEqual(printed_page_number("عنوان الدرس\\nنص الكتاب\\n١٦"), 16)

    def test_outlier_printed_page_numbers_are_not_kept(self):
        pages = [
            {"pdf_page": 10, "printed_page": 10, "quality_flags": []},
            {"pdf_page": 11, "printed_page": 11, "quality_flags": []},
            {"pdf_page": 12, "printed_page": 1, "quality_flags": []},
        ]
        rejected = normalize_printed_page_numbers(pages)
        self.assertEqual(rejected, 1)
        self.assertIsNone(pages[2]["printed_page"])
        self.assertIn("printed_page_outlier_ignored", pages[2]["quality_flags"])


if __name__ == "__main__":
    unittest.main()
