# File: initialize_config_db.py
"""
此脚本在首次启动时初始化 persona.db SQLite 数据库。
它会创建所有必要的表，如果它们尚不存在。

"""

import sqlite3
from sqlite3 import Error

# --- Task 1 Contract: api_keys ---
SQL_CREATE_API_KEYS_TABLE = """
CREATE TABLE IF NOT EXISTS api_keys (
    service_name TEXT PRIMARY KEY NOT NULL, -- e.g., 'openai', 'google', 'imentiv'
    api_key TEXT NOT NULL,
    target_url TEXT NOT NULL
    -- Store securely (e.g., encrypted)
    -- e.g., 'https://api.openai.com/v1'
);
"""

# --- Task 2 Contract: api_tiering_strategy ---
SQL_CREATE_API_TIERING_TABLE = """
CREATE TABLE IF NOT EXISTS api_tiering_strategy (
    task_name TEXT PRIMARY KEY NOT NULL, --e.g., 'synthesis', 'enrichment', 'query_analysis'
    service_name TEXT NOT NULL,
    model_id TEXT NOT NULL,
    priority INTEGER DEFAULT 10,
    -- 'openai'
    -- 'gpt-40', 'gpt-4-turbo', 'claude-3-opus'
    -- Lower number = higher priority
    FOREIGN KEY (service_name) REFERENCES api_keys(service_name)
);
"""

# --- Task 3 Contract: enrichment_queue ---
SQL_CREATE_ENRICHMENT_QUEUE_TABLE = """
CREATE TABLE IF NOT EXISTS enrichment_queue (
    job_id TEXT PRIMARY KEY NOT NULL, -- UUIDv4
    weaviate_fragment_id TEXT NOT NULL, -- The UUID of the MemoryFragment in Weaviate
    status TEXT NOT NULL DEFAULT 'pending', -- 'pending', 'processing', 'failed', 'complete', 'consolidated_duplicate', 'partially_completed'
    created_at TEXT NOT NULL, -- ISO 8601 UTC
    last_attempt_at TEXT, -- ISO 8601 UTC
    error_message TEXT -- For logging failed jobs
);
"""

# --- Dead Letter Queue Table for Failed API Calls ---
SQL_CREATE_DEAD_LETTER_QUEUE_TABLE = """
CREATE TABLE IF NOT EXISTS dead_letter_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL, -- Foreign key to enrichment_queue
    failed_api_service TEXT NOT NULL, -- e.g., 'embedding', 'erv', 'ner', 'concepts'
    error_message TEXT NOT NULL,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    status TEXT NOT NULL DEFAULT 'pending', -- 'pending', 'retrying', 'failed_permanently'
    created_at TEXT NOT NULL, -- ISO 8601 UTC
    last_retry_at TEXT, -- ISO 8601 UTC
    payload TEXT, -- JSON string of the original request payload
    FOREIGN KEY (job_id) REFERENCES enrichment_queue(job_id)
);
"""

DB_FILE = "persona.db"

def create_connection(db_file):
    """ 创建一个数据库连接到 SQLite 数据库 """
    conn = None
    try:
        conn = sqlite3.connect(db_file)
        return conn
    except Error as e:
        print(e)
    return conn

def create_table(conn, create_table_sql):
    """ 根据 create_table_sql 语句创建一个表 """
    try:
        c = conn.cursor()
        c.execute(create_table_sql)
    except Error as e:
        print(e)

def main():
    # 创建数据库连接
    conn = create_connection(DB_FILE)

    if conn is not None:
        # 创建表
        print(f"Initializing database at {DB_FILE}...")
        create_table(conn, SQL_CREATE_API_KEYS_TABLE)
        create_table(conn, SQL_CREATE_API_TIERING_TABLE)
        create_table(conn, SQL_CREATE_ENRICHMENT_QUEUE_TABLE)
        create_table(conn, SQL_CREATE_DEAD_LETTER_QUEUE_TABLE)
        
        # 启用外键约束
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
        except Error as e:
            print(f"Could not enable foreign keys: {e}")

        conn.commit()
        conn.close()
        print("Database initialized successfully.")
    else:
        print("Error! cannot create the database connection.")

if __name__ == '__main__':
    main()
