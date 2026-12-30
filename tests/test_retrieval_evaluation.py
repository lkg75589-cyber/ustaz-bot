import unittest

from tools.evaluate_retrieval import evaluate, validate_cases


def case(case_id, subject="physics", page=62, split="test"):
    return {
        "id": case_id,
        "split": split,
        "subject": subject,
        "grade": "sixth",
        "track": "scientific",
        "question": "سؤال تجريبي منزوع الهوية",
        "source": {"title": "كتاب الفيزياء", "edition": "2026-2027", "page": page},
        "review": {"reviewer": "teacher", "reviewed_on": "2026-12-19"},
    }


class RetrievalEvaluationTests(unittest.TestCase):
    def test_calculates_recall_at_1_recall_at_5_and_mrr(self):
        cases = [case("q1"), case("q2", page=45)]
        predictions = [
            {
                "case_id": "q1",
                "hits": [
                    {"title": "كتاب آخر", "edition": "2026-2027", "page": 62},
                    {"title": "كتاب الفيزياء", "edition": "2026-2027", "page": 62},
                ],
            },
            {
                "case_id": "q2",
                "hits": [
                    {"title": "كتاب الفيزياء", "edition": "2026-2027", "page": 40},
                    {"title": "كتاب الفيزياء", "edition": "2026-2027", "page": 45},
                ],
            },
        ]
        report = evaluate(cases, predictions)
        self.assertEqual(report["recall_at_1"], 0.0)
        self.assertEqual(report["recall_at_5"], 1.0)
        self.assertEqual(report["mrr"], 0.5)
        self.assertEqual(report["per_subject"]["physics"]["recall_at_5"], 1.0)

    def test_missing_predictions_are_counted_as_misses(self):
        report = evaluate([case("q1"), case("q2")], [
            {"case_id": "q1", "hits": [{"title": "كتاب الفيزياء", "edition": "2026-2027", "page": 62}]}
        ])
        self.assertEqual(report["missing_case_ids"], ["q2"])
        self.assertEqual(report["recall_at_1"], 0.5)
        self.assertEqual(report["mrr"], 0.5)

    def test_arabic_letter_and_page_digit_variants_normalize(self):
        report = evaluate([case("q1", page="ص ٦٢")], [
            {"case_id": "q1", "hits": [{"title": "كتاب الفيزياء", "edition": "2026-2027", "page": "62"}]}
        ])
        self.assertEqual(report["recall_at_1"], 1.0)

    def test_live_search_result_year_matches_reviewed_edition_range(self):
        report = evaluate([case("q1", page=62)], [
            {"case_id": "q1", "hits": [
                {"title": "كتاب الفيزياء", "year": 2027, "page": 62}
            ]}
        ])
        self.assertEqual(report["recall_at_1"], 1.0)
        self.assertEqual(report["mrr"], 1.0)

    def test_edition_year_range_uses_last_year(self):
        from tools.evaluate_retrieval import normalize_edition
        self.assertEqual(normalize_edition("2026-2027"), "year:2027")
        self.assertEqual(normalize_edition(2027), "year:2027")

    def test_live_search_result_wrong_year_does_not_match_edition(self):
        report = evaluate([case("q1", page=62)], [
            {"case_id": "q1", "hits": [
                {"title": "كتاب الفيزياء", "year": 2024, "page": 62}
            ]}
        ])
        self.assertEqual(report["recall_at_5"], 0.0)
        self.assertEqual(report["mrr"], 0.0)

    def test_page_must_match_even_when_title_and_edition_match(self):
        report = evaluate([case("q1", page=62)], [
            {"case_id": "q1", "hits": [{"title": "كتاب الفيزياء", "edition": "2026-2027", "page": 63}]}
        ])
        self.assertEqual(report["recall_at_5"], 0.0)
        self.assertEqual(report["mrr"], 0.0)

    def test_duplicate_case_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate case id"):
            validate_cases([case("q1"), case("q1")])

    def test_unknown_prediction_case_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown prediction"):
            evaluate([case("q1")], [{"case_id": "other", "hits": []}])

    def test_defaults_to_held_out_test_split(self):
        cases = [case("train-case", split="train"), case("test-case", split="test")]
        report = evaluate(cases, [
            {"case_id": "test-case", "hits": [
                {"title": "كتاب الفيزياء", "edition": "2026-2027", "page": 62}
            ]}
        ])
        self.assertEqual(report["cases"], 1)
        self.assertEqual(report["recall_at_1"], 1.0)

    def test_bad_k_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 20"):
            evaluate([case("q1")], [], k=0)


if __name__ == "__main__":
    unittest.main()
