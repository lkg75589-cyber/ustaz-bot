import json
import tempfile
import unittest
from pathlib import Path
import fitz
from tools.pdf_books_to_json import convert_book, printed_page_number


class PdfBooksToJsonTests(unittest.TestCase):
    def test_converts_text_pdf_and_preserves_page_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "book.pdf"
            doc = fitz.open()
            page = doc.new_page()
            page.insert_text((72, 72), "12\nThis is a sufficiently long textbook passage for extraction.")
            doc.save(source)
            doc.close()
            result = convert_book("physics", "الفيزياء", "الفيزياء", source, root / "out")
            payload = json.loads((root / "out" / "physics.json").read_text(encoding="utf-8"))
            self.assertEqual(result["pdf_pages"], 1)
            self.assertEqual(payload["pages"][0]["pdf_page"], 1)
            self.assertIn("textbook passage", payload["pages"][0]["text"])
            self.assertEqual(payload["pages"][0]["extraction_method"], "pdf_text")
            self.assertFalse(payload["pages"][0]["requires_ocr"])

    def test_image_only_page_is_explicitly_marked_for_ocr(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "scan.pdf"
            doc = fitz.open()
            doc.new_page()
            doc.save(source)
            doc.close()
            convert_book("biology", "الأحياء", "الأحياء", source, root / "out")
            payload = json.loads((root / "out" / "biology.json").read_text(encoding="utf-8"))
            self.assertTrue(payload["pages"][0]["requires_ocr"])
            self.assertEqual(payload["pages"][0]["text"], "")

    def test_printed_page_number(self):
        self.assertEqual(printed_page_number("16\nعنوان الدرس"), 16)
        self.assertEqual(printed_page_number("عنوان الدرس\n16"), 16)


if __name__ == "__main__":
    unittest.main()
