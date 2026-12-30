import ast
import re
import unittest
import unicodedata
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_classifier():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    names = {
        "_BIDI", "_OPT_LINE", "_EX_CUE", "_FRONT_CUE",
        "_EXAMPLE", "_SOLUTION", "ctype_of", "page_level_ctype",
    }
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            nodes.append(node)
        elif isinstance(node, ast.Assign):
            targets = {
                target.id for target in node.targets
                if isinstance(target, ast.Name)
            }
            if targets & names:
                nodes.append(node)
    namespace = {"re": re, "unicodedata": unicodedata}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["ctype_of"], namespace["page_level_ctype"]


class ChunkExerciseClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        classify, classify_page = load_classifier()
        cls.classify = staticmethod(classify)
        cls.classify_page = staticmethod(classify_page)

    def test_lettered_explanatory_points_remain_theory(self):
        page = (
            "تعد الخلية بدائية النواة أقل الخلايا تطوراً وتتميز بالآتي:\n"
            "أ. لهذه الخلية نواة بدون غشاء نووي وتدعى بمنطقة النواة.\n"
            "ب. لا يحوي سايتوبلازم الخلية عضيات غشائية.\n"
            "ج. تتمثل هذه الخلايا بالبكتيريا والطحالب الخضر المزرقة."
        )
        self.assertEqual(self.classify(page), "theory")

    def test_prokaryotic_cell_explanatory_list_is_not_mislabeled_as_exercise(self):
        page = (
            ".4-1 الخلية بدائية النواة (Prokaryotic Cell)\\n"
            "تعد الخلية بدائية النواة اقل الخلايا تطوراً وتتميز بالآتي:\\n"
            "أ. لهذه الخلية نواة بدون غشاء نووي وتدعى بمنطقة النواة.\\n"
            "ب. لا يحوي سايتوبلازم الخلية بدائية النواة عضيات غشائية كاجسام كولجي والمايتوكوندريا.\\n"
            "جـ. تتمثل الخلية بدائية النواة بالطحالب الخضر المزرقة والبكتيريا والمايكوبلازما."
        )
        self.assertEqual(self.classify(page), "theory")

    def test_definition_and_structure_passages_remain_theory(self):
        definition = (
            "جهاز كولجي (Golgi Apparatus).\n"
            "يعد جهاز كولجي جهازاً إفرازياً خلوياً، ويقع بين النواة والغشاء البلازمي."
        )
        structure = (
            "يتألف جهاز كولجي من ثلاث ردهات: الصهاريج (Cisternae)، "
            "والحويصلات (Vesicles)، والفجوات (Vacuoles)."
        )
        self.assertEqual(self.classify(definition), "theory")
        self.assertEqual(self.classify(structure), "theory")

    def test_fill_in_statements_and_column_completion_are_exercises(self):
        page_46 = (
            "السؤال الرابع:\nاكمل العبارات التالية:\n"
            "1 - يعزى التغير في شكل بعض الخلايا الى ..............................\n"
            "2 - تتحدد المكونات الرئيسية للخلية حقيقية النواة بالآتي."
        )
        page_47 = (
            "اكمل العمودين الثاني والثالث في الجدول التالي بذكر تركيب ووظيفة كل من "
            "العضيات المدرجة في العمود الاول."
        )
        self.assertEqual(self.classify(page_46), "exercise")
        self.assertEqual(self.classify(page_47), "exercise")

    def test_page_context_classifies_split_objectives_and_exercises_consistently(self):
        objectives = (
            "النواتج التعليمية\\nبعد الانتهاء من دراسة الفصل الاول نأمل من الطالب أن يكون قادراً على أن:\\n"
            ".1 يعرف الخلية ويقارن بين الخلية بدائية النواة وحقيقية النواة.\\n"
            ".16 يعدد أجزاء النواة ويعرف كل منها.\\n"
            ".17 يعدد أنواع المحاليل تبعاً لتركيزها التناضحي.\\n"
            ".18 يوضح مفهوم عبور المواد عبر الأغشية الخلوية."
        )
        split_exercise = (
            "السؤال الرابع:\\nأكمل العبارات التالية:\\n"
            "1 - يعزى التغير في شكل بعض الخلايا الى ..............................\\n"
            "2 - تتحدد المكونات الرئيسية للخلية حقيقية النواة."
        )
        self.assertEqual(self.classify_page(objectives), "front")
        self.assertEqual(self.classify_page(split_exercise), "exercise")

    def test_question_with_answer_options_is_an_exercise(self):
        page = (
            "السؤال السادس:\nاكتب داخل القوسين الحرف الذي يشير الى الجواب الصحيح:\n"
            "( ) 1- تتضح ظاهرة تعاقب الاجيال في دورة حياة:\n"
            "أ- البكتيريا. ب- البلازموديوم.\n"
            "ج- الاميبا. د- مملكة النبات."
        )
        self.assertEqual(self.classify(page), "exercise")

    def test_comparison_and_ordering_prompts_are_exercises(self):
        self.assertEqual(self.classify("3- قارن بين الشبكة البلازمية الداخلية الخشنة والملساء."), "exercise")
        self.assertEqual(self.classify("رتب العلماء حسب أسبقية اكتشافاتهم في مجال علم الخلية."), "exercise")

    def test_explanatory_text_with_multiple_numbered_subpoints_is_not_auto_exercise(self):
        page = (
            "تتصف العضية بالخصائص الآتية:\n"
            "1. تتكون من غشاء مزدوج.\n"
            "2. تحتوي على تراكيب داخلية.\n"
            "3. تسهم في أداء وظائف الخلية."
        )
        self.assertEqual(self.classify(page), "theory")

    def test_front_matter_and_worked_examples_keep_their_types(self):
        front = "النواتج التعليمية\nيعرف الطالب الخلية ويبين مكوناتها ويوضح وظائفها."
        example = "مثال 1\nالحل: نعوض بالقيم المعطاة ثم نحسب الناتج."
        self.assertEqual(self.classify(front), "front")
        self.assertEqual(self.classify(example), "example")


if __name__ == "__main__":
    unittest.main()
