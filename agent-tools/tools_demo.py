"""Local tool handlers. Workspace comes from the authenticated session."""
import re
import sqlite3


def connect(path=":memory:"):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge
          USING fts5(workspace UNINDEXED, source UNINDEXED, body);
        CREATE TABLE IF NOT EXISTS callbacks (
          id INTEGER PRIMARY KEY,
          workspace TEXT NOT NULL,
          request_id TEXT NOT NULL,
          lead_id TEXT NOT NULL,
          UNIQUE(workspace, request_id)
        );
    """)
    return db


def search(db, workspace, query):
    # Only literal words become FTS terms, never model-supplied operators.
    words = re.findall(r"\w+", query)[:12]
    if not words:
        return []
    terms = " AND ".join(f'"{word}"' for word in words)
    hits = db.execute("""
        SELECT source, body FROM knowledge
        WHERE workspace = ? AND body MATCH ?
        ORDER BY rank, rowid LIMIT 3
    """, (workspace, terms))
    return [{"source": source, "excerpt": body} for source, body in hits]


def request_callback(db, workspace, request_id, lead_id, *, confirmed):
    # The host supplies confirmation and stable IDs, not the language model.
    if confirmed is not True:
        return {"status": "needs_confirmation"}
    if not all(isinstance(v, str) and v.strip() for v in (workspace, request_id, lead_id)):
        raise ValueError("Missing trusted context")
    with db:
        db.execute("""
            INSERT INTO callbacks(workspace, request_id, lead_id) VALUES (?, ?, ?)
            ON CONFLICT(workspace, request_id) DO NOTHING
        """, (workspace, request_id, lead_id))
        row_id, stored_lead = db.execute("""
            SELECT id, lead_id FROM callbacks WHERE workspace = ? AND request_id = ?
        """, (workspace, request_id)).fetchone()
        if stored_lead != lead_id:
            raise ValueError("Request ID reused with a different lead")
    return {"status": "recorded", "id": row_id}


if __name__ == "__main__":
    db = connect()
    db.executemany("INSERT INTO knowledge VALUES (?, ?, ?)", [
        ("shop-a", "delivery.md", "Доставка занимает два дня."),
        ("shop-b", "terms.md", "Доставка доступна только по пятницам."),
    ])
    print(search(db, "shop-a", "доставка"))
    for _ in range(2):
        print(request_callback(db, "shop-a", "event-42", "demo-lead", confirmed=True))
    db.close()
