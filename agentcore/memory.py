# Episodic + vector memory. Past tasks are embedded and recalled by
# semantic similarity when a new goal arrives.

from __future__ import annotations
import json, sqlite3, threading, time                 # Storage and locking.
import numpy as np                                    # Vector math.


class Memory:
    def __init__(self, db_path: str, embed_model: str = "all-MiniLM-L6-v2"):
        # Thread lock: SQLite is not thread-safe by default, and the
        # embedder runs on a background thread.
        self._lock = threading.Lock()

        # Single connection for the process lifetime.
        self.conn = sqlite3.connect(db_path, check_same_thread=False)

        # WAL mode for better concurrent read performance.
        self.conn.execute("PRAGMA journal_mode=WAL")

        # Episodic table: one row per completed task.
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS episodic (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal TEXT, summary TEXT, payload TEXT, ts REAL
            )""")

        # Vector table: one row per episodic row, holding the embedding.
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS vectors (
                ref INTEGER PRIMARY KEY, vec BLOB
            )""")

        # Index on the ref column to speed tail scans.
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_vec_ref ON vectors(ref DESC)")
        self.conn.commit()

        # Load the sentence embedding model. First run downloads ~90 MB.
        from sentence_transformers import SentenceTransformer
        self._embed = SentenceTransformer(embed_model)

    def _vec(self, text: str) -> bytes:
        # Embed one string and return the raw float32 bytes for storage.
        v = self._embed.encode([text], normalize_embeddings=True)[0].astype("float32")
        return v.tobytes()

    def commit(self, task):
        # Serialize every step to JSON for later inspection.
        payload = json.dumps([{
            "thought": s.thought, "tool": s.tool, "args": s.args,
            "result": str(s.result)[:4000] if s.result is not None else None,
            "error": s.error,
        } for s in task.steps])

        # A one-line summary is what gets embedded.
        summary = self._summarize(task)

        with self._lock:
            # Insert episodic row, get its ID.
            cur = self.conn.execute(
                "INSERT INTO episodic (goal, summary, payload, ts) VALUES (?,?,?,?)",
                (task.goal, summary, payload, time.time()),
            )

            # Insert the embedding referencing that row.
            self.conn.execute("INSERT INTO vectors (ref, vec) VALUES (?,?)",
                              (cur.lastrowid, self._vec(summary)))
            self.conn.commit()

    def recall(self, query: str, k: int = 8, prefilter: int = 2000):
        # Embed the query once.
        qv = np.frombuffer(self._vec(query), dtype="float32")

        with self._lock:
            # Take the most recent prefilter vectors. This bounds the
            # scan to a fixed cost regardless of total row count.
            rows = self.conn.execute(
                "SELECT ref, vec FROM vectors ORDER BY ref DESC LIMIT ?",
                (prefilter,),
            ).fetchall()
            if not rows:
                return []

            # Stack all vectors into a matrix and dot with the query in
            # one numpy call. Much faster than a Python loop.
            arr = np.stack([np.frombuffer(b, dtype="float32") for _, b in rows])
            sims = arr @ qv

            # Top-k indices by similarity.
            idx = np.argsort(-sims)[:k]

            # Fetch the episodic rows for those indices.
            out = []
            for i in idx:
                ref = rows[int(i)][0]
                g, s, ts = self.conn.execute(
                    "SELECT goal, summary, ts FROM episodic WHERE id=?", (ref,)
                ).fetchone()
                out.append({
                    "score": float(sims[int(i)]),
                    "goal": g, "summary": s, "ts": ts,
                })
        return out

    @staticmethod
    def _summarize(task) -> str:
        # Compact summary used for embedding: goal + which tools ran.
        tools = [s.tool for s in task.steps if s.tool]
        return f"GOAL: {task.goal} | TOOLS: {','.join(tools)} | STEPS: {len(task.steps)}"
