"""
Persistent SQLite database layer.

Replaces the in-memory TENANTS dict from before. Data now survives server
restarts, and conversations are logged so we can build a real analytics
dashboard on top of them.
"""

import sqlite3
import os
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(__file__), "chatbot.db")


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS tenants (
                tenant_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                brand_color TEXT DEFAULT '#38a169',
                brand_emoji TEXT DEFAULT '🏢'
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS faqs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL,
                topic TEXT,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                customer_name TEXT,
                status TEXT,
                items TEXT,
                eta TEXT,
                tracking_id TEXT,
                PRIMARY KEY (order_id, tenant_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                customer_name TEXT,
                message TEXT,
                created_at TEXT,
                status TEXT DEFAULT 'Open'
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL,
                session_id TEXT,
                role TEXT,
                content TEXT,
                timestamp TEXT,
                matched_topic TEXT,
                escalated INTEGER DEFAULT 0
            )
        """)
        conn.commit()


def reset_db():
    """Drops all tables — used by seed.py for a clean re-seed."""
    with get_connection() as conn:
        c = conn.cursor()
        for table in ["tenants", "faqs", "orders", "tickets", "conversations"]:
            c.execute(f"DROP TABLE IF EXISTS {table}")
        conn.commit()
    init_db()
