import ast
import collections
import re
import unicodedata
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def module_tree():
    return ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))


def find_assignment(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            return node.value
    raise AssertionError(f"Missing assignment: {name}")


def literal_assignment(tree, name):
    return ast.literal_eval(find_assignment(tree, name))


def load_validator():
    tree = module_tree()
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_validate_official_book_pdf"
    )

    class FakePage:
        def __init__(self, value):
            self.value = value

        def get_text(self, _kind):
            return self.value

    class FakeDocument(list):
        def close(self):
            pass

    class FakeFitz:
        def __init__(self, pages):
            self.pages = pages

        def open(self, _path):
            return FakeDocument([FakePage(x) for x in self.pages])

    markers = literal_assignment(tree, "_BOOK_MARKERS")
    reject_markers = literal_assignment(tree, "_BOOK_REJECT_MARKERS")
    namespace = {
        "fitz": FakeFitz(["كتاب الرياضيات السادس العلمي"] * 240),
        "ar_norm": lambda value: (value or "").replace("ة", "ه").lower(),
        "_BOOK_MARKERS": markers,
        "_BOOK_REJECT_MARKERS": reject_markers,
        "re": __import__("re"),
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace, FakeFitz


def load_official_books_selector():
    tree = module_tree()
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "official_books_for_subject"
    )
    namespace = {"SIXTH_SCIENTIFIC_BOOKS": literal_assignment(tree, "SIXTH_SCIENTIFIC_BOOKS")}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["official_books_for_subject"]


