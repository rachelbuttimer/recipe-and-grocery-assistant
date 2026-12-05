import sqlite3
from pathlib import Path
from contextlib import closing
import json
from pathlib import Path

from langchain.messages import AIMessage, HumanMessage

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "user_profile.db"
CATALOG_PATH = ROOT_DIR / "data" / "catalog_options.json"

def get_connection():
    """ensures the assets directory exists and returns a database connection"""
    # creates parent directory
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    # can access columns by name
    conn.row_factory = (sqlite3.Row)
    return conn

def init_db():
    """creates user_profile, saved_recipes, and catalog_options tables"""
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
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS catalog_options (
                    kind TEXT NOT NULL,      -- 'equipment' or 'pantry'
                    category TEXT NOT NULL,  -- e.g., 'Dairy', 'Vegetables', or 'General'
                    item TEXT NOT NULL,
                    PRIMARY KEY (kind, item)
                )
            """)
    seed_catalog_from_json()

def save_user_profile(kitchen_equipment, pantry_ingredients, dietary_restrictions, weekly_budget):
    """saves the active user profile"""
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

def get_user_profile():
    """retrieves the active user profile"""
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

def seed_catalog_from_json():
    """loads baseline options from data/catalog_options.json if not already present"""
    if not CATALOG_PATH.exists():
        return

    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.cursor()
            for eq in data.get("equipment", []):
                cursor.execute(
                    "INSERT OR IGNORE INTO catalog_options (kind, category, item) VALUES ('equipment', 'General', ?)",
                    (eq.strip().lower(),),
                )
            for category, items in data.get("pantry", {}).items():
                for item in items:
                    cursor.execute(
                        "INSERT OR IGNORE INTO catalog_options (kind, category, item) VALUES ('pantry', ?, ?)",
                        (category, item.strip().lower()),
                    )

def add_catalog_options(new_ingredients: list[dict] | None = None, new_equipment: list[str] | None = None):
    """adds newly discovered recipe items to selectable options without altering user_profile"""
    valid_categories = {
        "Dairy", "Meat & Protein", "Fruit", "Vegetables",
        "Grains & Baking", "Oils, Sauces & Condiments", "Spices & Herbs", "Other"
    }
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.cursor()
            for eq in new_equipment or []:
                clean_eq = str(eq).strip().lower()
                if clean_eq:
                    cursor.execute(
                        "INSERT OR IGNORE INTO catalog_options (kind, category, item) VALUES ('equipment', 'General', ?)",
                        (clean_eq,),
                    )
            for entry in new_ingredients or []:
                name = str(entry.get("name", "")).strip().lower()
                cat = entry.get("category", "Other")
                if cat not in valid_categories:
                    cat = "Other"
                if name:
                    cursor.execute(
                        "INSERT OR IGNORE INTO catalog_options (kind, category, item) VALUES ('pantry', ?, ?)",
                        (cat, name),
                    )

def get_catalog_options() -> dict:
    """returns sorted equipment list and categorized pantry dictionary"""
    with closing(get_connection()) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT kind, category, item FROM catalog_options ORDER BY item ASC")
        rows = cursor.fetchall()

    equipment = []
    pantry: dict[str, list[str]] = {}
    for row in rows:
        if row["kind"] == "equipment":
            equipment.append(row["item"])
        else:
            pantry.setdefault(row["category"], []).append(row["item"])

    return {"equipment": equipment, "pantry": pantry}
