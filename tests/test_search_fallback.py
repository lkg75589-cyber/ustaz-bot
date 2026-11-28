import ast
import sqlite3
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_score_builder():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_fallback_search_score_sql"
    )
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {}
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["_fallback_search_score_sql"]


class FallbackSearchRankingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.score_sql = staticmethod(load_score_builder())

    def test_empty_query_has_zero_score(self):
        expression, params = self.score_sql([])
        self.assertEqual(expression, "0")
        self.assertEqual(params, [])

    def test_one_parameter_is_generated_per_query_token(self):
        expression, params = self.score_sql(["الخلية", "الطاقة"])
        self.assertEqual(expression.count("CASE WHEN"), 2)
        self.assertEqual(params, ["%الخلية%", "%الطاقة%"])

    def test_more_matching_terms_rank_a_chunk_higher(self):
        expression, params = self.score_sql(["خلية", "طاقة"])
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE chunks(norm TEXT)")
        con.executemany(
            "INSERT INTO chunks(norm) VALUES(?)",
            [("مقدمة عن الخلية فقط",), ("الخلية وتحويل الطاقة",), ("موضوع بعيد",)],
        )
        rows = con.execute(
            f"SELECT c.norm, {expression} AS score FROM chunks AS c ORDER BY score",
            params,
        ).fetchall()
        con.close()
        self.assertEqual(rows[0][0], "الخلية وتحويل الطاقة")
        self.assertEqual(rows[-1][0], "موضوع بعيد")

    def test_parameter_order_matches_sql_placeholders(self):
        expression, params = self.score_sql(["أ", "ب", "ج"])
        self.assertEqual(expression.count("?"), len(params))


if __name__ == "__main__":
    unittest.main()
