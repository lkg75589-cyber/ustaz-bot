import json,tempfile,unittest
from pathlib import Path
from educational_ai.pipeline import run_parallel_pipeline,summarize_events
from educational_ai.review_queue import ReviewQueue
from educational_ai.monitor import render_html,telegram_summary
from educational_ai import providers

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
 def test_pipeline_returns_at_deadline_without_waiting_for_slow_provider(self):
  import time
  started=time.monotonic()
  result=run_parallel_pipeline("سؤال",stages={},providers=[("slow",lambda q:(time.sleep(0.3) or "جواب"))],timeout=0.03)
  self.assertLess(time.monotonic()-started,0.15)
  self.assertEqual(result.models[0].status,"timeout")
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
 def test_monitor_skips_valid_non_object_and_malformed_event_lines(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/"events.jsonl"
   path.write_text(
    "[]\\nnull\\nnot-json\\n"
    + json.dumps({"decision":"candidate_for_review","stage_status":{"retrieval":"ok"},"provider_status":{"model":"ok"}})+"\\n"
    + json.dumps({"stage_status":["bad"],"provider_status":{"broken":{"nested":True}}})+"\\n",
    encoding="utf-8",
   )
   summary=summarize_events(path)
   self.assertEqual(summary["totals"]["requests"],2)
   self.assertEqual(summary["totals"]["candidate_for_review"],1)
   self.assertEqual(summary["stages"],{"retrieval":{"ok":1}})
   self.assertEqual(summary["providers"],{"model":{"ok":1}})

 def test_review_queue_rejects_nested_private_fields_and_invalid_payload_types(self):
  with tempfile.TemporaryDirectory() as tmp:
   queue=ReviewQueue(Path(tmp)/"review.sqlite")
   item={"subject":"math","question":"س","proposed_answer":"ج","source_title":"كتاب","edition":"2027","page":1,"evidence":"دليل"}
   with self.assertRaises(ValueError): queue.submit("nested",dict(item,metadata={"user-id":"123"}))
   with self.assertRaises(ValueError): queue.submit("personal",dict(item,reviewer={"full_name":"طالب"}))
   with self.assertRaises(ValueError): queue.submit("invalid",None)
   with self.assertRaises(ValueError): queue.submit(None,item)
   queue.submit("safe",item)
   with self.assertRaises(ValueError): queue.decide("safe",approve="yes",reviewer="teacher")


class LocalModelProviderTests(unittest.TestCase):
 def test_ollama_adapter_uses_local_chat_endpoint_without_key(self):
  from unittest.mock import patch
  with patch.object(providers,"_post",return_value={"message":{"content":"مرحبا"}}) as post:
   call=providers.ollama_provider("qwen2.5:3b")
   self.assertEqual(call("سؤال"),"مرحبا")
   args=post.call_args.args
   self.assertEqual(args[0],"http://127.0.0.1:11434/api/chat")
   self.assertNotIn("Authorization",args[1])
 def test_llama_cpp_adapter_uses_openai_compatible_local_endpoint_without_key(self):
  from unittest.mock import patch
  with patch.object(providers,"_post",return_value={"choices":[{"message":{"content":"جواب"}}]}) as post:
   call=providers.llama_cpp_provider("local-model","http://127.0.0.1:8080")
   self.assertEqual(call("سؤال"),"جواب")
   self.assertEqual(post.call_args.args[0],"http://127.0.0.1:8080/v1/chat/completions")
   self.assertNotIn("Authorization",post.call_args.args[1])
 def test_local_provider_list_supports_multiple_models(self):
  from unittest.mock import patch
  env={"OLLAMA_MODELS":"qwen2.5:3b,llama3.2:3b","LLAMA_CPP_MODELS":"math-model","OLLAMA_BASE_URL":"http://127.0.0.1:11434","LLAMA_CPP_BASE_URL":"http://127.0.0.1:8080"}
  with patch.dict("os.environ",env,clear=True):
   found=providers.local_providers()
  self.assertEqual([name for name,_ in found],["ollama:qwen2.5:3b","ollama:llama3.2:3b","llama.cpp:math-model"])
 def test_configured_provider_discovery_includes_local_models_without_keys(self):
  from unittest.mock import patch
  env={"OLLAMA_MODELS":"qwen2.5:3b","LLAMA_CPP_MODELS":"","OPENAI_API_KEY":"","ANTHROPIC_API_KEY":"","GEMINI_API_KEY":""}
  with patch.dict("os.environ",env,clear=True):
   found=providers.configured_providers()
  self.assertEqual([name for name,_ in found],["ollama:qwen2.5:3b"])
 def test_local_endpoint_rejects_embedded_credentials_and_invalid_scheme(self):
  with self.assertRaises(ValueError): providers.ollama_provider("model","file:///etc/passwd")
  with self.assertRaises(ValueError): providers.llama_cpp_provider("model","http://user:pass@localhost:8080")
  with self.assertRaises(ValueError): providers.ollama_provider("model","http://203.0.113.10:11434")

if __name__=="__main__": unittest.main()
