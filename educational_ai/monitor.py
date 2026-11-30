"""Read-only web and Telegram-friendly monitoring summaries."""
from __future__ import annotations
import argparse,html,json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from .pipeline import summarize_events

def render_html(summary):
    data=html.escape(json.dumps(summary,ensure_ascii=False,indent=2))
    return "<!doctype html><html lang='ar' dir='rtl'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>مراقبة الأستاذ الذكي</title><style>body{font:16px Tahoma,Arial;background:#f5f7fa;color:#17212b;margin:0;padding:24px}main{max-width:900px;margin:auto;background:white;padding:24px;border-radius:14px}pre{white-space:pre-wrap;direction:ltr;text-align:left;background:#f1f4f8;padding:16px;border-radius:8px;overflow:auto}</style><main><h1>مراقبة مسارات الذكاء التعليمي</h1><p>بيانات تشغيل مجمعة فقط؛ لا تعرض الأسئلة أو إجابات الطلاب.</p><pre>"+data+"</pre></main></html>"
def telegram_summary(summary):
    totals=summary.get("totals",{}); lines=["📊 مراقبة الأستاذ الذكي",f"الطلبات المسجلة: {totals.get('requests',0)}",f"مرشحة للمراجعة: {totals.get('candidate_for_review',0)}",f"تعارض نماذج: {totals.get('conflict_review',0)}",f"تحتاج مراجعة: {totals.get('review_required',0)}","حالة المسارات والنماذج:"]
    for label,key in (("مسار","stages"),("نموذج","providers")):
        for name,counts in sorted(summary.get(key,{}).items()): lines.append(f"{label} {name}: "+", ".join(f"{s}={n}" for s,n in sorted(counts.items())))
    return "\\n".join(lines)
def serve(events,host="127.0.0.1",port=8765,token=""):
    if host not in {"127.0.0.1","::1","localhost"} and len(token)<24: raise ValueError("remote monitoring requires a token of at least 24 characters")
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in {"/","/health"}: self.send_error(404); return
            if token and self.headers.get("Authorization")!="Bearer "+token: self.send_error(401); return
            body=render_html(summarize_events(events)).encode("utf-8"); self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
        def log_message(self,*args): return
    ThreadingHTTPServer((host,int(port)),Handler).serve_forever()
def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("--events",default="data/educational_ai_events.jsonl"); parser.add_argument("--host",default="127.0.0.1"); parser.add_argument("--port",type=int,default=8765); parser.add_argument("--token",default=""); parser.add_argument("--telegram",action="store_true"); args=parser.parse_args(argv)
    summary=summarize_events(args.events); print(telegram_summary(summary) if args.telegram else json.dumps(summary,ensure_ascii=False,indent=2))
    if args.host!="127.0.0.1" or args.token: serve(args.events,args.host,args.port,args.token)
    return 0
if __name__=="__main__": raise SystemExit(main())
