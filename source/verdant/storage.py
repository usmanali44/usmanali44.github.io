import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("VERDANT_DATA_DIR", ROOT / "data"))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / "store.sqlite3"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connection():
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY, customer TEXT, product TEXT, paid INTEGER,
            status TEXT, promised TEXT, stock INTEGER, version INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS memory (
            customer TEXT, name TEXT, value TEXT, updated TEXT,
            PRIMARY KEY(customer, name));
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY, customer TEXT, order_id TEXT, action TEXT,
            reason TEXT, source TEXT, order_version INTEGER, status TEXT,
            created TEXT, reviewed TEXT);
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, session TEXT, customer TEXT, kind TEXT,
            payload TEXT, created TEXT);
        """)
        db.executemany("INSERT OR IGNORE INTO orders VALUES (?,?,?,?,?,?,?,1)", [
            ("VD-1001", "C001", "Sage everyday tote", 4200, "delayed", "2026-11-03", 8),
            ("VD-1002", "C001", "Forest travel bag", 6800, "delivered", "2026-11-01", 3),
            ("VD-1003", "C002", "Olive mini backpack", 3500, "lost", "2026-11-02", 0),
        ])


def rows(table):
    if table not in {"orders", "cases", "events", "memory"}:
        raise ValueError("Unknown table")
    with connection() as db:
        return [dict(r) for r in db.execute(f"SELECT * FROM {table}")]


def get_order(customer, order_id):
    with connection() as db:
        row = db.execute("SELECT * FROM orders WHERE id=? AND customer=?",
                         (order_id.upper().strip(), customer)).fetchone()
    return dict(row) if row else {"error": "Order not found for the selected customer."}


def memories(customer):
    with connection() as db:
        return [dict(r) for r in db.execute("SELECT name,value,updated FROM memory WHERE customer=?", (customer,))]


def save_memory(customer, name, value):
    if name not in {"complaint_summary", "resolution_preference", "communication_preference"}:
        return {"error": "Only complaint summary and preferences may be saved."}
    if not value.strip() or len(value) > 1200:
        return {"error": "Memory must contain 1 to 1200 characters."}
    with connection() as db:
        db.execute("INSERT INTO memory VALUES (?,?,?,?) ON CONFLICT(customer,name) DO UPDATE SET value=excluded.value,updated=excluded.updated",
                   (customer, name, value, now()))
    return {"saved": name}


def log(session, customer, kind, payload):
    with connection() as db:
        db.execute("INSERT INTO events(session,customer,kind,payload,created) VALUES (?,?,?,?,?)",
                   (session, customer, kind, json.dumps(payload, ensure_ascii=False), now()))


def change_status(order_id, status):
    if status not in {"delayed", "lost", "delivered"}:
        raise ValueError("Invalid courier status")
    with connection() as db:
        db.execute("UPDATE orders SET status=?,version=version+1 WHERE id=? AND status<>?", (status, order_id, status))
        db.execute("UPDATE cases SET status='stale' WHERE order_id=? AND status='pending' AND order_version<>(SELECT version FROM orders WHERE id=?)", (order_id, order_id))


def propose(customer, order_id, action, reason, source):
    allowed = {"investigation", "staff_review", "refund", "replacement"}
    if action not in allowed:
        return {"error": "Unknown resolution action"}
    order = get_order(customer, order_id)
    if "error" in order:
        return order
    if action in {"refund", "replacement"} and order["status"] != "lost":
        return {"error": "This automated proposal route requires courier-confirmed loss. Use staff_review for returns or damage."}
    if action == "replacement" and order["stock"] < 1:
        return {"error": "No replacement stock. Discuss refund or staff review."}
    if action == "investigation" and order["status"] != "delayed":
        return {"error": "Investigation plan is for delayed orders. Recheck current status."}
    if source not in {"SHIP-01", "RETURN-01", "REFUND-01", "EXCHANGE-01", "CASE-01"}:
        return {"error": "Supply a valid policy identifier."}
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT version FROM orders WHERE id=?", (order["id"],)).fetchone()
        if current["version"] != order["version"]:
            return {"error": "Order changed. Retrieve it again before proposing."}
        old = db.execute("SELECT id FROM cases WHERE customer=? AND order_id=? AND action=? AND order_version=? AND status='pending'", (customer, order["id"], action, order["version"])).fetchone()
        if old:
            return {"case_id": old["id"], "status": "pending", "note": "Existing proposal reused."}
        cursor = db.execute("INSERT INTO cases(customer,order_id,action,reason,source,order_version,status,created) VALUES (?,?,?,?,?,?,'pending',?)",
                            (customer, order["id"], action, reason[:2000], source, order["version"], now()))
    return {"case_id": cursor.lastrowid, "status": "pending", "action": action, "note": "Staff approval required. No payment or shipment executed."}


def review(case_id, decision):
    if decision not in {"approved", "rejected"}:
        raise ValueError("Invalid review")
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        case = db.execute("SELECT c.*,o.version FROM cases c JOIN orders o ON c.order_id=o.id WHERE c.id=?", (case_id,)).fetchone()
        if not case or case["status"] != "pending":
            return "This proposal is no longer pending."
        if case["order_version"] != case["version"]:
            db.execute("UPDATE cases SET status='stale' WHERE id=?", (case_id,))
            return "Order changed. Ask the agent for a fresh recommendation."
        db.execute("UPDATE cases SET status=?,reviewed=? WHERE id=?", (decision, now(), case_id))
    return f"Proposal {decision}. This records a review decision only."
