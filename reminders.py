"""
reminders.py — Local reminder system for action items

- Stores reminders in SQLite (~/.meetsync/reminders.db)
- Desktop notifications via plyer (cross-platform)
- Background scheduler thread checks every 60 seconds
- Parses natural-language deadlines ("in 3 days", "Thursday", "tomorrow")
"""

import os
import sqlite3
import threading
import time
import re
from datetime import datetime, timedelta
from pathlib import Path

DB_DIR  = Path.home() / ".meetsync"
DB_DIR.mkdir(exist_ok=True)
DB_PATH = DB_DIR / "reminders.db"


def _conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            owner       TEXT,
            task        TEXT,
            deadline    TEXT,
            due_at      TIMESTAMP,
            priority    TEXT,
            meeting_id  TEXT,
            notified    INTEGER DEFAULT 0,
            completed   INTEGER DEFAULT 0,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


# ── Deadline parsing ──────────────────────────────────────────────────────────

WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
            "friday": 4, "saturday": 5, "sunday": 6}


def parse_deadline(s: str) -> datetime | None:
    """Parse natural-language deadlines into a datetime."""
    if not s or s.upper() in ("TBD", "NONE", ""):
        return None

    s_lower = s.lower().strip()
    now = datetime.now()

    # ISO date
    iso_match = re.match(r"^\d{4}-\d{2}-\d{2}", s_lower)
    if iso_match:
        try:
            return datetime.fromisoformat(s_lower[:10]).replace(hour=9, minute=0)
        except ValueError:
            pass

    # "today", "tomorrow"
    if "today" in s_lower:
        return now.replace(hour=17, minute=0, second=0, microsecond=0)
    if "tomorrow" in s_lower:
        d = now + timedelta(days=1)
        return d.replace(hour=9, minute=0, second=0, microsecond=0)

    # "in N days/hours/weeks"
    match = re.search(r"in\s+(\d+)\s+(day|hour|week|minute)", s_lower)
    if match:
        n, unit = int(match.group(1)), match.group(2)
        delta = {"day": timedelta(days=n), "hour": timedelta(hours=n),
                 "week": timedelta(weeks=n), "minute": timedelta(minutes=n)}[unit]
        return now + delta

    # Weekday names ("by Friday", "Thursday")
    for day, idx in WEEKDAYS.items():
        if day in s_lower:
            days_ahead = (idx - now.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7   # next week if same day
            target = now + timedelta(days=days_ahead)
            return target.replace(hour=9, minute=0, second=0, microsecond=0)

    # "end of sprint", "next standup", etc → fallback +7 days
    if any(k in s_lower for k in ["sprint", "next week", "next standup"]):
        return now + timedelta(days=7)
    if "end of week" in s_lower:
        days_ahead = (4 - now.weekday()) % 7  # Friday
        return (now + timedelta(days=days_ahead)).replace(hour=17, minute=0)
    if "end of month" in s_lower:
        nxt = (now.replace(day=1) + timedelta(days=32)).replace(day=1)
        return nxt - timedelta(days=1)

    return None


# ── CRUD ──────────────────────────────────────────────────────────────────────

def add_reminder(owner: str, task: str, deadline_str: str,
                 priority: str = "medium", meeting_id: str = "default") -> int:
    """Add a reminder. Returns row id."""
    due_at = parse_deadline(deadline_str)
    conn   = _conn()
    cur    = conn.execute(
        """INSERT INTO reminders (owner, task, deadline, due_at, priority, meeting_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (owner, task, deadline_str, due_at, priority, meeting_id),
    )
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid


def list_reminders(only_pending: bool = False) -> list[dict]:
    conn = _conn()
    q = "SELECT id, owner, task, deadline, due_at, priority, notified, completed, created_at FROM reminders"
    if only_pending:
        q += " WHERE completed = 0"
    q += " ORDER BY due_at IS NULL, due_at ASC"
    rows = conn.execute(q).fetchall()
    conn.close()
    return [
        {
            "id": r[0], "owner": r[1], "task": r[2], "deadline": r[3],
            "due_at": r[4], "priority": r[5], "notified": bool(r[6]),
            "completed": bool(r[7]), "created_at": r[8],
        }
        for r in rows
    ]


def mark_completed(reminder_id: int):
    conn = _conn()
    conn.execute("UPDATE reminders SET completed = 1 WHERE id = ?", (reminder_id,))
    conn.commit()
    conn.close()


def delete_reminder(reminder_id: int):
    conn = _conn()
    conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
    conn.commit()
    conn.close()


def add_actions_from_meeting(actions: list[dict], meeting_id: str = "default") -> int:
    """Bulk-add action items from a synthesized meeting. Returns count added."""
    count = 0
    for a in actions:
        if a.get("text"):
            add_reminder(
                owner=a.get("owner", "UNKNOWN"),
                task=a.get("text", ""),
                deadline_str=a.get("deadline", "TBD"),
                priority=a.get("priority", "medium"),
                meeting_id=meeting_id,
            )
            count += 1
    return count


# ── Background notifier ───────────────────────────────────────────────────────

def _send_notification(title: str, message: str):
    try:
        from plyer import notification
        notification.notify(title=title, message=message, timeout=10, app_name="MeetSync")
    except Exception as e:
        print(f"[MeetSync] notification failed: {e}")


def _notifier_loop():
    while True:
        try:
            now  = datetime.now()
            conn = _conn()
            rows = conn.execute(
                """SELECT id, owner, task, due_at FROM reminders
                   WHERE completed = 0 AND notified = 0 AND due_at IS NOT NULL"""
            ).fetchall()

            for rid, owner, task, due_at_str in rows:
                if due_at_str is None:
                    continue
                try:
                    due_at = datetime.fromisoformat(due_at_str)
                except ValueError:
                    continue
                # Notify if within 1 hour or overdue
                if due_at <= now + timedelta(hours=1):
                    _send_notification(
                        f"⏰ Action item due — {owner}",
                        f"{task}\nDue: {due_at.strftime('%Y-%m-%d %H:%M')}",
                    )
                    conn.execute("UPDATE reminders SET notified = 1 WHERE id = ?", (rid,))
                    conn.commit()
            conn.close()

        except Exception as e:
            print(f"[MeetSync] notifier error: {e}")

        time.sleep(60)   # check every minute


_notifier_started = False
_notifier_lock    = threading.Lock()


def start_notifier():
    """Start the background notification thread (idempotent)."""
    global _notifier_started
    with _notifier_lock:
        if _notifier_started:
            return
        t = threading.Thread(target=_notifier_loop, daemon=True)
        t.start()
        _notifier_started = True
        print("[MeetSync] reminder notifier started")