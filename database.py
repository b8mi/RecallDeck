import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from .scheduler import rating_quality, sm2_update


class Database:
    def __init__(self, database_path=None):
        if database_path is None:
            data_dir = Path.home() / ".recalldeck"
            data_dir.mkdir(parents=True, exist_ok=True)
            database_path = data_dir / "recalldeck.sqlite3"
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path))
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.initialize()

    def initialize(self):
        schema = (
            "CREATE TABLE IF NOT EXISTS decks ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "name TEXT NOT NULL COLLATE NOCASE UNIQUE, "
            "description TEXT NOT NULL DEFAULT '', "
            "created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS cards ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "deck_id INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE, "
            "front TEXT NOT NULL, back TEXT NOT NULL, "
            "tags TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT '', "
            "created_at TEXT NOT NULL, updated_at TEXT NOT NULL, "
            "due_date TEXT NOT NULL, interval_days INTEGER NOT NULL DEFAULT 0, "
            "ease_factor REAL NOT NULL DEFAULT 2.5, "
            "repetitions INTEGER NOT NULL DEFAULT 0, "
            "lapses INTEGER NOT NULL DEFAULT 0, last_reviewed TEXT);"
            "CREATE TABLE IF NOT EXISTS study_sessions ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "deck_id INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE, "
            "started_at TEXT NOT NULL, ended_at TEXT, "
            "cards_reviewed INTEGER NOT NULL DEFAULT 0, "
            "duration_seconds INTEGER NOT NULL DEFAULT 0, "
            "correct_count INTEGER NOT NULL DEFAULT 0, "
            "again_count INTEGER NOT NULL DEFAULT 0);"
            "CREATE TABLE IF NOT EXISTS review_logs ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE, "
            "deck_id INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE, "
            "session_id INTEGER REFERENCES study_sessions(id) ON DELETE SET NULL, "
            "reviewed_at TEXT NOT NULL, rating TEXT NOT NULL, quality INTEGER NOT NULL, "
            "interval_before INTEGER NOT NULL, interval_after INTEGER NOT NULL, "
            "due_before TEXT NOT NULL, due_after TEXT NOT NULL, "
            "elapsed_ms INTEGER NOT NULL DEFAULT 0);"
            "CREATE INDEX IF NOT EXISTS idx_cards_deck_due ON cards(deck_id, due_date);"
            "CREATE INDEX IF NOT EXISTS idx_logs_reviewed_at ON review_logs(reviewed_at);"
            "CREATE INDEX IF NOT EXISTS idx_logs_deck_reviewed ON review_logs(deck_id, reviewed_at);"
            "CREATE INDEX IF NOT EXISTS idx_sessions_deck_started ON study_sessions(deck_id, started_at);"
        )
        self.connection.executescript(schema)
        self.connection.commit()

    def close(self):
        self.connection.close()

    def create_deck(self, name, description=""):
        name = name.strip()
        if not name:
            raise ValueError("A deck name is required.")
        stamp = datetime.now().isoformat(timespec="seconds")
        cursor = self.connection.execute(
            "INSERT INTO decks(name, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (name, description.strip(), stamp, stamp),
        )
        self.connection.commit()
        return cursor.lastrowid

    def update_deck(self, deck_id, name, description=""):
        name = name.strip()
        if not name:
            raise ValueError("A deck name is required.")
        stamp = datetime.now().isoformat(timespec="seconds")
        self.connection.execute(
            "UPDATE decks SET name = ?, description = ?, updated_at = ? WHERE id = ?",
            (name, description.strip(), stamp, deck_id),
        )
        self.connection.commit()

    def delete_deck(self, deck_id):
        self.connection.execute("DELETE FROM decks WHERE id = ?", (deck_id,))
        self.connection.commit()

    def get_deck(self, deck_id):
        return self.connection.execute(
            "SELECT * FROM decks WHERE id = ?", (deck_id,)
        ).fetchone()

    def get_decks(self):
        today = date.today().isoformat()
        query = (
            "SELECT d.*, COUNT(c.id) AS total_cards, "
            "SUM(CASE WHEN c.id IS NOT NULL AND c.due_date <= ? THEN 1 ELSE 0 END) AS due_cards "
            "FROM decks d LEFT JOIN cards c ON c.deck_id = d.id "
            "GROUP BY d.id ORDER BY d.updated_at DESC, d.name COLLATE NOCASE"
        )
        return self.connection.execute(query, (today,)).fetchall()

    def save_card(self, deck_id, front, back, tags="", category="", card_id=None):
        front = front.strip()
        back = back.strip()
        if not front or not back:
            raise ValueError("Both the front and back of a card are required.")

        stamp = datetime.now().isoformat(timespec="seconds")
        if card_id is None:
            query = (
                "INSERT INTO cards("
                "deck_id, front, back, tags, category, created_at, updated_at, due_date"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            )
            cursor = self.connection.execute(
                query,
                (
                    deck_id,
                    front,
                    back,
                    tags.strip(),
                    category.strip(),
                    stamp,
                    stamp,
                    date.today().isoformat(),
                ),
            )
            card_id = cursor.lastrowid
        else:
            query = (
                "UPDATE cards SET front = ?, back = ?, tags = ?, "
                "category = ?, updated_at = ? WHERE id = ? AND deck_id = ?"
            )
            self.connection.execute(
                query,
                (front, back, tags.strip(), category.strip(), stamp, card_id, deck_id),
            )
        self.connection.commit()
        return card_id

    def delete_card(self, card_id):
        self.connection.execute("DELETE FROM cards WHERE id = ?", (card_id,))
        self.connection.commit()

    def get_card(self, card_id):
        return self.connection.execute(
            "SELECT * FROM cards WHERE id = ?", (card_id,)
        ).fetchone()

    def get_cards(self, deck_id, search=""):
        query = "SELECT * FROM cards WHERE deck_id = ?"
        values = [deck_id]
        if search.strip():
            term = f"%{search.strip()}%"
            query += (
                " AND (front LIKE ? OR back LIKE ? OR tags LIKE ? OR category LIKE ?)"
            )
            values.extend([term, term, term, term])
        query += " ORDER BY due_date, created_at DESC"
        return self.connection.execute(query, values).fetchall()

    def get_due_cards(self, deck_id):
        query = (
            "SELECT * FROM cards WHERE deck_id = ? AND due_date <= ? "
            "ORDER BY due_date ASC, last_reviewed ASC, created_at ASC"
        )
        return self.connection.execute(
            query, (deck_id, date.today().isoformat())
        ).fetchall()

    def get_due_count(self, deck_id):
        return self.connection.execute(
            "SELECT COUNT(*) FROM cards WHERE deck_id = ? AND due_date <= ?",
            (deck_id, date.today().isoformat()),
        ).fetchone()[0]

    def start_session(self, deck_id):
        started_at = datetime.now().isoformat(timespec="seconds")
        cursor = self.connection.execute(
            "INSERT INTO study_sessions(deck_id, started_at) VALUES (?, ?)",
            (deck_id, started_at),
        )
        self.connection.commit()
        return cursor.lastrowid, started_at

    def review_card(self, card_id, deck_id, session_id, rating, quality, elapsed_ms):
        card = self.get_card(card_id)
        if card is None or card["deck_id"] != deck_id:
            raise ValueError("This card does not belong to the selected deck.")
        if rating_quality(rating) != quality:
            raise ValueError("The rating and SM-2 quality do not match.")
        session = self.connection.execute(
            "SELECT deck_id FROM study_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session is None or session["deck_id"] != deck_id:
            raise ValueError("This study session does not belong to the selected deck.")

        result = sm2_update(
            quality,
            card["repetitions"],
            card["interval_days"],
            card["ease_factor"],
        )
        reviewed_at = datetime.now().isoformat(timespec="seconds")

        with self.connection:
            self.connection.execute(
                "UPDATE cards SET due_date = ?, interval_days = ?, ease_factor = ?, "
                "repetitions = ?, lapses = lapses + ?, last_reviewed = ?, updated_at = ? "
                "WHERE id = ?",
                (
                    result["due_date"],
                    result["interval_days"],
                    result["ease_factor"],
                    result["repetitions"],
                    result["lapses_increment"],
                    reviewed_at,
                    reviewed_at,
                    card_id,
                ),
            )
            self.connection.execute(
                "INSERT INTO review_logs("
                "card_id, deck_id, session_id, reviewed_at, rating, quality, "
                "interval_before, interval_after, due_before, due_after, elapsed_ms"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    card_id,
                    deck_id,
                    session_id,
                    reviewed_at,
                    rating,
                    quality,
                    card["interval_days"],
                    result["interval_days"],
                    card["due_date"],
                    result["due_date"],
                    max(0, int(elapsed_ms)),
                ),
            )
            self.connection.execute(
                "UPDATE study_sessions SET cards_reviewed = cards_reviewed + 1, "
                "correct_count = correct_count + ?, again_count = again_count + ? "
                "WHERE id = ?",
                (1 if quality >= 3 else 0, 1 if quality < 3 else 0, session_id),
            )
        return result

    def finish_session(self, session_id, started_at):
        ended = datetime.now()
        try:
            started = datetime.fromisoformat(started_at)
            duration = max(0, int((ended - started).total_seconds()))
        except ValueError:
            duration = 0
        self.connection.execute(
            "UPDATE study_sessions SET ended_at = ?, duration_seconds = ? WHERE id = ?",
            (ended.isoformat(timespec="seconds"), duration, session_id),
        )
        self.connection.commit()
        return self.connection.execute(
            "SELECT * FROM study_sessions WHERE id = ?", (session_id,)
        ).fetchone()

    def get_dashboard_stats(self, deck_id=None):
        today = date.today().isoformat()
        condition = ""
        values = []
        if deck_id is not None:
            condition = " AND deck_id = ?"
            values.append(deck_id)

        total_cards = self.connection.execute(
            "SELECT COUNT(*) FROM cards" + (" WHERE deck_id = ?" if deck_id is not None else ""),
            (deck_id,) if deck_id is not None else (),
        ).fetchone()[0]
        due_cards = self.connection.execute(
            "SELECT COUNT(*) FROM cards WHERE due_date <= ?"
            + (" AND deck_id = ?" if deck_id is not None else ""),
            (today, deck_id) if deck_id is not None else (today,),
        ).fetchone()[0]
        today_reviews = self.connection.execute(
            "SELECT COUNT(*) FROM review_logs WHERE date(reviewed_at) = ?" + condition,
            [today] + values,
        ).fetchone()[0]
        total_reviews = self.connection.execute(
            "SELECT COUNT(*) FROM review_logs WHERE 1 = 1" + condition,
            values,
        ).fetchone()[0]
        successful_reviews = self.connection.execute(
            "SELECT COUNT(*) FROM review_logs WHERE quality >= 3" + condition,
            values,
        ).fetchone()[0]
        retention = round((successful_reviews / total_reviews) * 100) if total_reviews else 0

        return {
            "total_cards": total_cards,
            "due_cards": due_cards,
            "today_reviews": today_reviews,
            "total_reviews": total_reviews,
            "retention": retention,
        }

    def get_daily_activity(self, days=14, deck_id=None):
        if days < 1:
            raise ValueError("The number of days must be positive.")
        start_day = date.today() - timedelta(days=days - 1)
        condition = ""
        values = [start_day.isoformat()]
        if deck_id is not None:
            condition = " AND deck_id = ?"
            values.append(deck_id)
        query = (
            "SELECT date(reviewed_at) AS day, COUNT(*) AS reviews, "
            "SUM(CASE WHEN quality >= 3 THEN 1 ELSE 0 END) AS successful "
            "FROM review_logs WHERE date(reviewed_at) >= ?"
            + condition
            + " GROUP BY date(reviewed_at) ORDER BY day"
        )
        rows = self.connection.execute(query, values).fetchall()
        indexed = {row["day"]: row for row in rows}
        output = []
        for offset in range(days):
            current = start_day + timedelta(days=offset)
            key = current.isoformat()
            row = indexed.get(key)
            reviews = row["reviews"] if row else 0
            successful = row["successful"] if row else 0
            rate = round((successful / reviews) * 100) if reviews else 0
            output.append(
                {
                    "day": current,
                    "label": current.strftime("%d"),
                    "reviews": reviews,
                    "retention": rate,
                }
            )
        return output

    def get_history(self, limit=40, deck_id=None):
        query = (
            "SELECT s.*, d.name AS deck_name FROM study_sessions s "
            "JOIN decks d ON d.id = s.deck_id"
        )
        values = []
        if deck_id is not None:
            query += " WHERE s.deck_id = ?"
            values.append(deck_id)
        query += " ORDER BY s.started_at DESC LIMIT ?"
        values.append(limit)
        return self.connection.execute(query, values).fetchall()

    def export_deck(self, deck_id):
        deck = self.get_deck(deck_id)
        if deck is None:
            raise ValueError("Deck not found.")
        cards = self.connection.execute(
            "SELECT front, back, tags, category, due_date, interval_days, "
            "ease_factor, repetitions, lapses, last_reviewed "
            "FROM cards WHERE deck_id = ? ORDER BY id",
            (deck_id,),
        ).fetchall()
        return {
            "format": "RecallDeck",
            "version": 1,
            "deck": {
                "name": deck["name"],
                "description": deck["description"],
            },
            "cards": [dict(card) for card in cards],
        }

    def import_cards(self, deck_id, cards):
        if self.get_deck(deck_id) is None:
            raise ValueError("Deck not found.")
        count = 0
        stamp = datetime.now().isoformat(timespec="seconds")
        today = date.today().isoformat()
        with self.connection:
            for item in cards:
                if not isinstance(item, dict):
                    continue
                front = str(item.get("front", "")).strip()
                back = str(item.get("back", "")).strip()
                if not front or not back:
                    continue
                due_date = str(item.get("due_date") or today)
                try:
                    date.fromisoformat(due_date)
                except ValueError:
                    due_date = today
                try:
                    interval_days = max(0, int(item.get("interval_days", 0)))
                    repetitions = max(0, int(item.get("repetitions", 0)))
                    lapses = max(0, int(item.get("lapses", 0)))
                    ease_factor = max(1.3, float(item.get("ease_factor", 2.5)))
                except (TypeError, ValueError):
                    interval_days, repetitions, lapses, ease_factor = 0, 0, 0, 2.5

                self.connection.execute(
                    "INSERT INTO cards("
                    "deck_id, front, back, tags, category, created_at, updated_at, "
                    "due_date, interval_days, ease_factor, repetitions, lapses, last_reviewed"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        deck_id,
                        front,
                        back,
                        str(item.get("tags", "")).strip(),
                        str(item.get("category", "")).strip(),
                        stamp,
                        stamp,
                        due_date,
                        interval_days,
                        ease_factor,
                        repetitions,
                        lapses,
                        item.get("last_reviewed"),
                    ),
                )
                count += 1
        return count
