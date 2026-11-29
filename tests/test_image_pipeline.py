"""Regression tests for reliable, bounded image-question handling."""
import ast
import unittest
from pathlib import Path
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot (11).py"


def load_function(name, namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace[name]


class ImageQuestionPipelineTests(unittest.TestCase):
    def test_image_questions_are_answered_in_one_model_request(self):
        ask_multi = Mock(side_effect=AssertionError("image text must not be split serially"))
        ask_one = Mock(return_value=("solved", []))
        ask_teacher = load_function("ask_teacher", {
            "ask_multi": ask_multi,
            "_ask_one": ask_one,
            "classify_intent": lambda _q: "study",
        })

        result = ask_teacher(
            1, "السؤال الأول؟ السؤال الثاني؟", channel="telegram", from_image=True
        )

        self.assertEqual(result, ("solved", []))
        ask_multi.assert_not_called()
        ask_one.assert_called_once()
        self.assertTrue(ask_one.call_args.args[10])

    def test_normal_multi_question_text_keeps_existing_split_behavior(self):
        ask_multi = Mock(return_value=("multi answer", []))
        ask_one = Mock(return_value=("single answer", []))
        ask_teacher = load_function("ask_teacher", {
            "ask_multi": ask_multi,
            "_ask_one": ask_one,
            "classify_intent": lambda _q: "study",
        })

        result = ask_teacher(1, "السؤال الأول؟ السؤال الثاني؟", channel="telegram")

        self.assertEqual(result, ("multi answer", []))
        ask_multi.assert_called_once()
        ask_one.assert_not_called()

    def test_read_image_passes_one_shared_deadline_to_fallbacks(self):
        calls = []
        def fail_gemini(_image, _prompt, _mime, deadline):
            calls.append(("gemini", deadline))
            raise TimeoutError("provider timeout")
        def fail_mistral(_image, _prompt, _mime, deadline):
            calls.append(("mistral", deadline))
            raise TimeoutError("provider timeout")
        def use_ocr(_image, deadline):
            calls.append(("ocr", deadline))
            return "سؤال مقروء"

        clock = type("Clock", (), {"time": staticmethod(lambda: 100.0)})
        logger = type("Logger", (), {"warning": staticmethod(lambda *_a: None)})
        read_image = load_function("read_image", {
            "time": clock,
            "IMAGE_READ_BUDGET": 40,
            "GEMINI_KEYS": ["gem-key"],
            "MISTRAL_KEYS": ["mis-key"],
            "OCR_KEY": "ocr-key",
            "gemini_vision": fail_gemini,
            "mistral_vision": fail_mistral,
            "ocr_space": use_ocr,
            "VISION_PROMPT": "extract",
            "log": logger,
        })

        self.assertEqual(read_image(b"image", "image/jpeg"), ("سؤال مقروء", "OCR"))
        self.assertEqual([name for name, _deadline in calls], ["gemini", "mistral", "ocr"])
        self.assertEqual({deadline for _name, deadline in calls}, {140.0})

    def test_read_image_fails_fast_when_no_vision_provider_is_configured(self):
        clock = type("Clock", (), {"time": staticmethod(lambda: 100.0)})
        read_image = load_function("read_image", {
            "time": clock,
            "IMAGE_READ_BUDGET": 40,
            "GEMINI_KEYS": [],
            "MISTRAL_KEYS": [],
            "OCR_KEY": "",
        })
        with self.assertRaisesRegex(RuntimeError, "لا توجد خدمة لقراءة الصور"):
            read_image(b"image")

    def test_photo_download_uses_explicit_network_timeouts_and_size_limit(self):
        response = Mock()
        response.iter_content.return_value = [b"image", b"-bytes"]
        response.raise_for_status.return_value = None
        response.close.return_value = None
        requests = Mock()
        requests.get.return_value = response
        bot = Mock()
        bot.get_file.return_value = type("FileInfo", (), {"file_size": 10, "file_path": "photos/a.jpg"})()
        download_photo = load_function("download_photo", {
            "bot": bot,
            "requests": requests,
            "BOT_TOKEN": "test-token",
            "MAX_FILE": 100,
        })

        self.assertEqual(download_photo("file-id"), b"image-bytes")
        requests.get.assert_called_once_with(
            "https://api.telegram.org/file/bottest-token/photos/a.jpg",
            stream=True,
            timeout=(10, 20),
        )
        response.close.assert_called_once()

    def test_photo_handler_uses_bounded_download_and_reports_each_stage(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("def on_photo(m):")
        end = source.index("\n\n# ═══", start)
        handler = source[start:end]
        self.assertIn("download_photo(m.photo[-1].file_id)", handler)
        self.assertIn("أنزّل الصورة من تيليجرام", handler)
        self.assertIn("أقرأ النص والرسم", handler)
        self.assertIn("قريت الصورة، هسه أحل السؤال", handler)

    def test_photo_handler_accepts_short_valid_image_text(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("def on_photo(m):")
        end = source.index("def on_voice(m):", start)
        handler = source[start:end]
        self.assertIn("if not text.strip():", handler)
        self.assertNotIn("len(text.strip()) < 8", handler)

    def test_photo_handler_distinguishes_download_read_and_solve_failures(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("def on_photo(m):")
        end = source.index("\n\n# ═══", start)
        handler = source[start:end]
        self.assertIn('stage = "download"', handler)
        self.assertIn('stage = "read"', handler)
        self.assertIn('stage = "solve"', handler)
        self.assertIn("قريت الصورة، لكن صار خطأ أثناء حل السؤال", handler)
        self.assertIn("ما كدرت أقرأ نص الصورة", handler)

    def test_vision_and_answer_budgets_are_bounded_and_configurable(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('IMAGE_READ_BUDGET = _int("IMAGE_READ_BUDGET", 40, 15, 90)', source)
        self.assertIn('IMAGE_ANSWER_BUDGET = _int("IMAGE_ANSWER_BUDGET", 45, 15, 70)', source)
        self.assertIn("fallback_limit=0, fallback_on_429=False", source)
        self.assertIn("budget=IMAGE_ANSWER_BUDGET if from_image else None", source)
        self.assertIn("with llm_slot(wait=8 if budget is not None else 25)", source)


if __name__ == "__main__":
    unittest.main()
