"""Regression tests for reliable, bounded image-question handling."""
import ast
import unittest
from pathlib import Path
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot.py"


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

    def test_read_image_reserves_time_for_each_fallback_provider(self):
        calls = []
        def fail_gemini(_image, _prompt, _mime, deadline):
            calls.append(("gemini", deadline))
            raise TimeoutError("provider timeout")
        def fail_mistral(_image, _prompt, _mime, deadline):
            calls.append(("mistral", deadline))
            raise TimeoutError("provider timeout")
        def fail_openrouter(_image, _prompt, _mime, deadline):
            calls.append(("openrouter", deadline))
            raise TimeoutError("provider timeout")
        def fail_mistral_ocr(_image, _mime, deadline):
            calls.append(("mistral_ocr", deadline))
            raise TimeoutError("OCR timeout")
        def use_ocr(_image, deadline):
            calls.append(("ocr", deadline))
            return "سؤال مقروء"

        clock = type("Clock", (), {"time": staticmethod(lambda: 100.0)})
        logger = type("Logger", (), {"warning": staticmethod(lambda *_a: None)})
        read_image = load_function("read_image", {
            "time": clock,
            "IMAGE_READ_BUDGET": 55,
            "IMAGE_GEMINI_BUDGET": 20,
            "IMAGE_MISTRAL_VISION_BUDGET": 14,
            "IMAGE_OPENROUTER_BUDGET": 18,
            "GEMINI_KEYS": ["gem-key"],
            "GEMINI_VISION_MODEL": "gemini-3.8-flash",
            "MISTRAL_KEYS": ["mis-key"],
            "MISTRAL_VISION_MODEL": "mistral-small-latest",
            "MISTRAL_OCR_MODEL": "mistral-ocr-latest",
            "MISTRAL_OCR_ENABLED": False,
            "OPENROUTER_KEYS": ["or-key"],
            "OPENROUTER_VISION_MODELS": ["google/gemini-3.8-flash"],
            "OCR_KEY": "ocr-key",
            "gemini_vision": fail_gemini,
            "mistral_vision": fail_mistral,
            "openrouter_vision": fail_openrouter,
            "mistral_ocr": fail_mistral_ocr,
            "ocr_space": use_ocr,
            "_vision_begin": lambda: None,
            "_vision_record": lambda *_a: None,
            "VISION_PROMPT": "extract",
            "log": logger,
        })

        self.assertEqual(read_image(b"image", "image/jpeg"), ("سؤال مقروء", "OCR"))
        self.assertEqual([name for name, _deadline in calls], ["gemini", "mistral", "openrouter", "ocr"])
        self.assertEqual(calls, [
            ("gemini", 119.8),
            ("mistral", 114.0),
            ("openrouter", 114.85),
            ("ocr", 155.0),
        ])

    def test_gemini_vision_falls_back_from_restricted_custom_model(self):
        calls = []
        class Response:
            status_code = 200
            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": "النص المقروء"}]}}]}
        def gemini_call(_key, _body, timeout, **kwargs):
            calls.append((kwargs["model_override"], timeout))
            if kwargs["model_override"] == "gemini-2.5-flash":
                return type("NotFound", (), {"status_code": 404})()
            return Response()
        class Slot:
            def __enter__(self): return self
            def __exit__(self, *_a): return False
        class Clock:
            @staticmethod
            def time(): return 100.0
        rr = type("RoundRobin", (), {"__next__": lambda self: 0})()
        vision = load_function("gemini_vision", {
            "time": Clock,
            "IMAGE_READ_BUDGET": 45,
            "GEMINI_KEYS": ["key-1"],
            "GEMINI_VISION_MODEL": "gemini-2.5-flash",
            "_GEMINI_VISION_USED": type("UsedModel", (), {"model": ""})(),
            "_RR": rr,
            "llm_slot": lambda **_k: Slot(),
            "_brk_open": lambda _k: False,
            "_brk_trip": lambda *_a: None,
            "_retry_after": lambda _r: 20,
            "_err_msg": lambda _r: "model not available",
            "gemini_call": gemini_call,
            "_gem_text": lambda response: response.json()["candidates"][0]["content"]["parts"][0]["text"],
            "base64": __import__("base64"),
        })
        self.assertEqual(vision(b"image", "read", deadline=140), "النص المقروء")
        self.assertEqual([model for model, _timeout in calls], ["gemini-2.5-flash", "gemini-3.8-flash"])
        self.assertEqual(vision.__globals__["_GEMINI_VISION_USED"].model, "gemini-3.8-flash")

    def test_gemini_vision_has_breakers_separate_from_text_provider(self):
        calls = []
        tripped = []
        class Response:
            status_code = 200
            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": "قُرئت الصورة"}]}}]}
        class Denied:
            status_code = 403
        def gemini_call(key, _body, _timeout, **_kwargs):
            calls.append(key)
            return Denied() if key == "text-busy-key" else Response()
        class Slot:
            def __enter__(self): return self
            def __exit__(self, *_a): return False
        rr = type("RoundRobin", (), {"__next__": lambda self: 0})()
        vision = load_function("gemini_vision", {
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "IMAGE_READ_BUDGET": 45,
            "GEMINI_KEYS": ["text-busy-key", "image-ok-key"],
            "GEMINI_VISION_MODEL": "gemini-3.8-flash",
            "_GEMINI_VISION_USED": type("UsedModel", (), {"model": ""})(),
            "_RR": rr,
            "llm_slot": lambda **_k: Slot(),
            # Simulate text Gemini key 1 being open; image breaker must remain independent.
            "_brk_open": lambda name: name == "gem1",
            "_brk_trip": lambda name, secs: tripped.append((name, secs)),
            "_retry_after": lambda _r: 20,
            "_err_msg": lambda _r: "permission denied",
            "gemini_call": gemini_call,
            "_gem_text": lambda response: response.json()["candidates"][0]["content"]["parts"][0]["text"],
            "base64": __import__("base64"),
        })
        self.assertEqual(vision(b"image", "read", deadline=140), "قُرئت الصورة")
        self.assertEqual(calls, ["text-busy-key", "image-ok-key"])
        self.assertIn(("gemv:1", 90), tripped)

    def test_openrouter_vision_falls_back_to_second_image_model(self):
        import base64
        calls = []
        class Response:
            def __init__(self, status, body=None):
                self.status_code = status
                self._body = body or {}
            def json(self):
                return self._body
        requests = Mock()
        requests.post.side_effect = [
            Response(200, {"model": "nvidia/nemotron-3.5-super-vl:free", "choices": [{"finish_reason": "stop", "message": {"content": ""}}]}),
            Response(404, {"error": {"message": "model unavailable"}}),
            Response(200, {"model": "mistralai/ministral-14b-2512", "choices": [{"message": {"content": "النص المستخرج عبر OpenRouter"}}]}),
        ]
        class Slot:
            def __enter__(self): return self
            def __exit__(self, *_a): return False
        rr = type("RoundRobin", (), {"__next__": lambda self: 0})()
        vision = load_function("openrouter_vision", {
            "OPENROUTER_KEYS": ["or-key"],
            "OPENROUTER_BASE": "https://openrouter.ai/api/v1",
            "OPENROUTER_VISION_MODELS": ["nvidia/nemotron-3.5-super-vl:free", "bad/vision-model", "mistralai/ministral-14b-2512"],
            "IMAGE_READ_BUDGET": 45,
            "WEB": {"url": ""},
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "_RR": rr,
            "llm_slot": lambda **_k: Slot(),
            "_brk_open": lambda _name: False,
            "_brk_trip": lambda *_a: None,
            "_retry_after": lambda _r: 20,
            "_err_msg": lambda r: r.json()["error"]["message"],
            "requests": requests,
            "base64": base64,
            "_clean_ans": lambda text: text.strip(),
            "_OPENROUTER_VISION_USED": type("UsedModel", (), {"model": ""})(),
        })
        self.assertEqual(vision(b"img", "read", deadline=140), "النص المستخرج عبر OpenRouter")
        self.assertEqual([call.kwargs["json"]["model"] for call in requests.post.call_args_list],
                         ["nvidia/nemotron-3.5-super-vl:free", "bad/vision-model", "mistralai/ministral-14b-2512"])
        self.assertEqual(requests.post.call_args_list[0].kwargs["json"]["reasoning"], {"enabled": False})
        self.assertEqual(requests.post.call_args_list[0].kwargs["timeout"], (5, 8))
        self.assertEqual(vision.__globals__["_OPENROUTER_VISION_USED"].model, "mistralai/ministral-14b-2512")

    def test_mistral_ocr_uses_base64_image_and_parses_markdown(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"pages": [{"markdown": "x = 2"}]}
        requests = Mock()
        requests.post.return_value = response
        clock = type("Clock", (), {"time": staticmethod(lambda: 100.0)})
        rr = type("RoundRobin", (), {"__next__": lambda self: 0})()
        ocr = load_function("mistral_ocr", {
            "MISTRAL_KEYS": ["mistral-key"],
            "MISTRAL_BASE": "https://api.mistral.ai/v1",
            "MISTRAL_OCR_MODEL": "mistral-ocr-latest",
            "MISTRAL_OCR_DISABLED_UNTIL": 0.0,
            "IMAGE_READ_BUDGET": 40,
            "time": clock,
            "base64": __import__("base64"),
            "_RR": rr,
            "_brk_open": lambda _k: False,
            "_brk_trip": lambda *_a: None,
            "_retry_after": lambda _r: 20,
            "_err_msg": lambda _r: "provider error",
            "requests": requests,
            "re": __import__("re"),
        })
        self.assertEqual(ocr(b"image", "image/jpeg", 140), "x = 2")
        args = requests.post.call_args
        self.assertEqual(args.args[0], "https://api.mistral.ai/v1/ocr")
        self.assertEqual(args.kwargs["json"]["model"], "mistral-ocr-latest")
        self.assertEqual(args.kwargs["json"]["document"]["type"], "image_url")
        self.assertTrue(args.kwargs["json"]["document"]["image_url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(args.kwargs["timeout"], (5, 18))

    def test_ocr_space_accepts_short_valid_equation(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "IsErroredOnProcessing": False,
            "ParsedResults": [{"ParsedText": "x=2"}],
        }
        requests = Mock()
        requests.post.return_value = response
        ocr = load_function("ocr_space", {
            "OCR_KEY": "ocr-key",
            "OCR_URL": "https://example.test/ocr",
            "IMAGE_READ_BUDGET": 40,
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "requests": requests,
            "re": __import__("re"),
            "log": type("Logger", (), {"warning": staticmethod(lambda *_a: None)})(),
        })
        self.assertEqual(ocr(b"image", 140), "x=2")

    def test_read_image_fails_fast_when_no_vision_provider_is_configured(self):
        clock = type("Clock", (), {"time": staticmethod(lambda: 100.0)})
        read_image = load_function("read_image", {
            "time": clock,
            "IMAGE_READ_BUDGET": 40,
            "GEMINI_KEYS": [],
            "MISTRAL_KEYS": [],
            "OPENROUTER_KEYS": [],
            "MISTRAL_OCR_ENABLED": False,
            "OCR_KEY": "",
            "_vision_begin": lambda: None,
            "_vision_record": lambda *_a: None,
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
        self.assertIn("image_history_content", handler)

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
        self.assertIn("فشلت خدمات قراءة الصورة", handler)
        self.assertIn("وصلت الصورة، لكن خدمات قراءة النص تعطّلت مؤقتاً", handler)

    def test_vision_and_answer_budgets_are_bounded_and_configurable(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('IMAGE_READ_BUDGET = _int("IMAGE_READ_BUDGET", 55, 20, 90)', source)
        self.assertIn('IMAGE_GEMINI_BUDGET = _int("IMAGE_GEMINI_BUDGET", 20, 5, 40)', source)
        self.assertIn('IMAGE_MISTRAL_VISION_BUDGET = _int("IMAGE_MISTRAL_VISION_BUDGET", 14, 5, 40)', source)
        self.assertIn('IMAGE_OPENROUTER_BUDGET = _int("IMAGE_OPENROUTER_BUDGET", 18, 5, 35)', source)
        self.assertIn('gemini_call(key, body, min(6, left)', source)
        self.assertIn('google/gemma-4-31b-it:free', source)
        self.assertIn('مخرجات reasoning بلا نص نهائي', source)
        self.assertIn('MISTRAL_OCR_ENABLED = _env("MISTRAL_OCR_ENABLED", "0")', source)
        self.assertIn("def openrouter_vision(", source)
        self.assertIn('IMAGE_ANSWER_BUDGET = _int("IMAGE_ANSWER_BUDGET", 45, 15, 70)', source)
        self.assertIn("fallback_on_429=False", source)
        self.assertIn("fallback_limit=0", source)
        self.assertIn("budget=IMAGE_ANSWER_BUDGET if from_image else None", source)
        self.assertIn("with llm_slot(wait=8 if budget is not None else 25)", source)


    def test_image_history_keeps_ocr_for_followups_but_hides_it_from_chat_bubble(self):
        marker = "\n\n[النص المستخرج من الصورة - سياق داخلي]\n"
        make_content = load_function("image_history_content", {"_IMAGE_HISTORY_MARKER": marker})
        display_content = load_function("display_history_content", {"_IMAGE_HISTORY_MARKER": marker})
        stored = make_content("[صورة] حل السؤال", "x=2")
        self.assertIn(marker + "x=2", stored)
        self.assertEqual(display_content(stored), "[صورة] حل السؤال")

    def test_miniapp_ocr_sends_short_equations_to_teacher_and_saves_context(self):
        import base64

        class FakeDB:
            def __init__(self):
                self.statements = []
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def execute(self, sql, params):
                self.statements.append((sql, params))

        marker = "\n\n[النص المستخرج من الصورة - سياق داخلي]\n"
        make_content = load_function("image_history_content", {"_IMAGE_HISTORY_MARKER": marker})
        fake_db = FakeDB()
        stats = {"photos": 0}
        save_message = Mock(side_effect=[41, 42])
        ask_teacher = Mock(return_value=("الجواب", ["مصدر"]))
        api_ocr = load_function("api_ocr", {
            "base64": base64,
            "_sniff_image": lambda _image: "image/jpeg",
            "_app_chat_id": lambda body: body.get("chat_id"),
            "err": lambda message, code=400: {"error": message, "code": code},
            "db_save_message": save_message,
            "read_image_for_question": lambda _image, _mime: ("x=2", "OCR"),
            "is_owner": lambda _uid: False,
            "log": Mock(),
            "STATS": stats,
            "image_history_content": make_content,
            "db": lambda: fake_db,
            "ask_teacher": ask_teacher,
            "Busy": type("Busy", (Exception,), {}),
            "AllFailed": type("AllFailed", (Exception,), {}),
            "_subj": lambda _body: "math",
            "guess_subject": lambda _question: "math",
            "fmt_sources": lambda hits: hits,
            "heavy_api": lambda _uid, fn: fn(),
        })

        result = api_ocr(7, {"first_name": "طالب"}, {
            "image": base64.b64encode(b"image-bytes").decode("ascii"),
            "question": "",
            "chat_id": 9001,
        })

        self.assertEqual(result["answer"], "الجواب")
        self.assertEqual(ask_teacher.call_args.args[1], "x=2")
        self.assertTrue(ask_teacher.call_args.kwargs["from_image"])
        self.assertEqual(ask_teacher.call_args.kwargs["history_before_id"], 41)
        self.assertEqual(save_message.call_args_list[0].args[1], "user")
        self.assertIn(marker + "x=2", fake_db.statements[0][1][0])
        self.assertEqual(stats["photos"], 1)

    def test_environment_file_does_not_override_host_environment(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("load_dotenv(fp, override=False)", source)
        self.assertIn("if k and k not in os.environ:", source)


    def test_mistral_ocr_402_disables_all_account_keys_for_one_hour(self):
        response = Mock()
        response.status_code = 402
        requests = Mock()
        requests.post.return_value = response
        tripped = []
        rr = type("RoundRobin", (), {"__next__": lambda self: 0})()
        ocr = load_function("mistral_ocr", {
            "MISTRAL_KEYS": ["key-1", "key-2"],
            "MISTRAL_BASE": "https://api.mistral.ai/v1",
            "MISTRAL_OCR_MODEL": "mistral-ocr-latest",
            "MISTRAL_OCR_DISABLED_UNTIL": 0.0,
            "IMAGE_READ_BUDGET": 40,
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "base64": __import__("base64"),
            "_RR": rr,
            "_brk_open": lambda _key: False,
            "_brk_trip": lambda key, seconds: tripped.append((key, seconds)),
            "_retry_after": lambda _response: 20,
            "_err_msg": lambda _response: "subscription required",
            "requests": requests,
            "re": __import__("re"),
        })

        with self.assertRaisesRegex(RuntimeError, "HTTP 402"):
            ocr(b"image", "image/jpeg", 140)

        requests.post.assert_called_once()
        self.assertEqual(set(tripped), {("mistralocr:0", 90), ("mistralocr:1", 90)})
        self.assertEqual(ocr.__globals__["MISTRAL_OCR_DISABLED_UNTIL"], 3700.0)
        with self.assertRaisesRegex(RuntimeError, "متوقف مؤقتاً"):
            ocr(b"image", "image/jpeg", 140)
        requests.post.assert_called_once()

    def test_read_image_keeps_each_provider_failure_in_diagnostics(self):
        import threading

        ns = {
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "IMAGE_READ_BUDGET": 45,
            "IMAGE_GEMINI_BUDGET": 16,
            "IMAGE_MISTRAL_VISION_BUDGET": 12,
            "IMAGE_OPENROUTER_BUDGET": 12,
            "GEMINI_KEYS": ["gemini-key"],
            "MISTRAL_KEYS": ["mistral-key"],
            "OPENROUTER_KEYS": ["openrouter-key"],
            "OPENROUTER_VISION_MODELS": ["google/gemini-3.8-flash"],
            "MISTRAL_OCR_ENABLED": False,
            "OCR_KEY": "",
            "GEMINI_VISION_MODEL": "gemini-3.8-flash",
            "MISTRAL_VISION_MODEL": "mistral-small-latest",
            "MISTRAL_OCR_MODEL": "mistral-ocr-latest",
            "VISION_PROMPT": "extract",
            "_GEMINI_VISION_USED": type("UsedModel", (), {"model": ""})(),
            "_MISTRAL_VISION_USED": type("UsedModel", (), {"model": ""})(),
            "_OPENROUTER_VISION_USED": type("UsedModel", (), {"model": ""})(),
            "VISION_LAST": {"at": 0.0, "state": "", "provider": "", "detail": "", "attempts": []},
            "_VISION_LOCK": threading.Lock(),
            "_safe_vision_error": lambda error: str(error),
            "gemini_vision": lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("Gemini HTTP 403")),
            "mistral_vision": lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("Mistral vision HTTP 429")),
            "openrouter_vision": lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("OpenRouter HTTP 402")),
            "mistral_ocr": lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("paid OCR must stay disabled")),
            "ocr_space": lambda *_a: "unused",
            "log": type("Logger", (), {"warning": staticmethod(lambda *_a: None)})(),
        }
        load_function("_vision_begin", ns)
        load_function("_vision_record", ns)
        read_image = load_function("read_image", ns)

        with self.assertRaisesRegex(RuntimeError, "فشلت جميع مسارات قراءة الصورة"):
            read_image(b"image", "image/jpeg")

        attempts = ns["VISION_LAST"]["attempts"]
        self.assertEqual([item["provider"] for item in attempts], [
            "Gemini Vision", "Mistral Vision", "OpenRouter Vision"
        ])
        self.assertIn("Gemini HTTP 403", attempts[0]["detail"])
        self.assertIn("Mistral vision HTTP 429", attempts[1]["detail"])
        self.assertIn("OpenRouter HTTP 402", attempts[2]["detail"])

    def test_update_report_is_html_and_is_sent_only_to_owner_ids(self):
        import html
        import io
        import os
        import tempfile
        from datetime import datetime

        bot = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            ns = {
                "datetime": datetime,
                "html": html,
                "io": io,
                "os": os,
                "hashlib": __import__("hashlib"),
                "json": __import__("json"),
                "APP_DIR": tmp,
                "GH_FILES": [("bot.py", os.path.join(tmp, "bot.py"))],
                "UPDATE_VALIDATION": ["نجح فحص صياغة Python: bot.py"],
                "GH_REPO": "owner/repo",
                "GH_BRANCH": "main",
                "OWNER_IDS": {12345},
                "bot": bot,
                "log": Mock(),
                "_safe_update_error": lambda error: str(error),
            }
            report_html = load_function("_update_report_html", ns)
            send_report = load_function("send_update_report", ns)

            document = report_html(["bot.py", "<script>.js"], trigger="manual")
            self.assertIn("<!doctype html>", document)
            self.assertIn("&lt;script&gt;.js", document)
            self.assertIn("نجح فحص صياغة Python", document)
            self.assertIn("لا تُنفّذ على خادم الاستضافة", document)

            self.assertEqual(send_report(["bot.py"], trigger="manual"), 1)
            bot.send_document.assert_called_once()
            args, kwargs = bot.send_document.call_args
            self.assertEqual(args[0], 12345)
            self.assertTrue(args[1].name.endswith(".html"))
            self.assertIn("تقرير تحديث المدرّس الذكي", args[1].getvalue().decode("utf-8"))
            self.assertIn("تقرير تحديث الأستاذ", kwargs["caption"])
            self.assertTrue(os.path.isfile(os.path.join(tmp, ".update-report-sent.json")))


    def test_math_image_detector_recognizes_iraqi_math_questions(self):
        detector = load_function("is_math_image_question", {
            "re": __import__("re"),
            "ar_norm": lambda value: str(value or "").lower(),
        })
        self.assertTrue(detector("جد قيمة (1+i)/sqrt(2)^-200"))
        self.assertTrue(detector("احسب قيمة 4 + 7"))
        self.assertFalse(detector("اشرح وظيفة الميتوكوندريا"))

    def test_math_image_verification_uses_a_second_vision_provider(self):
        import threading

        corrected = "جد قيمة $\\left(\\frac{1+i}{\\sqrt{2}}\\right)^{-200}$ مع الحفاظ على الأس خارج القوس"
        mistral = Mock(return_value=corrected)
        gemini = Mock(side_effect=AssertionError("primary provider must not be repeated when an alternative exists"))
        verifier = load_function("verify_math_image", {
            "re": __import__("re"),
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "IMAGE_MATH_VERIFY_BUDGET": 10,
            "_VISION_LOCK": threading.Lock(),
            "VISION_LAST": {"provider": "Gemini/gemini-3.8-flash"},
            "GEMINI_KEYS": ["gem-key"],
            "MISTRAL_KEYS": ["mis-key"],
            "OPENROUTER_KEYS": [],
            "gemini_vision": gemini,
            "mistral_vision": mistral,
            "openrouter_vision": Mock(),
            "is_math_image_question": lambda _text: True,
            "math_verify_prompt": lambda value: "راجع النص: " + value,
            "_vision_record": Mock(),
            "log": Mock(),
        })

        result = verifier(b"original-image", "قراءة أولية", "image/jpeg")

        self.assertEqual(result, corrected)
        gemini.assert_not_called()
        mistral.assert_called_once()
        self.assertEqual(mistral.call_args.args[:3], (b"original-image", "راجع النص: قراءة أولية", "image/jpeg"))

    def test_math_image_verifier_falls_back_without_blocking_question_when_unavailable(self):
        import threading

        verifier = load_function("verify_math_image", {
            "re": __import__("re"),
            "time": type("Clock", (), {"time": staticmethod(lambda: 100.0)}),
            "IMAGE_MATH_VERIFY_BUDGET": 10,
            "_VISION_LOCK": threading.Lock(),
            "VISION_LAST": {"provider": "Gemini/gemini-3.8-flash"},
            "GEMINI_KEYS": [],
            "MISTRAL_KEYS": [],
            "OPENROUTER_KEYS": [],
            "gemini_vision": Mock(),
            "mistral_vision": Mock(),
            "openrouter_vision": Mock(),
            "is_math_image_question": lambda _text: True,
            "math_verify_prompt": lambda value: value,
            "_vision_record": Mock(),
            "log": Mock(),
        })
        self.assertEqual(verifier(b"image", "initial text"), "")

    def test_image_question_reader_uses_verification_only_for_math(self):
        read = Mock(return_value=("سؤال رياضي 2+2", "Vision"))
        verify = Mock(return_value="النص الرياضي بعد التحقق")
        wrapper = load_function("read_image_for_question", {
            "read_image": read,
            "is_math_image_question": lambda text: "2+2" in text,
            "verify_math_image": verify,
        })
        self.assertEqual(wrapper(b"image", "image/png"), ("النص الرياضي بعد التحقق", "Vision"))
        verify.assert_called_once_with(b"image", "سؤال رياضي 2+2", "image/png")

        read.return_value = ("اشرح الخلية", "Vision")
        verify.reset_mock()
        self.assertEqual(wrapper(b"image", "image/png"), ("اشرح الخلية", "Vision"))
        verify.assert_not_called()

    def test_telegram_and_miniapp_use_the_same_math_image_pipeline(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("def on_photo(m):")
        end = source.index("def on_voice(m):", start)
        self.assertIn("read_image_for_question(image)", source[start:end])

        start = source.index("def api_ocr(uid, user, body):")
        end = source.index("def api_opinion(uid, user, body):", start)
        self.assertIn("read_image_for_question(img, mime)", source[start:end])
        self.assertIn("MATH_IMAGE_ANSWER_POLICY", source[source.index("def _ask_one("):source.index("def parse_quiz_json(")])


if __name__ == "__main__":
    unittest.main()
