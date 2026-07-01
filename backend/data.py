"""
Data access layer — all reads/writes go through SQLite now (see database.py).
"""

import uuid
from datetime import datetime, timezone

from database import get_connection


def list_tenants():
    with get_connection() as conn:
        rows = conn.execute("SELECT tenant_id, display_name, brand_color, brand_emoji FROM tenants").fetchall()
        return [dict(r) for r in rows]


def get_tenant(tenant_id: str):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT tenant_id, display_name, brand_color, brand_emoji FROM tenants WHERE tenant_id = ?",
            (tenant_id.lower(),)
        ).fetchone()
        return dict(row) if row else None


def get_faqs(tenant_id: str):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, topic, question, answer FROM faqs WHERE tenant_id = ?",
            (tenant_id.lower(),)
        ).fetchall()
        return [dict(r) for r in rows]


def get_order(tenant_id: str, order_id: str):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE tenant_id = ? AND order_id = ?",
            (tenant_id.lower(), order_id.upper())
        ).fetchone()
        return dict(row) if row else None


def create_ticket(tenant_id: str, message: str, customer_name: str = "Guest"):
    ticket_id = f"TCK-{uuid.uuid4().hex[:8].upper()}"
    created_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO tickets (ticket_id, tenant_id, customer_name, message, created_at, status) VALUES (?, ?, ?, ?, ?, 'Open')",
            (ticket_id, tenant_id.lower(), customer_name, message, created_at)
        )
        conn.commit()
    return {"ticket_id": ticket_id, "tenant_id": tenant_id, "customer_name": customer_name,
            "message": message, "created_at": created_at, "status": "Open"}


def get_tickets(tenant_id: str):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tickets WHERE tenant_id = ? ORDER BY created_at DESC",
            (tenant_id.lower(),)
        ).fetchall()
        return [dict(r) for r in rows]


def resolve_ticket(tenant_id: str, ticket_id: str):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE tickets SET status = 'Resolved' WHERE tenant_id = ? AND ticket_id = ?",
            (tenant_id.lower(), ticket_id)
        )
        conn.commit()
        return cur.rowcount > 0


def log_message(tenant_id: str, session_id: str, role: str, content: str,
                 matched_topic: str = None, escalated: bool = False):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO conversations (tenant_id, session_id, role, content, timestamp, matched_topic, escalated)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (tenant_id.lower(), session_id, role, content,
             datetime.now(timezone.utc).isoformat(), matched_topic, int(escalated))
        )
        conn.commit()


def get_analytics(tenant_id: str):
    with get_connection() as conn:
        total_messages = conn.execute(
            "SELECT COUNT(*) FROM conversations WHERE tenant_id = ? AND role = 'user'",
            (tenant_id.lower(),)
        ).fetchone()[0]

        total_escalations = conn.execute(
            "SELECT COUNT(*) FROM conversations WHERE tenant_id = ? AND escalated = 1",
            (tenant_id.lower(),)
        ).fetchone()[0]

        top_topics = conn.execute(
            """SELECT matched_topic, COUNT(*) as cnt FROM conversations
               WHERE tenant_id = ? AND matched_topic IS NOT NULL
               GROUP BY matched_topic ORDER BY cnt DESC LIMIT 5""",
            (tenant_id.lower(),)
        ).fetchall()

        open_tickets = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE tenant_id = ? AND status = 'Open'",
            (tenant_id.lower(),)
        ).fetchone()[0]

        resolved_tickets = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE tenant_id = ? AND status = 'Resolved'",
            (tenant_id.lower(),)
        ).fetchone()[0]

        resolution_rate = None
        if total_messages > 0:
            resolution_rate = round(100 * (1 - total_escalations / total_messages), 1)

        return {
            "total_messages": total_messages,
            "total_escalations": total_escalations,
            "resolution_rate_pct": resolution_rate,
            "top_topics": [{"topic": r["matched_topic"], "count": r["cnt"]} for r in top_topics],
            "open_tickets": open_tickets,
            "resolved_tickets": resolved_tickets,
        }
