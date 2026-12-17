import ast
import math
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {
        "_is_capacitor_charging_question",
        "_capacitor_charge_query_variants",
        "_capacitor_charge_relevance",
        "_rank_capacitor_charging_hits",
        "_relevant_hits",
    }
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]

    def ar_norm(value):
        return (
            str(value or "").lower()
            .replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
            .replace("ة", "ه").replace("ى", "ي")
        )

    namespace = {"ar_norm": ar_norm, "math": math}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class CapacitorTextbookRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_helpers()

    def test_detects_charging_but_not_discharging_or_other_subjects(self):
        detect = self.helpers["_is_capacitor_charging_question"]
        self.assertTrue(detect("كيفية شحن المتسعة", "physics"))
        self.assertTrue(detect("كيف تشحن المتسعة ببطارية", "physics"))
        self.assertFalse(detect("كيفية تفريغ المتسعة", "physics"))
        self.assertFalse(detect("كيفية شحن المتسعة", "chemistry"))
        self.assertFalse(detect("كيفية شحن البطارية", "physics"))

    def test_search_variants_include_plates_battery_and_voltage(self):
        variants = self.helpers["_capacitor_charge_query_variants"]("كيفية شحن المتسعة")
        # The expanded retrieval now tries seven phrasings, not the original three.
        self.assertEqual(len(variants), 7)
        combined = " ".join(variants)
        for term in ("صفيحتيها", "بطارية", "مصدر", "جهد", "تراكم"):
            self.assertIn(term, combined)

    def test_retrieval_rejects_discharge_and_antenna_passages(self):
        rank = self.helpers["_rank_capacitor_charging_hits"]
        hits = [
            {
                "page": 31,
                "raw": (
                    "يتم شحن المتسعة بربط صفيحتيها ببطارية أو مصدر فولتية، "
                    "فتتراكم الشحنة على الصفيحتين ويصبح فرق الجهد مساوياً لجهد المصدر."
                ),
                "cov": 4,
                "qn": 8,
            },
            {
                "page": 32,
                "raw": (
                    "تتم عملية تفريغ المتسعة من شحنتها، أي تتعادل شحنة صفيحتيها "
                    "عند ربط الصفيحتين بسلك موصل."
                ),
                "cov": 2,
                "qn": 3,
            },
            {
                "page": 137,
                "raw": (
                    "متسعة متغيرة السعة في الهوائي، ويتكون الهوائي من سلكين "
                    "يربطان إلى مصدر فولطية وتظهر شحنتان متساويتان بالمقدار."
                ),
                "cov": 2,
                "qn": 3,
            },
            {
                "page": 37,
                "raw": (
                    "أسئلة الفصل الأول: متسعة ذات الصفيحتين المتوازيتين، مشحونة "
                    "ومفصولة عن البطارية، أدخلت مادة عازلة ثابت عزلها."
                ),
                "cov": 6,
                "qn": 8,
            },
        ]
        ranked = rank(hits)
        self.assertEqual([hit["page"] for hit in ranked], [31])
        self.assertNotIn(37, [hit["page"] for hit in ranked])
        self.assertEqual(ranked[0]["topic_key"], "capacitor_charging")
        self.assertGreaterEqual(ranked[0]["topic_score"], 4)

    def test_real_physics_2027_page_31_ocr_passage_is_retrieved_as_charging_evidence(self):
        # Verbatim OCR excerpt from the supplied Physics PDF, physical PDF page 31.
        # Keep the OCR imperfections: the production index stores this extracted text.
        passage = {
            "title": "أولاً: كيفية شحن المتسعة",
            "page": 31,
            "raw": (
                "بعد اكتمال عدلية شحن المتسعة يتساوى جهد كل صفيحة مع قطب البطارية "
                "المتصل بها. فرق الجهد بين صفيحتي المتسعة يساوي فرق الجهد بين قطبي "
                "البطارية، وفي هذه الحالة لا يتوافر فرق الجهد على طرفي المقاومة "
                "في الدائرة مما يجعل التيار في الدائرة يساوي صفراً."
            ),
            "cov": 4,
            "qn": 8,
        }
        ranked = self.helpers["_rank_capacitor_charging_hits"]([passage])
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0]["page"], 31)
        self.assertEqual(ranked[0]["topic_key"], "capacitor_charging")

    def test_accepts_plate_connection_to_battery_without_charging_verb(self):
        passage = {
            "title": "المتسعة ذات الصفيحتين",
            "raw": (
                "عند ربط صفيحتي المكثف بقطبي البطارية تنتقل الإلكترونات، "
                "وتتجمع الشحنات على الصفيحتين وينشأ فرق جهد بينهما."
            ),
        }
        ranked = self.helpers["_rank_capacitor_charging_hits"]([passage])
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0]["topic_key"], "capacitor_charging")

    def test_semantically_validated_hit_survives_expanded_query_coverage_threshold(self):
        relevant = self.helpers["_relevant_hits"]
        good = {
            "page": 31, "cov": 3, "qn": 8,
            "topic_key": "capacitor_charging", "topic_score": 6,
        }
        weak = {"page": 32, "cov": 3, "qn": 8}
        self.assertEqual(relevant([good, weak]), [good])


if __name__ == "__main__":
    unittest.main()
