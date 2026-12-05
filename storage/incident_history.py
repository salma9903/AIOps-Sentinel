"""Historique des incidents (SQLite)."""
import json
import sqlite3
from datetime import datetime

from config import DB_FILE

STATUSES = ["open", "acknowledged", "resolved"]


class IncidentStore:
    def __init__(self, path=DB_FILE):
        self.path = str(path)
        with self._conn() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device TEXT, start_time TEXT, end_time TEXT, n_points INTEGER,
                min_score REAL, abnormal_metrics TEXT, peak TEXT,
                analysis TEXT, status TEXT DEFAULT 'open', created_at TEXT,
                UNIQUE(device, start_time))""")

    def _conn(self):
        return sqlite3.connect(self.path)

    def add(self, inc, analysis=""):
        """Ajoute un incident (ignoré s'il existe déjà). Renvoie True si ajouté."""
        with self._conn() as c:
            cur = c.execute(
                """INSERT OR IGNORE INTO incidents (device, start_time, end_time, n_points,
                   min_score, abnormal_metrics, peak, analysis, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (inc["device"], str(inc["start_time"]), str(inc["end_time"]), inc["n_points"],
                 inc["min_score"], json.dumps(inc["abnormal_metrics"]), json.dumps(inc["peak"]),
                 analysis, datetime.now().isoformat(timespec="seconds")))
            return cur.rowcount == 1

    def all(self):
        with self._conn() as c:
            c.row_factory = sqlite3.Row
            rows = c.execute("SELECT * FROM incidents ORDER BY start_time DESC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["abnormal_metrics"] = json.loads(d["abnormal_metrics"])
            d["peak"] = json.loads(d["peak"])
            out.append(d)
        return out

    def update(self, incident_id, **fields):
        allowed = {k: v for k, v in fields.items() if k in ("status", "analysis")}
        if not allowed:
            return
        sets = ", ".join(f"{k}=?" for k in allowed)
        with self._conn() as c:
            c.execute(f"UPDATE incidents SET {sets} WHERE id=?", (*allowed.values(), incident_id))

    def clear(self):
        with self._conn() as c:
            c.execute("DELETE FROM incidents")
