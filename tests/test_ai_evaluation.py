import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "evaluate_educational_ai.py"
SPEC = importlib.util.spec_from_file_location("evaluate_educational_ai", MODULE_PATH)
EVALUATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVALUATOR)


def case(case_id="case-1", split="test"):
    return {
        "id": case_id, "split": split, "subject": "math", "grade": "sixth",
        "track": "scientific", "question": "Explain the concept",
        "expected_points": ["العدد المركب", "الوحدة التخيلية"],
        "acceptable_phrases": [], "expected_abstention": False,
        "source": {"type": "student_textbook", "title": "Book", "edition": "2026-2027", "page": 12},
        "review": {"reviewer": "teacher", "reviewed_on": "2026-11-30"},
    }


class EducationalAIEvaluationTests(unittest.TestCase):
    def test_valid_case_requires_traceable_provenance(self):
        EVALUATOR.validate_cases([case()])

    def test_duplicate_case_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            EVALUATOR.validate_cases([case(), case()])

    def test_missing_source_page_is_rejected(self):
        item = case()
        del item["source"]["page"]
        with self.assertRaisesRegex(ValueError, "source page"):
            EVALUATOR.validate_cases([item])

    def test_invalid_split_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "split"):
            EVALUATOR.validate_cases([case(split="dev")])

    def test_evaluation_reports_phrase_abstention_and_citation_metrics(self):
        item = case()
        pred = {
            "case_id": "case-1",
            "answer": "العدد المركب يتضمن الوحدة التخيلية.",
            "abstained": False,
            "citations": [{"title": "Book", "edition": "2026-2027", "page": 12}],
        }
        result = EVALUATOR.evaluate([item], [pred])
        self.assertEqual(result["required_phrase_coverage"], 1.0)
        self.assertEqual(result["abstention_agreement"], 1.0)
        self.assertEqual(result["exact_source_page_citation_rate"], 1.0)

    def test_missing_prediction_is_reported_not_silently_ignored(self):
        result = EVALUATOR.evaluate([case()], [])
        self.assertEqual(result["missing_case_ids"], ["case-1"])
        self.assertEqual(result["evaluated"], 0)

    def test_non_object_cases_and_invalid_field_types_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "object"):
            EVALUATOR.validate_cases([None])
        item = case()
        item["split"] = []
        with self.assertRaisesRegex(ValueError, "split"):
            EVALUATOR.validate_cases([item])
        item = case()
        item["expected_abstention"] = "false"
        with self.assertRaisesRegex(ValueError, "boolean"):
            EVALUATOR.validate_cases([item])
        item = case()
        item["source"]["page"] = None
        with self.assertRaisesRegex(ValueError, "page"):
            EVALUATOR.validate_cases([item])
        item = case()
        item["review"]["reviewed_on"] = "not-a-date"
        with self.assertRaisesRegex(ValueError, "ISO date"):
            EVALUATOR.validate_cases([item])

    def test_prediction_schema_rejects_string_booleans_and_non_object_citations(self):
        item = case()
        with self.assertRaisesRegex(ValueError, "object"):
            EVALUATOR.evaluate([item], [None])
        with self.assertRaisesRegex(ValueError, "boolean"):
            EVALUATOR.evaluate([item], [{
                "case_id": "case-1", "answer": "جواب", "abstained": "false", "citations": []
            }])
        with self.assertRaisesRegex(ValueError, "citations"):
            EVALUATOR.evaluate([item], [{
                "case_id": "case-1", "answer": "جواب", "abstained": False, "citations": [None]
            }])
        with self.assertRaisesRegex(ValueError, "answer"):
            EVALUATOR.evaluate([item], [{
                "case_id": "case-1", "answer": [], "abstained": False, "citations": []
            }])

    def test_unknown_prediction_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown"):
            EVALUATOR.evaluate([case()], [{"case_id": "not-a-case"}])


if __name__ == "__main__":
    unittest.main()
