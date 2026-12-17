## Textbook JSON import workflow

PDFs are converted once into page-preserving JSON. The bot must query its SQLite/FTS index at question time; it must not reopen or reread the PDF for every student question.

The converter uses pypdf plus Unicode NFKC normalization. Pages with no embedded text, private-use font glyphs, or replacement characters are flagged for OCR. Each page remains needs_review=true and approved=false until quality review.

Run the converter with one --book argument per PDF and set --output-dir data/book_json.

For scanned or suspicious pages, install Tesseract with Arabic and English language packs and add --ocr. For a PDF whose embedded text layer is known to be broken, use --force-ocr to process every page. OCR output is marked ocr_unreviewed and remains needs_review=true; it is not approved evidence until checked.

Each JSON page preserves its physical PDF page number, optional printed page number, source text, extraction method, QA flags, and approval state. The JSON records the source SHA-256 for traceability. Keep original PDFs as source-of-truth. Do not commit copyrighted source books or student databases to a public repository unless redistribution is authorized. Import only reviewed pages into SQLite/FTS5.

English is intentionally not included in this batch; add it after the other supplied books are processed and validated.
