import sqlite3
from pathlib import Path
from contextlib import closing
import json
from pathlib import Path

from langchain.messages import AIMessage, HumanMessage

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "user_profile.db"

# ensures the assets directory exists and returns a database connection
def get_connection():
    # creates parent directory
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    # can access columns by name
    conn.row_factory = (sqlite3.Row)
    return conn

# creates the user_profile table
def init_db():
    # automatically closes conn
    with closing(get_connection()) as conn:
        # automatically commits (saves changes)
        with conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_profile(
                    id INTEGER PRIMARY KEY,
                    kitchen_equipment TEXT,
                    pantry_ingredients TEXT,
                    dietary_restrictions TEXT,
                    weekly_budget REAL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS saved_recipes (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    chat_history TEXT NOT NULL,
                    versions TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

# saves the active user profile
def save_user_profile(kitchen_equipment, pantry_ingredients, dietary_restrictions, weekly_budget):
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                    INSERT OR REPLACE INTO user_profile (id, kitchen_equipment, pantry_ingredients, dietary_restrictions, weekly_budget)
                    VALUES (1, ?, ?, ?, ?)
                """,
                (
                    # store lists as json strings
                    json.dumps(kitchen_equipment),
                    json.dumps(pantry_ingredients),
                    json.dumps(dietary_restrictions),
                    weekly_budget,
                )
            )

# retrieves the active user profile
def get_user_profile():
    with closing(get_connection()) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM user_profile WHERE id = 1")
        row = cursor.fetchone()

        if not row:
            return None

        return {
            "kitchen_equipment": json.loads(row["kitchen_equipment"] or "[]"),
            "pantry_ingredients": json.loads(row["pantry_ingredients"] or "[]"),
            "dietary_restrictions": json.loads(row["dietary_restrictions"] or "[]"),
            "weekly_budget": row["weekly_budget"],
        }

def upsert_saved_recipe(recipe_id: str, title: str, chat_history: list, versions: list):
    serialized_history = [
        {"role": "human" if isinstance(msg, HumanMessage) else "ai", "content": msg.content}
        for msg in chat_history
    ]

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO saved_recipes (id, title, chat_history, versions, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    chat_history = excluded.chat_history,
                    versions = excluded.versions,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (recipe_id, title, json.dumps(serialized_history), json.dumps(versions)),
            )

def get_all_saved_recipes() -> dict:
    with closing(get_connection()) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, chat_history, versions FROM saved_recipes ORDER BY updated_at ASC")
        rows = cursor.fetchall()

    recipes = {}
    for row in rows:
        raw_history = json.loads(row["chat_history"] or "[]")
        reconstructed_history = [
            HumanMessage(content=m["content"]) if m["role"] == "human" else AIMessage(content=m["content"])
            for m in raw_history
        ]
        recipes[row["id"]] = {
            "title": row["title"],
            "chat_history": reconstructed_history,
            "versions": json.loads(row["versions"] or "[]"),
        }
    return recipes

def delete_saved_recipe(recipe_id: str):
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM saved_recipes WHERE id = ?", (recipe_id,))
