"""Tests for Telegram Rich Message math rendering and safe fallback."""
import ast
import re
import unittest
from pathlib import Path
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot.py"


def load_function(name, namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    if name == "rich_math_html":
        wanted = {"normalize_math", "repair_latex_formula", "rich_math_html"}
        nodes = [
            node for node in tree.body
            if (isinstance(node, ast.FunctionDef) and node.name in wanted)
            or (isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in {"_LATEX_CMD", "_HAS_AR"}
                for target in node.targets
            ))
        ]
    else:
        nodes = [next(item for item in tree.body
                      if isinstance(item, ast.FunctionDef) and item.name == name)]
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace[name]


class RichMathMessageTests(unittest.TestCase):
    def test_display_math_becomes_telegram_math_block(self):
        fn = load_function("rich_math_html", {
            "re": re,
            "md_to_html": lambda value: value,
            "esc": lambda value: value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        })
        rendered = fn("الحل:\n$$\\left(\\frac{1+i}{\\sqrt{2}}\\right)^{-200}$$")
        self.assertIn("<tg-math-block>\\left(\\frac{1+i}{\\sqrt{2}}\\right)^{-200}</tg-math-block>", rendered)
        self.assertNotIn("$$", rendered)

    def test_inline_math_becomes_inline_telegram_math(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        rendered = fn("قانون $F=ma$ مهم")
        self.assertEqual(rendered, "قانون <tg-math>F=ma</tg-math> مهم")

    def test_bracket_math_delimiters_are_supported(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        rendered = fn(r"\[x^2+1\]")
        self.assertEqual(rendered.strip(), "<tg-math-block>x^2+1</tg-math-block>")

    def test_formula_html_characters_are_escaped(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value,
            "esc": lambda value: value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        })
        rendered = fn(r"$$x < y \land y > 0$$")
        self.assertIn("x &lt; y", rendered)
        self.assertIn("y &gt; 0", rendered)

    def test_rich_sender_uses_official_endpoint_and_preserves_reply(self):
        response = Mock(status_code=200)
        response.json.return_value = {"ok": True, "result": {"message_id": 9}}
        requests = Mock()
        requests.post.return_value = response
        fn = load_function("send_rich_message", {
            "BOT_TOKEN": "test-token",
            "fmt_sources": lambda _hits: [],
            "_rich_keyboard": lambda _kb: None,
            "rich_math_html": lambda value: "<p>" + value + "</p>",
            "esc": lambda value: value,
            "requests": requests,
            "log": Mock(),
            "json": __import__("json"),
        })
        message = type("Message", (), {"message_id": 12, "message_thread_id": None})()
        self.assertTrue(fn(5, "$x$", m=message))
        args = requests.post.call_args
        self.assertEqual(args.args[0], "https://api.telegram.org/bottest-token/sendRichMessage")
        self.assertEqual(args.kwargs["json"]["reply_parameters"], {"message_id": 12})
        self.assertEqual(args.kwargs["json"]["rich_message"]["html"], "<p>$x$</p>")

    def test_rich_sender_falls_back_when_api_rejects_feature(self):
        response = Mock(status_code=400)
        response.json.return_value = {"ok": False, "description": "unsupported"}
        requests = Mock()
        requests.post.return_value = response
        fn = load_function("send_rich_message", {
            "BOT_TOKEN": "test-token",
            "fmt_sources": lambda _hits: [],
            "_rich_keyboard": lambda _kb: None,
            "rich_math_html": lambda value: value,
            "esc": lambda value: value,
            "requests": requests,
            "log": Mock(),
            "json": __import__("json"),
        })
        self.assertFalse(fn(5, "answer"))


    def test_display_math_keeps_double_delimiters_and_formula_structure(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        formula = r"\left(\frac{1+i}{\sqrt{2}}\right)^{-200}"
        rendered = fn("$$" + formula + "$$")
        self.assertEqual(rendered.strip(), "<tg-math-block>" + formula + "</tg-math-block>")

    def test_missing_backslashes_on_common_latex_commands_are_repaired(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        rendered = fn("$$frac{a}{b}+sqrt{x}$$")
        self.assertEqual(rendered.strip(), r"<tg-math-block>\frac{a}{b}+\sqrt{x}</tg-math-block>")

    def test_display_bracket_delimiters_remain_display_math(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        rendered = fn(r"\[\frac{a}{b}\]")
        self.assertEqual(rendered.strip(), r"<tg-math-block>\frac{a}{b}</tg-math-block>")

    def test_nested_fraction_and_quadratic_formula_keep_full_structure(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        nested = r"\frac{\frac{a}{b}+\frac{c}{d}}{\sqrt{x^2+1}}"
        rendered = fn("$$" + nested + "$$")
        self.assertEqual(rendered.strip(), "<tg-math-block>" + nested + "</tg-math-block>")
        quadratic = r"x_1=\frac{-b\pm\sqrt{b^2-4ac}}{2a}"
        rendered = fn("$$" + quadratic + "$$")
        self.assertEqual(rendered.strip(), "<tg-math-block>" + quadratic + "</tg-math-block>")

    def test_inline_math_does_not_consume_adjacent_arabic_text(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        rendered = fn("القانون هو $F=ma$ ثم نعوض بالقيم.")
        self.assertEqual(rendered, "القانون هو <tg-math>F=ma</tg-math> ثم نعوض بالقيم.")

    def test_aligned_multiline_derivation_is_preserved_for_mobile(self):
        fn = load_function("rich_math_html", {
            "re": re, "md_to_html": lambda value: value, "esc": lambda value: value,
        })
        formula = r"\begin{aligned} x &= \frac{-b}{2a} \\ &= \frac{-b\pm\sqrt{b^2-4ac}}{2a} \end{aligned}"
        rendered = fn("$$" + formula + "$$")
        self.assertEqual(rendered.strip(), "<tg-math-block>" + formula + "</tg-math-block>")


    def test_telegram_prompt_requests_aligned_display_math_for_long_solutions(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        assignment = next(
            node for node in tree.body
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "FMT_TELEGRAM"
                for target in node.targets
            )
        )
        prompt = eval(compile(ast.Expression(assignment.value), str(SOURCE), "eval"), {})
        self.assertIn(r"\begin{aligned}", prompt)
        self.assertIn("$$...$$", prompt)
        self.assertIn("&=", prompt)
        self.assertIn(r"\\", prompt)
        self.assertIn("سطر مستقل", prompt)
