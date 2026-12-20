import sqlite3
from datetime import date, datetime
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = "tomorrow_later.db"


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS challenges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                challenge_type TEXT NOT NULL CHECK(challenge_type IN ('task', 'budget')),
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                budget REAL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'completed', 'archived'))
            );

            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                challenge_id INTEGER,
                title TEXT NOT NULL,
                scheduled_date TEXT,
                due_date TEXT,
                priority TEXT NOT NULL DEFAULT '中' CHECK(priority IN ('高', '中', '低')),
                is_completed INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                FOREIGN KEY (challenge_id) REFERENCES challenges(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expense_date TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                category TEXT NOT NULL,
                challenge_id INTEGER,
                todo_id INTEGER,
                notes TEXT DEFAULT '',
                FOREIGN KEY (challenge_id) REFERENCES challenges(id) ON DELETE SET NULL,
                FOREIGN KEY (todo_id) REFERENCES todos(id) ON DELETE SET NULL
            );
            """
        )


def validate_date_str(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except ValueError as exc:
        raise ValueError(f"日期格式不正確：{value}，請使用 YYYY-MM-DD") from exc


def create_challenge(
    name: str,
    challenge_type: str,
    start_date: str,
    end_date: str,
    description: str = "",
    budget: float = 0.0,
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    if not name.strip():
        raise ValueError("挑戰名稱不可為空")
    if challenge_type not in ("task", "budget"):
        raise ValueError("挑戰類型必須為 task 或 budget")
    validate_date_str(start_date)
    validate_date_str(end_date)
    if end_date < start_date:
        raise ValueError("截止日期不可早於開始日期")
    if budget < 0:
        raise ValueError("預算金額不可為負數")

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO challenges (name, description, challenge_type, start_date, end_date, budget)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name.strip(), description.strip(), challenge_type, start_date, end_date, float(budget)),
        )
        return int(cur.lastrowid)


def list_challenges(status: Optional[str] = None, db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        if status:
            rows = conn.execute("SELECT * FROM challenges WHERE status = ? ORDER BY end_date ASC", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM challenges ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def update_challenge_status(challenge_id: int, status: str, db_path: str = DEFAULT_DB_PATH) -> None:
    if status not in ("active", "completed", "archived"):
        raise ValueError("無效的挑戰狀態")
    with get_connection(db_path) as conn:
        conn.execute("UPDATE challenges SET status = ? WHERE id = ?", (status, challenge_id))


def delete_challenge(challenge_id: int, db_path: str = DEFAULT_DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute("UPDATE todos SET challenge_id = NULL WHERE challenge_id = ?", (challenge_id,))
        conn.execute("UPDATE expenses SET challenge_id = NULL WHERE challenge_id = ?", (challenge_id,))
        conn.execute("DELETE FROM challenges WHERE id = ?", (challenge_id,))


def create_todo(
    title: str,
    challenge_id: Optional[int] = None,
    scheduled_date: Optional[str] = None,
    due_date: Optional[str] = None,
    priority: str = "中",
    notes: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    if not title.strip():
        raise ValueError("任務名稱不可為空")
    validate_date_str(scheduled_date)
    validate_date_str(due_date)
    if priority not in ("高", "中", "低"):
        raise ValueError("優先程度必須為 高、中、低")

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO todos (challenge_id, title, scheduled_date, due_date, priority, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (challenge_id, title.strip(), scheduled_date, due_date, priority, notes.strip()),
        )
        return int(cur.lastrowid)


def list_todos(challenge_id: Optional[int] = None, db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        if challenge_id is not None:
            rows = conn.execute(
                "SELECT * FROM todos WHERE challenge_id = ? ORDER BY is_completed ASC, scheduled_date ASC, id ASC",
                (challenge_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM todos ORDER BY is_completed ASC, scheduled_date ASC, id ASC"
            ).fetchall()
        return [dict(r) for r in rows]


def update_todo(
    todo_id: int,
    title: Optional[str] = None,
    scheduled_date: Optional[str] = None,
    due_date: Optional[str] = None,
    priority: Optional[str] = None,
    is_completed: Optional[int] = None,
    notes: Optional[str] = None,
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    fields = []
    values: List[Any] = []
    if title is not None:
        if not title.strip():
            raise ValueError("任務名稱不可為空")
        fields.append("title = ?")
        values.append(title.strip())
    if scheduled_date is not None:
        validate_date_str(scheduled_date)
        fields.append("scheduled_date = ?")
        values.append(scheduled_date or None)
    if due_date is not None:
        validate_date_str(due_date)
        fields.append("due_date = ?")
        values.append(due_date or None)
    if priority is not None:
        fields.append("priority = ?")
        values.append(priority)
    if is_completed is not None:
        fields.append("is_completed = ?")
        values.append(1 if is_completed else 0)
    if notes is not None:
        fields.append("notes = ?")
        values.append(notes.strip())

    if not fields:
        return
    values.append(todo_id)
    with get_connection(db_path) as conn:
        conn.execute(f"UPDATE todos SET {', '.join(fields)} WHERE id = ?", values)


def delete_todo(todo_id: int, db_path: str = DEFAULT_DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute("UPDATE expenses SET todo_id = NULL WHERE todo_id = ?", (todo_id,))
        conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))


def create_expense(
    expense_date: str,
    amount: float,
    category: str,
    challenge_id: Optional[int] = None,
    todo_id: Optional[int] = None,
    notes: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> int:
    validate_date_str(expense_date)
    if amount <= 0:
        raise ValueError("支出金額必須大於 0")
    if not category.strip():
        raise ValueError("消費類別不可為空")

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO expenses (expense_date, amount, category, challenge_id, todo_id, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (expense_date, float(amount), category.strip(), challenge_id, todo_id, notes.strip()),
        )
        return int(cur.lastrowid)


def list_expenses(challenge_id: Optional[int] = None, db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        if challenge_id is not None:
            rows = conn.execute(
                "SELECT * FROM expenses WHERE challenge_id = ? ORDER BY expense_date DESC, id DESC",
                (challenge_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM expenses ORDER BY expense_date DESC, id DESC").fetchall()
        return [dict(r) for r in rows]


def delete_expense(expense_id: int, db_path: str = DEFAULT_DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))


def get_task_challenge_progress(challenge_id: int, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    todos = list_todos(challenge_id=challenge_id, db_path=db_path)
    total = len(todos)
    if total == 0:
        return {"total": 0, "completed": 0, "ratio": None, "label": "尚未設定任務"}
    completed = sum(1 for t in todos if t["is_completed"] == 1)
    ratio = round(completed / total, 4)
    return {
        "total": total,
        "completed": completed,
        "ratio": ratio,
        "label": f"{completed}/{total} ({int(round(ratio * 100))}%)",
    }


def get_budget_challenge_status(
    challenge_id: int, today_str: Optional[str] = None, db_path: str = DEFAULT_DB_PATH
) -> Dict[str, Any]:
    today_str = today_str or date.today().isoformat()
    with get_connection(db_path) as conn:
        ch = conn.execute("SELECT * FROM challenges WHERE id = ?", (challenge_id,)).fetchone()
        if not ch:
            raise ValueError("找不到指定挑戰")
        spent_row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total_spent FROM expenses WHERE challenge_id = ?",
            (challenge_id,),
        ).fetchone()
    spent = float(spent_row["total_spent"])
    budget = float(ch["budget"])
    remaining = budget - spent
    is_over = spent > budget
    end_dt = datetime.strptime(ch["end_date"], "%Y-%m-%d").date()
    today_dt = datetime.strptime(today_str, "%Y-%m-%d").date()
    days_left = (end_dt - today_dt).days

    if days_left < 0:
        result = "已達標" if not is_over else "未達標（超支）"
    else:
        result = "預算內進行中" if not is_over else f"已超支 {abs(remaining):.0f} 元"

    return {
        "budget": budget,
        "spent": spent,
        "remaining": remaining,
        "overspent": abs(remaining) if is_over else 0.0,
        "is_over_budget": is_over,
        "days_left": max(days_left, 0),
        "result": result,
    }


def get_monthly_expense_summary(year_month: str, db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT category, amount FROM expenses WHERE substr(expense_date, 1, 7) = ?",
            (year_month,),
        ).fetchall()
    total = sum(float(r["amount"]) for r in rows)
    by_category: Dict[str, float] = {}
    for r in rows:
        by_category[r["category"]] = by_category.get(r["category"], 0.0) + float(r["amount"])
    return {"year_month": year_month, "total": total, "by_category": by_category}


def get_recommended_first_task(today_str: Optional[str] = None, db_path: str = DEFAULT_DB_PATH) -> Optional[Dict[str, Any]]:
    today_str = today_str or date.today().isoformat()
    todos = [t for t in list_todos(db_path=db_path) if t["is_completed"] == 0]
    if not todos:
        return None
    priority_rank = {"高": 0, "中": 1, "低": 2}

    def sort_key(t: Dict[str, Any]):
        target_date = t["due_date"] or t["scheduled_date"] or "9999-12-31"
        is_overdue = 0 if target_date < today_str else 1
        is_today = 0 if target_date == today_str else 1
        return (is_overdue, is_today, target_date, priority_rank.get(t["priority"], 1), t["id"])

    todos.sort(key=sort_key)
    return todos[0]
