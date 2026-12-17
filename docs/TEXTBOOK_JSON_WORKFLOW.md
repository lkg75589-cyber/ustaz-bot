## Textbook JSON import workflow

PDFs are converted once into page-preserving JSON. The bot must query its SQLite/FTS index at question time; it must not reopen or reread the PDF for every student question.

```bash
python tools/pdf_books_to_json.py \
  --book 'physics|الفيزياء|الفيزياء|data/pdfs/physics.pdf' \
  --book 'chemistry|الكيمياء|الكيمياء|data/pdfs/chemistry.pdf' \
  --output-dir data/book_json
```

For scanned pages, install Tesseract with Arabic and English language packs and add `--ocr`. OCR output is marked `ocr_unreviewed` / `needs_review=true`; it is not approved evidence until checked. Pages that still have no extracted text are marked `requires_ocr=true`.

Each JSON page preserves its PDF page number, optional printed page number, text, extraction method, and review flags. Keep the original PDFs as source-of-truth. Do not commit copyrighted source books or student databases to a public repository unless redistribution is authorized. Import only reviewed pages into SQLite/FTS5.

English is intentionally not included in this batch; add it after the other supplied books are processed and validated.
