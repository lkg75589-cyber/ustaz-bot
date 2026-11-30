import ast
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
        metadata = {}
        def close(self):
            pass

    class FakeFitz:
        def __init__(self, pages):
            self.pages = pages

        def open(self, _path):
            return FakeDocument([FakePage(x) for x in self.pages])

    markers = literal_assignment(tree, "_BOOK_MARKERS")
    namespace = {
        "fitz": FakeFitz(["كتاب الرياضيات السادس العلمي"] * 240),
        "ar_norm": lambda value: (value or "").replace("ة", "ه").lower(),
        "_BOOK_MARKERS": markers,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace, FakeFitz


class OfficialSixthBookSyncTests(unittest.TestCase):
    def test_manifest_contains_only_unambiguous_candidate_books(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        self.assertEqual(len(books), 6)
        ids = [item["drive_id"] for item in books]
        self.assertEqual(len(ids), len(set(ids)))
        for item in books:
            self.assertRegex(item["drive_id"], r"^[A-Za-z0-9_-]{15,80}$")
            self.assertIn(item["subject"], {
                "math", "physics", "chemistry", "biology", "islamic",
                "english", "arabic", "french"
            })
            self.assertGreater(item["pages"], 20)
            self.assertTrue(item["source_page"].startswith("https://"))
            self.assertIn(item["subject"], {"physics", "chemistry", "biology", "islamic", "arabic", "french"})

    def test_manifest_covers_core_subjects_arabic_volumes_and_french(self):
        books = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS")
        subjects = {item["subject"] for item in books}
        self.assertEqual(subjects, {"physics", "chemistry", "biology", "arabic", "french"})
        arabic = [item for item in books if item["subject"] == "arabic"]
        self.assertEqual({item["pages"] for item in arabic}, {164, 112})
        self.assertTrue(any("الجزء الأول" in item["title"] for item in arabic))
        self.assertTrue(any("الجزء الثاني" in item["title"] for item in arabic))
        french = [item for item in books if item["subject"] == "french"]
        self.assertEqual(len(french), 1)
        self.assertEqual(french[0]["pages"], 80)
        self.assertEqual(french[0]["year"], 2027)

    def test_books_without_verified_direct_pdf_links_are_explicitly_pending(self):
        pending = literal_assignment(module_tree(), "SIXTH_SCIENTIFIC_BOOKS_PENDING")
        titles = {item["title"] for item in pending}
        self.assertEqual(len(pending), 7)
        self.assertTrue(any(item["subject"] == "math" for item in pending))
        islamic = next(item for item in pending if item["subject"] == "islamic")
        self.assertEqual(islamic["year"], 2027)
        self.assertEqual(islamic["backup_drive_id"], "19aMsXq2s1fgskmGidRvxkFl6XRIh9GnY")
        self.assertEqual(islamic["backup_pages"], 164)
        self.assertIn("2022", islamic["reason"])
        math = next(item for item in pending if item["subject"] == "math")
        self.assertEqual(math["pages"], 140)
        self.assertEqual(math["year"], 2027)
        self.assertEqual(math["page_claim_values"], [140, 220, 240])
        self.assertEqual(math["backup_pages"], 240)
        self.assertTrue(math["external_download_url"].startswith("https://teraboxlink.com/"))
        self.assertTrue(any(item["subject"] == "english" and "الطالب" in item["title"] for item in pending))
        english_student = next(item for item in pending if item["subject"] == "english" and "الطالب" in item["title"])
        self.assertEqual(english_student["backup_drive_id"], "1tkZ6vNzskd8QT9kQvjQ6ghEI-X0oulwV")
        self.assertEqual(english_student["page_claim_values"], [135, 143])
        self.assertEqual(english_student["backup_pages"], 143)
        self.assertFalse(any(item["subject"] in {"biology", "chemistry"} for item in pending))
        french = [item for item in pending if item["subject"] == "french"]
        self.assertEqual(len(french), 1)
        self.assertEqual(french[0]["pages"], 173)
        self.assertTrue(all(item["reason"] for item in pending))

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

    def test_pdf_validation_finds_subject_after_scanned_cover_and_front_matter(self):
        namespace, FakeFitz = load_validator()
        pages = [""] * 20 + ["كتاب الرياضيات السادس العلمي"] * 220
        namespace["fitz"] = FakeFitz(pages)
        count, has_text = namespace["_validate_official_book_pdf"](
            "/tmp/book.pdf", {"subject": "math", "pages": 240}
        )
        self.assertEqual(count, 240)
        self.assertTrue(has_text)

    def test_pdf_validation_does_not_reject_sparse_scanned_pages_for_missing_text_marker(self):
        namespace, FakeFitz = load_validator()
        pages = ["نص افتتاحي " * 12] * 8 + [""] * 232
        namespace["fitz"] = FakeFitz(pages)
        count, has_text = namespace["_validate_official_book_pdf"](
            "/tmp/book.pdf", {"subject": "math", "pages": 240}
        )
        self.assertEqual(count, 240)
        self.assertTrue(has_text)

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
    def test_owner_approval_is_required_to_activate_candidate_textbooks(self):
        node = function_node(module_tree(), "cmd_bookapprove")
        decorators = {
            item.id for item in node.decorator_list if isinstance(item, ast.Name)
        }
        self.assertIn("owner_only", decorators)
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("edition_status='approved'", source)
        self.assertIn("edition_source_url", source[source.index("def cmd_bookapprove"):source.index("def cmd_delbook")])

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
        self.assertIn("CREATE TABLE IF NOT EXISTS book_sync_jobs", source)
        node = function_node(module_tree(), "_book_sync_index_one")
        names = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("_source_add_raw", names)
        self.assertIn("_book_sync_reconcile", names)

    def test_pdf_preflight_verify_is_non_ingesting_and_does_not_run_question_generation(self):
        node = function_node(module_tree(), "verify_official_sixth_books")
        names = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("_download_official_book_to_temp", names)
        self.assertIn("fitz", {
            item.id for item in ast.walk(node) if isinstance(item, ast.Name)
        })
        self.assertNotIn("_book_sync_index_one", names)
        self.assertNotIn("_source_add_raw", names)
        self.assertNotIn("ocr_pdf_pages", names)
        self.assertNotIn("qcfg_set", names)

    def test_owner_can_check_status_and_request_safe_stop(self):
        node = function_node(module_tree(), "cmd_syncbooks")
        comparisons = {
            item.value for item in ast.walk(node)
            if isinstance(item, ast.Constant) and isinstance(item.value, str)
        }
        self.assertIn("status", comparisons)
        self.assertIn("verify", comparisons)
        self.assertIn("stop", comparisons)
        names = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("verify_official_sixth_books", {
            item.id for item in ast.walk(node) if isinstance(item, ast.Name)
        })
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


if __name__ == "__main__":
    unittest.main()


def load_batch_reader(page_texts, vision_keys=None):
    tree = module_tree()
    node = function_node(tree, "_read_official_book_batch")
    calls = {"ocr": 0}

    class FakePage:
        def __init__(self, text):
            self.text = text
        def get_text(self, _kind):
            return self.text

    class FakeDocument:
        def __init__(self, texts):
            self.pages = [FakePage(x) for x in texts]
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
        return [], len(_args[1] if len(_args) > 1 else [])

    namespace = {
        "fitz": FakeFitz(),
        "unicodedata": __import__("unicodedata"),
        "page_corrupt": lambda _text: False,
        "GEMINI_KEYS": list((vision_keys or {}).get("gemini", [])),
        "MISTRAL_KEYS": list((vision_keys or {}).get("mistral", [])),
        "OPENROUTER_KEYS": list((vision_keys or {}).get("openrouter", [])),
        "OCR_KEY": (vision_keys or {}).get("ocr", ""),
        "ocr_pdf_pages": fake_ocr,
        "_fix_reversed": lambda text: (text, False),
        "_book_sync_checkpoint": lambda: None,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_read_official_book_batch"], calls


class OfficialSixthBookSyncResourceTests(unittest.TestCase):
    def test_image_only_pages_do_not_abort_when_no_vision_provider_is_configured(self):
        text = "هذا نص عربي مستخرج من الصفحة ويكفي لفحص المسار. " * 2
        reader, calls = load_batch_reader([text, ""])
        pages, weak = reader("/tmp/book.pdf", 1, 2)
        self.assertEqual(weak, 2)
        self.assertEqual(calls["ocr"], 0)
        self.assertEqual([p for p, _ in pages], [1])

    def test_weak_pages_use_single_page_ocr_only_when_provider_exists(self):
        reader, calls = load_batch_reader(["", "نص واضح " * 30], {"gemini": ["test-key"]})
        pages, weak = reader("/tmp/book.pdf", 1, 2)
        self.assertEqual(weak, 1)
        self.assertEqual(calls["ocr"], 1)
        self.assertEqual([p for p, _ in pages], [2])

    def test_existing_books_with_at_least_eighty_percent_coverage_are_skipped(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("indexed_pages >= max(20, int(expected_pages * 0.98))", source)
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
