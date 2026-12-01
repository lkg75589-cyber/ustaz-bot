import tempfile
import unittest
from pathlib import Path

from training.train_lora import load_records


class TrainingDatasetInputTests(unittest.TestCase):
    def _file(self, content):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "dataset.jsonl"
        path.write_text(content, encoding="utf-8")
        return path

    def test_loads_only_the_requested_valid_split(self):
        path = self._file(
            '{"split":"train","text":"هذا مثال تدريب صحيح وطويل بما يكفي."}\n'
            '{"split":"validation","text":"هذا مثال تحقق صحيح وطويل بما يكفي."}\n'
            '{"split":"test","text":"هذا مثال اختبار منفصل وطويل بما يكفي."}\n'
        )
        self.assertEqual(
            load_records(path, "train"),
            ["هذا مثال تدريب صحيح وطويل بما يكفي."],
        )

    def test_rejects_json_scalar_records(self):
        path = self._file('[]\n')
        with self.assertRaisesRegex(ValueError, "JSON object"):
            load_records(path, "train")

    def test_rejects_malformed_json_with_line_number(self):
        path = self._file('{"split":"train","text":"هذا نص تدريب صالح وطويل بما يكفي للاختبار."}\nnot-json\n')
        with self.assertRaisesRegex(ValueError, "line 2"):
            load_records(path, "train")

    def test_rejects_invalid_or_non_string_split_values(self):
        for record in (
            '{"split":"dev","text":"هذا نص تدريب تجريبي طويل بما يكفي."}\n',
            '{"split":[],"text":"هذا نص تدريب تجريبي طويل بما يكفي."}\n',
        ):
            with self.subTest(record=record):
                with self.assertRaisesRegex(ValueError, "split"):
                    load_records(self._file(record), "train")

    def test_rejects_non_string_or_too_short_training_text(self):
        for text_value in (12, "قصير"):
            path = self._file(
                '{"split":"train","text":' + __import__("json").dumps(text_value, ensure_ascii=False) + '}\n'
            )
            with self.subTest(text=text_value):
                with self.assertRaisesRegex(ValueError, "training text"):
                    load_records(path, "train")

    def test_rejects_unknown_requested_split(self):
        with self.assertRaisesRegex(ValueError, "split must be"):
            load_records(self._file('{"split":"train","text":"هذا مثال تدريب صالح وطويل بما يكفي."}\n'), [])


if __name__ == "__main__":
    unittest.main()
