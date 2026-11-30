import json,tempfile,unittest
from pathlib import Path
from educational_ai.pipeline import run_parallel_pipeline,summarize_events
from educational_ai.review_queue import ReviewQueue
from educational_ai.monitor import render_html,telegram_summary

class EducationalAIPipelineTests(unittest.TestCase):
 def test_parallel_agreement_is_only_review_candidate(self):
  with tempfile.TemporaryDirectory() as tmp:
   audit=Path(tmp)/"events.jsonl"; result=run_parallel_pipeline("سؤال تجريبي",stages={"intent":lambda:{"subject":"math"},"source":lambda:[1]},providers=[("a",lambda q:"حل صحيح"),("b",lambda q:"حل صحيح")],audit_path=audit)
   self.assertEqual(result.decision,"candidate_for_review"); self.assertEqual({x.name for x in result.stages},{"intent","source"})
   row=json.loads(audit.read_text(encoding="utf-8")); self.assertNotIn("سؤال تجريبي",json.dumps(row,ensure_ascii=False)); self.assertIn("question_sha256",row)
 def test_disagreement_never_auto_approves(self):
  result=run_parallel_pipeline("سؤال",stages={},providers=[("a",lambda q:"جواب أ"),("b",lambda q:"جواب ب")]); self.assertEqual(result.decision,"conflict_review"); self.assertEqual(result.answer,"")
 def test_missing_provider_requires_review(self):
  self.assertEqual(run_parallel_pipeline("سؤال",stages={"retrieval":lambda:[]},providers=[]).decision,"review_required")
 def test_worker_limit_is_bounded(self):
  with self.assertRaises(ValueError): run_parallel_pipeline("سؤال",stages={},max_workers=99)
 def test_review_queue_requires_provenance_and_excludes_student_data(self):
  with tempfile.TemporaryDirectory() as tmp:
   queue=ReviewQueue(Path(tmp)/"review.sqlite")
   with self.assertRaises(ValueError): queue.submit("x",{"subject":"math"})
   item={"subject":"math","question":"س","proposed_answer":"ج","source_title":"كتاب","edition":"2027","page":12,"evidence":"نص"}
   with self.assertRaises(ValueError): queue.submit("x",dict(item,telegram_id="123"))
   queue.submit("x",item); self.assertEqual(len(queue.list_pending()),1); queue.decide("x",approve=True,reviewer="teacher"); self.assertEqual(len(queue.approved()),1)
 def test_web_and_telegram_summaries(self):
  summary={"totals":{"requests":3,"candidate_for_review":1,"conflict_review":1,"review_required":1},"stages":{},"providers":{}}
  self.assertIn("مراقبة مسارات",render_html(summary)); self.assertIn("الطلبات المسجلة: 3",telegram_summary(summary))
if __name__=="__main__": unittest.main()
