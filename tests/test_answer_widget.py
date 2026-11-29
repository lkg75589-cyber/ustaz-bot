import ast
import html
import re
import unittest
import zlib
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_widget_renderer():
    """Load pure widget-rendering functions without importing or starting the bot."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {
        "_widget_kind",
        "_widget_heading",
        "_widget_inline",
        "_widget_render_lines",
        "answer_widget_html",
    }
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    found = {node.name for node in nodes}
    if found != wanted:
        raise AssertionError(f"Missing widget functions: {sorted(wanted - found)}")

    namespace = {
        "re": re,
        "zlib": zlib,
        "esc": lambda value: html.escape(str(value if value is not None else ""), quote=False),
        "tg_text": lambda value: value,
        "fmt_sources": lambda hits: list(hits or []),
        "ar_norm": lambda value: str(value or "").lower(),
    }
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["answer_widget_html"]


class AnswerWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.render = staticmethod(load_widget_renderer())

    def test_colors_data_steps_and_final_result(self):
        result = self.render(
            "**المعطيات**\nكتلة المادة 8.2 g\n\n"
            "**1. حساب المولات**\nعدد المولات = 0.10 mol\n\n"
            "**الجواب النهائي**\npH = 5"
        )
        self.assertIn('class="data"', result)
        self.assertIn('class="step"', result)
        self.assertIn('class="result"', result)
        self.assertIn("pH = 5", result)

    def test_escapes_student_text_as_html(self):
        result = self.render("**ملاحظة**\n<script>alert(1)</script>")
        self.assertIn("&lt;script&gt;", result)
        self.assertNotIn("<script>alert(1)</script>", result)

    def test_long_answers_are_paginated(self):
        answer = "\n\n".join(
            f"**الخطوة {i}.**\nتفاصيل الخطوة رقم {i} وشرحها." for i in range(1, 8)
        )
        result = self.render(answer)
        self.assertGreaterEqual(result.count('class="answer-page'), 3)
        self.assertIn('id="page-prev"', result)
        self.assertIn('id="page-next"', result)
        self.assertIn("addEventListener", result)

    def test_widget_stays_within_telegram_size_limits(self):
        answer = "\n\n".join(
            f"**الخطوة {i}.**\n" + ("شرح تفصيلي للحل " * 12) for i in range(1, 8)
        )
        result = self.render(answer)
        encoded = result.encode("utf-8")
        self.assertLessEqual(len(encoded), 32768)
        self.assertLessEqual(len(zlib.compress(encoded, 9)), 4096)

    def test_includes_sources(self):
        result = self.render("**الجواب النهائي**\nتم الحل.", ["كتاب الكيمياء، ص 12"])
        self.assertIn("كتاب الكيمياء، ص 12", result)


if __name__ == "__main__":
    unittest.main()