class OfficialSixthBookSyncTests(unittest.TestCase):
    def test_can_import_only_physics_without_starting_all_subjects(self):
        select_books = load_official_books_selector()
        physics = select_books("physics")
        self.assertEqual(len(physics), 1)
        self.assertEqual(physics[0]["subject"], "physics")
        self.assertIn("كتاب الفيزياء", physics[0]["title"])
        self.assertEqual(len(select_books("")), 7)

    def test_owner_command_documents_subject_specific_import(self):
        source = SOURCE.read_text(encoding="utf-8")
        node = next(
            item for item in module_tree().body
            if isinstance(item, ast.FunctionDef) and item.name == "cmd_syncbooks"
        )
        command = ast.get_source_segment(source, node)
        self.assertIn("/syncbooks import physics", command)
        self.assertIn("only_subject", command)

    def test_manifest_contains_seven_direct_download_books_with_unique_ids(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        self.assertEqual(len(books), 7)
        ids = [item["drive_id"] for item in books]
        self.assertEqual(len(ids), len(set(ids)))
        for item in books:
            self.assertRegex(item["drive_id"], r"^[A-Za-z0-9_-]{15,80}$")
            self.assertIn(item["subject"], {
                "physics", "chemistry", "biology", "islamic",
                "english", "arabic"
            })
            self.assertGreaterEqual(int(item["year"]), 2000)
            self.assertLessEqual(int(item["year"]), 2035)
            self.assertGreater(item["pages"], 20)
            self.assertTrue(item["source_page"].startswith("https://eduiiq.com/book/"))

    def test_manifest_covers_direct_books_without_legacy_french(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        subjects = {item["subject"] for item in books}
        self.assertEqual(subjects, {
            "physics", "chemistry", "biology", "islamic",
            "english", "arabic"
        })
        arabic = [item for item in books if item["subject"] == "arabic"]
        self.assertEqual({item["pages"] for item in arabic}, {164, 112})
        self.assertTrue(any("الجزء الاول" in item["title"] for item in arabic))
        self.assertTrue(any("الجزء الثاني" in item["title"] for item in arabic))

    def test_books_without_verified_direct_pdf_links_are_explicitly_pending(self):
        pending = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS_PENDING")
        titles = {item["title"] for item in pending}
        self.assertEqual(len(pending), 5)
        self.assertTrue(any("نشاط الانكليزي" in title for title in titles))
        self.assertTrue(any("ادب الانكليزي" in title for title in titles))
        french = next(item for item in pending if item["subject"] == "french")
        self.assertIn("المنهج الجديد", french["title"])
        self.assertEqual(french["year"], 2025)
        self.assertEqual(french["pages"], 173)
        self.assertIn("teraboxlink.com", french["external_download_page"])
        self.assertTrue(all(item["reason"] for item in pending))

    def test_current_math_140_page_edition_is_pending_not_legacy_240_drive_item(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        self.assertFalse(any(item["subject"] == "math" for item in books))
        pending = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS_PENDING")
        math_books = [item for item in pending if item["subject"] == "math"]
        self.assertEqual(len(math_books), 1)
        self.assertEqual(math_books[0]["year"], 2027)
        self.assertEqual(math_books[0]["pages"], 140)
        self.assertEqual(math_books[0]["replaces_drive_id"], "16Px8WWe99-eRQZ4ZKs2F7KePT7j4RxQy")
        self.assertIn("teraboxlink.com", math_books[0]["external_download_page"])

    def test_legacy_french_edition_is_pending_not_a_direct_candidate(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        self.assertFalse(any(item["subject"] == "french" for item in books))
        pending = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS_PENDING")
        french = [item for item in pending if item["subject"] == "french"]
        self.assertEqual(len(french), 1)
        self.assertEqual(french[0]["replaces_drive_id"], "1VTF5zrF_vhqnLmlVO0ThtIirGSjy1k9v")
        self.assertEqual(french[0]["pages"], 173)

    def test_direct_candidates_record_a_second_catalogue_check(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        for item in books:
            self.assertTrue(item.get("catalog_secondary_page"), item["subject"])
            self.assertEqual(item.get("catalog_checked_on"), "2026-11-30")


    def test_manifest_stores_an_edition_year_per_book(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        self.assertTrue(all(isinstance(item.get("year"), int) for item in books))
        self.assertTrue(all(2000 <= item["year"] <= 2035 for item in books))

    def test_sync_persists_the_per_book_year_instead_of_a_global_2027(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("year=book_edition_year(item)", source)
        self.assertIn("UPDATE sources SET kind='book',year=?", source)
        self.assertNotIn("UPDATE sources SET kind='book',year=2027", source)
        self.assertIn('"الفرنسي المنهج القديم"', source)

    def test_french_is_a_supported_sixth_scientific_subject(self):
        tree = module_tree()
        subjects = literal_assignment(tree, "SUBJECTS")
        self.assertIn("french", subjects)
        curriculum = ast.literal_eval(find_assignment(tree, "SIXTH_SCIENTIFIC_SUBJECTS").args[0])
        self.assertIn("french", curriculum)

    def test_drive_host_allowlist_rejects_similar_lookalike_domains(self):
        tree = module_tree()
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_allowed_drive_host"
        )
        namespace = {}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
        allow = namespace["_allowed_drive_host"]
        self.assertTrue(allow("drive.google.com"))
        self.assertTrue(allow("drive.usercontent.google.com"))
        self.assertTrue(allow("a.googleusercontent.com"))
        self.assertFalse(allow("googleusercontent.com.evil.example"))
        self.assertFalse(allow("drive-google.com"))
        self.assertFalse(allow("example.com"))

    def test_pdf_validation_accepts_expected_subject_and_page_count(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الرياضيات السادس العلمي"] * 240)
        item = {"subject": "math", "pages": 240}
        pages, has_text = namespace["_validate_official_book_pdf"]("/tmp/book.pdf", item)
        self.assertEqual(pages, 240)
        self.assertTrue(has_text)

    def test_pdf_validation_rejects_wrong_page_count(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الرياضيات السادس العلمي"] * 220)
        with self.assertRaisesRegex(RuntimeError, "عدد الصفحات"):
            namespace["_validate_official_book_pdf"](
                "/tmp/book.pdf", {"subject": "math", "pages": 240}
            )

    def test_pdf_validation_accepts_matching_printed_edition_year(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الرياضيات السادس العلمي 2026-2027"] * 240)
        pages, has_text = namespace["_validate_official_book_pdf"](
            "/tmp/book.pdf", {"subject": "math", "pages": 240, "year": 2027}
        )
        self.assertEqual(pages, 240)
        self.assertTrue(has_text)

    def test_pdf_validation_accepts_arabic_indic_printed_edition_year(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الرياضيات السادس العلمي ٢٠٢٦-٢٠٢٧"] * 240)
        pages, has_text = namespace["_validate_official_book_pdf"](
            "/tmp/book.pdf", {"subject": "math", "pages": 240, "year": 2027}
        )
        self.assertEqual(pages, 240)
        self.assertTrue(has_text)

    def test_pdf_validation_rejects_conflicting_printed_edition_year(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الرياضيات السادس العلمي 2025-2026"] * 240)
        with self.assertRaisesRegex(RuntimeError, "سنة الطبعة على الغلاف"):
            namespace["_validate_official_book_pdf"](
                "/tmp/book.pdf", {"subject": "math", "pages": 240, "year": 2027}
            )

    def test_pdf_validation_rejects_wrong_subject_cover(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الفيزياء السادس العلمي"] * 240)
        with self.assertRaisesRegex(RuntimeError, "لا يطابق مادة"):
            namespace["_validate_official_book_pdf"](
                "/tmp/book.pdf", {"subject": "math", "pages": 240}
            )


def function_node(tree, name):
    return next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )


class OfficialSixthBookSyncSafetyTests(unittest.TestCase):
    def test_sync_uses_page_batches_and_never_calls_whole_file_ingestion(self):
        tree = module_tree()
        node = function_node(tree, "sync_official_sixth_books")
        called = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("_book_sync_index_one", called)
        self.assertIn("_OFFICIAL_BOOK_SYNC_LOCK", {
            item.id for item in ast.walk(node) if isinstance(item, ast.Name)
        })
        self.assertNotIn("ingest_bytes", called)
        self.assertIn("qcfg", called)
        self.assertIn("qcfg_set", called)  # يوقف مولّد الأسئلة حتى لا ينافس فهرسة الكتب على الذاكرة

    def test_batch_reader_uses_one_ocr_worker_for_single_pages(self):
        node = function_node(module_tree(), "_read_official_book_batch")
        calls = [
            item for item in ast.walk(node)
            if isinstance(item, ast.Call)
            and isinstance(item.func, ast.Name)
            and item.func.id == "ocr_pdf_pages"
        ]
        self.assertEqual(len(calls), 1)
        kwargs = {
            item.arg: ast.literal_eval(item.value)
            for item in calls[0].keywords
            if item.arg in {"batch_size", "max_workers", "dpi"}
        }
        self.assertEqual(kwargs["batch_size"], 1)
        self.assertEqual(kwargs["max_workers"], 1)
        self.assertEqual(kwargs["dpi"], 100)
        self.assertTrue(any(
            item.arg == "checkpoint" and isinstance(item.value, ast.Name)
            and item.value.id == "_book_sync_checkpoint"
            for item in calls[0].keywords
        ))

    def test_database_has_persistent_resume_checkpoint(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE IF NOT EXISTS book_sync_jobs", source)
        for field in ("source_id", "next_page", "status", "last_error", "updated_at"):
            self.assertIn(field, source[source.index("CREATE TABLE IF NOT EXISTS book_sync_jobs"):])

    def test_partial_books_are_hidden_until_successful_completion(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("'book_sync'", source)
        self.assertIn("UPDATE sources SET kind='book',year=?", source)
        self.assertIn("year=book_edition_year(item)", source)
        self.assertIn("CREATE TABLE IF NOT EXISTS book_sync_jobs", source)
        node = function_node(module_tree(), "_book_sync_index_one")
        names = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("_source_add_raw", names)
        self.assertIn("_book_sync_reconcile", names)

    def test_sync_wrapper_does_not_overwrite_needs_ocr_with_generic_error(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn(
            "WHERE drive_id=? AND status NOT IN ('complete','needs_ocr')",
            source
        )
        node = function_node(module_tree(), "sync_official_sixth_books")
        body = ast.get_source_segment(source, node)
        self.assertIn("status='needs_ocr'", source)
        self.assertIn("status NOT IN ('complete','needs_ocr')", body)

    def test_status_command_explains_books_blocked_on_ocr_quality(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('"needs_ocr": "صفحات تحتاج OCR صالحاً قبل إكمال الكتاب"', source)

    def test_owner_can_check_status_and_request_safe_stop(self):
        node = function_node(module_tree(), "cmd_syncbooks")
        comparisons = {
            item.value for item in ast.walk(node)
            if isinstance(item, ast.Constant) and isinstance(item.value, str)
        }
        self.assertIn("status", comparisons)
        self.assertIn("stop", comparisons)
        self.assertIn("import", comparisons)


class MemoryLimitDetectionTests(unittest.TestCase):
    def test_uses_explicit_memory_limit_override(self):
        node = function_node(module_tree(), "_detect_mem_limit_mb")
        fake_os = type("FakeOS", (), {"environ": {"MEM_LIMIT_MB": "384"}})
        namespace = {"os": fake_os, "log": type("Log", (), {"warning": lambda *_a: None})()}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
        self.assertEqual(namespace["_detect_mem_limit_mb"](), 384.0)

    def test_detects_smaller_cgroup_limit_instead_of_assuming_512mb(self):
        from io import StringIO
        node = function_node(module_tree(), "_detect_mem_limit_mb")
        fake_os = type("FakeOS", (), {"environ": {}})
        def fake_open(path, **_kwargs):
            values = {
                "/sys/fs/cgroup/memory.max": str(256 * 1024 * 1024),
            }
            return StringIO(values[path])
        namespace = {
            "os": fake_os,
            "open": fake_open,
            "log": type("Log", (), {"warning": lambda *_a: None})(),
        }
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
        self.assertEqual(namespace["_detect_mem_limit_mb"](), 256.0)

    def test_book_sync_defaults_to_two_pages_per_batch(self):
        value = find_assignment(module_tree(), "BOOK_SYNC_BATCH_PAGES")
        self.assertIsInstance(value, ast.Call)
        self.assertEqual(ast.literal_eval(value.args[1]), 2)
        self.assertEqual(ast.literal_eval(value.args[2]), 1)
        self.assertEqual(ast.literal_eval(value.args[3]), 8)


    def test_validator_rejects_enrichment_book_even_with_matching_subject_and_page_count(self):
        namespace, FakeFitz = load_validator()
        namespace["fitz"] = FakeFitz(["كتاب الفيزياء للسادس العلمي للمتميزين"] * 284)
        with self.assertRaisesRegex(RuntimeError, "نسخة المتميزين"):
            namespace["_validate_official_book_pdf"](
                "/unused.pdf",
                {"subject": "physics", "pages": 284, "year": 2027}
            )

if __name__ == "__main__":
    unittest.main()


def load_batch_reader(page_texts, vision_keys=None, ocr_result=None, visual_pages=None):
    tree = module_tree()
    node = function_node(tree, "_read_official_book_batch")
    quality_nodes = [
        item for item in tree.body
        if (
            isinstance(item, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id in {"_MOJI", "_PAGE_PLACEHOLDER"}
                for target in item.targets
            )
        ) or (
            isinstance(item, ast.FunctionDef)
            and item.name in {"page_quality_flags", "page_corrupt"}
        )
    ]
    calls = {"ocr": 0}
    visual_pages = set(visual_pages or {
        index + 1 for index, text in enumerate(page_texts) if not text.strip()
    })

    class FakePage:
        def __init__(self, text, number):
            self.text = text
            self.number = number
        def get_text(self, _kind):
            return self.text
        def get_images(self, full=False):
            return [("image",)] if self.number in visual_pages else []
        def get_drawings(self):
            return []

    class FakeDocument:
        def __init__(self, texts):
            self.pages = [FakePage(x, i + 1) for i, x in enumerate(texts)]
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def __getitem__(self, index):
            return self.pages[index]

    class FakeFitz:
        def open(self, _path):
            return FakeDocument(page_texts)

    def fake_ocr(*_args, **_kwargs):
        calls["ocr"] += 1
        total = len(_args[1]) if len(_args) > 1 else 0
        return list(ocr_result or []), total

    namespace = {
        "re": re,
        "collections": collections,
        "unicodedata": unicodedata,
        "fitz": FakeFitz(),
        "GEMINI_KEYS": list((vision_keys or {}).get("gemini", [])),
        "MISTRAL_KEYS": list((vision_keys or {}).get("mistral", [])),
        "OPENROUTER_KEYS": list((vision_keys or {}).get("openrouter", [])),
        "OCR_KEY": (vision_keys or {}).get("ocr", ""),
        "ocr_pdf_pages": fake_ocr,
        "_fix_reversed": lambda text: (text, False),
        "_book_sync_checkpoint": lambda: None,
    }
    exec(compile(ast.Module(body=quality_nodes + [node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_read_official_book_batch"], calls


def load_page_quality():
    tree = module_tree()
    wanted = {"_MOJI", "_PAGE_PLACEHOLDER", "page_quality_flags", "page_corrupt"}
    nodes = []
    for item in tree.body:
        if isinstance(item, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in {"_MOJI", "_PAGE_PLACEHOLDER"}
            for target in item.targets
        ):
            nodes.append(item)
        elif isinstance(item, ast.FunctionDef) and item.name in {
            "page_quality_flags", "page_corrupt"
        }:
            nodes.append(item)
    namespace = {
        "re": re,
        "collections": collections,
        "unicodedata": unicodedata,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class OfficialSixthBookSyncResourceTests(unittest.TestCase):
    def test_image_only_pages_do_not_abort_when_no_vision_provider_is_configured(self):
        text = "هذا نص عربي مستخرج من الصفحة ويكفي لفحص المسار. " * 2
        reader, calls = load_batch_reader([text, ""])
        pages, weak, unresolved = reader("/tmp/book.pdf", 1, 2)
        self.assertEqual(weak, 2)
        self.assertEqual(calls["ocr"], 0)
        self.assertEqual([p for p, _ in pages], [1])
        self.assertEqual(unresolved, [2])

    def test_weak_pages_use_single_page_ocr_only_when_provider_exists(self):
        reader, calls = load_batch_reader(["", "نص واضح " * 30], {"gemini": ["test-key"]})
        pages, weak, unresolved = reader("/tmp/book.pdf", 1, 2)
        self.assertEqual(weak, 1)
        self.assertEqual(calls["ocr"], 1)
        self.assertEqual([p for p, _ in pages], [2])
        self.assertEqual(unresolved, [1])

    def test_production_module_imports_collections_used_by_page_quality_checks(self):
        source = SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(SOURCE))
        imports = {
            alias.name.split(".")[0]
            for node in tree.body if isinstance(node, ast.Import)
            for alias in node.names
        }
        self.assertIn("collections", imports)

    def test_placeholder_text_is_never_treated_as_readable_page_content(self):
        helpers = load_page_quality()
        text = "لا يوجد نص معادلات رياضية في الصورة."
        self.assertIn("extractor_placeholder", helpers["page_quality_flags"](text))
        self.assertTrue(helpers["page_corrupt"](text))

    def test_private_use_font_glyphs_are_marked_for_ocr(self):
        helpers = load_page_quality()
        text = "نص عربي " + chr(0xF8FF) * 5 + " نص إضافي صالح ظاهرياً"
        self.assertIn("private_use_font_glyphs", helpers["page_quality_flags"](text))
        self.assertTrue(helpers["page_corrupt"](text))

    def test_repeated_extraction_noise_is_marked_corrupt(self):
        helpers = load_page_quality()
        line = "هذه عبارة مكررة من طبقة النص في ملف PDF"
        text = "\n".join([line] * 6)
        self.assertIn("repeated_line_noise", helpers["page_quality_flags"](text))
        self.assertTrue(helpers["page_corrupt"](text))

    def test_normal_arabic_paragraph_with_newlines_is_not_control_corrupt(self):
        helpers = load_page_quality()
        text = "هذا نص عربي سليم يشرح الفكرة العلمية بصورة واضحة.\n\nوهذا سطر ثانٍ من الشرح."
        self.assertNotIn("control_characters", helpers["page_quality_flags"](text))
        self.assertFalse(helpers["page_corrupt"](text))

    def test_ocr_result_replaces_placeholder_before_page_is_accepted(self):
        reader, _calls = load_batch_reader(
            ["لا يوجد نص معادلات رياضية في الصورة."],
            {"gemini": ["test-key"]},
            ocr_result=[(1, "هذا نص عربي مستخرج من الصورة ويحتوي على شرح علمي واضح ومتكامل.")],
            visual_pages={1},
        )
        pages, weak, unresolved = reader("/tmp/book.pdf", 1, 1)
        self.assertEqual(weak, 1)
        self.assertEqual(unresolved, [])
        self.assertIn("شرح علمي واضح", pages[0][1])

    def test_existing_index_quality_audit_reuses_the_active_db_connection(self):
        tree = module_tree()
        audit = function_node(tree, "_existing_book_index_issues")
        self.assertEqual(
            [arg.arg for arg in audit.args.args],
            ["source_id", "expected_pages", "con"],
        )
        called_db = any(
            isinstance(item, ast.Call)
            and isinstance(item.func, ast.Name)
            and item.func.id == "db"
            for item in ast.walk(audit)
        )
        self.assertFalse(called_db)
        prepare = function_node(tree, "_book_sync_prepare")
        calls = [
            item for item in ast.walk(prepare)
            if isinstance(item, ast.Call)
            and isinstance(item.func, ast.Name)
            and item.func.id == "_existing_book_index_issues"
        ]
        self.assertEqual(len(calls), 1)
        self.assertTrue(any(
            isinstance(arg, ast.Name) and arg.id == "con"
            for arg in calls[0].args
        ))

    def test_existing_books_with_at_least_eighty_percent_coverage_are_skipped(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("indexed_pages >= max(20, int(expected_pages * 0.80))", source)
        self.assertNotIn('abs(int(ready["pages"] or 0) - int(item["pages"])) <= 2', source)

    def test_active_question_generator_is_paused_during_import(self):
        node = function_node(module_tree(), "sync_official_sixth_books")
        names = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("qcfg", names)
        self.assertIn("qcfg_set", names)
        self.assertIn("qb_was_on", {
            item.id for item in ast.walk(node) if isinstance(item, ast.Name)
        })
