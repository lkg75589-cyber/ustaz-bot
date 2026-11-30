"""Teacher-reviewed knowledge queue, isolated from student chat history."""
from __future__ import annotations
import json, sqlite3, time
from pathlib import Path

class ReviewQueue:
    def __init__(self,path):
        self.path=str(path); Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with self._connect() as con:
            con.execute("CREATE TABLE IF NOT EXISTS review_items (id TEXT PRIMARY KEY,payload TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',created_at INTEGER NOT NULL,reviewed_at INTEGER,reviewer TEXT,decision_note TEXT)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_review_status ON review_items(status,created_at)")
    def _connect(self):
        con=sqlite3.connect(self.path,timeout=5); con.row_factory=sqlite3.Row; return con
    def submit(self,item_id,payload):
        required=("subject","question","proposed_answer","source_title","edition","page","evidence")
        if not item_id.strip() or any(k not in payload or payload[k] in (None,"",[]) for k in required): raise ValueError("review item requires question, answer, evidence, and page-level source provenance")
        if payload.get("student_id") or payload.get("telegram_id") or payload.get("chat_history"): raise ValueError("student identifiers and raw chat history are forbidden in the review queue")
        with self._connect() as con: con.execute("INSERT INTO review_items(id,payload,status,created_at) VALUES(?,?,'pending',?)",(item_id,json.dumps(payload,ensure_ascii=False),int(time.time())))
    def list_pending(self,limit=100):
        with self._connect() as con: rows=con.execute("SELECT id,payload,created_at FROM review_items WHERE status='pending' ORDER BY created_at LIMIT ?",(max(1,min(int(limit),500)),)).fetchall()
        return [{"id":r["id"],"payload":json.loads(r["payload"]),"created_at":r["created_at"]} for r in rows]
    def decide(self,item_id,*,approve,reviewer,note=""):
        if not reviewer.strip(): raise ValueError("reviewer is required")
        with self._connect() as con:
            cur=con.execute("UPDATE review_items SET status=?,reviewed_at=?,reviewer=?,decision_note=? WHERE id=? AND status='pending'",("approved" if approve else "rejected",int(time.time()),reviewer.strip()[:120],note[:1000],item_id))
            if cur.rowcount!=1: raise KeyError("pending review item not found")
    def approved(self,limit=500):
        with self._connect() as con: rows=con.execute("SELECT id,payload,reviewer,reviewed_at FROM review_items WHERE status='approved' ORDER BY reviewed_at DESC LIMIT ?",(max(1,min(int(limit),1000)),)).fetchall()
        return [{"id":r["id"],"payload":json.loads(r["payload"]),"reviewer":r["reviewer"],"reviewed_at":r["reviewed_at"]} for r in rows]
