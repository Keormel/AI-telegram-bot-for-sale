import sqlite3
import json
import os

DB_PATH = "shop.db"


def init_db():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"❌ База данных не найдена: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS user_states (chat_id INTEGER PRIMARY KEY, context TEXT)")
    
    # Проверяем структуру таблицы orders
    cur.execute("PRAGMA table_info(orders)")
    columns = [column[1] for column in cur.fetchall()]
    
    # Если таблица не существует или не имеет новых колонок
    if not columns or 'full_name' not in columns:
        # Удаляем старую таблицу если она есть
        cur.execute("DROP TABLE IF EXISTS orders")
        
        # Создаём новую таблицу с правильной схемой
        cur.execute("""
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                item_id INTEGER,
                item_name TEXT,
                price REAL,
                full_name TEXT,
                phone TEXT,
                telegram_contact TEXT,
                size TEXT,
                address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    
    cur.execute("CREATE TABLE IF NOT EXISTS order_drafts (user_id INTEGER PRIMARY KEY, data TEXT)")
    conn.commit()
    conn.close()


def get_all_items():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT id, full_name, description, price, photo FROM items")
    items = [dict(row) for row in cur.fetchall()]
    conn.close()
    return items


def get_user_context(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS user_states (chat_id INTEGER PRIMARY KEY, context TEXT)")
    cur.execute("SELECT context FROM user_states WHERE chat_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row and row[0]:
        return json.loads(row[0])
    return {}


def save_user_context(user_id, context):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS user_states (chat_id INTEGER PRIMARY KEY, context TEXT)")
    cur.execute(
        "INSERT OR REPLACE INTO user_states (chat_id, context) VALUES (?, ?)",
        (user_id, json.dumps(context, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def save_order(user_id, item_id, item_name, price, full_name, phone, telegram_contact, size, address):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO orders (user_id, item_id, item_name, price, full_name, phone, telegram_contact, size, address)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, item_id, item_name, price, full_name, phone, telegram_contact, size, address))
    conn.commit()
    order_id = cur.lastrowid
    conn.close()
    return order_id


def save_order_draft(user_id, draft_data):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS order_drafts (user_id INTEGER PRIMARY KEY, data TEXT)")
    cur.execute(
        "INSERT OR REPLACE INTO order_drafts (user_id, data) VALUES (?, ?)",
        (user_id, json.dumps(draft_data, ensure_ascii=False))
    )
    conn.commit()
    conn.close()


def get_order_draft(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS order_drafts (user_id INTEGER PRIMARY KEY, data TEXT)")
    cur.execute("SELECT data FROM order_drafts WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row and row[0]:
        return json.loads(row[0])
    return None


def delete_order_draft(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM order_drafts WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()


def get_user_orders(user_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    orders = [dict(row) for row in cur.fetchall()]
    conn.close()
    return orders
