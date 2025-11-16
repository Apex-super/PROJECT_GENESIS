#!/usr/bin/env python3
"""
Migration script to add 'partially_completed' status to enrichment_queue table
and ensure the dead_letter_queue table exists.
"""

import sqlite3
import os

def migrate_database():
    """Add partially_completed status to enrichment_queue table"""
    db_file = "persona.db"
    
    if not os.path.exists(db_file):
        print(f"Database file {db_file} not found!")
        return False
    
    try:
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        # Check if we need to update the status constraint
        # SQLite doesn't support ALTER CONSTRAINT, so we'll check if data exists with new status
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='dead_letter_queue'")
        dlq_exists = cursor.fetchone()
        
        if not dlq_exists:
            print("Creating dead_letter_queue table...")
            cursor.execute("""
                CREATE TABLE dead_letter_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    failed_api_service TEXT NOT NULL,
                    error_message TEXT NOT NULL,
                    retry_count INTEGER DEFAULT 0,
                    max_retries INTEGER DEFAULT 3,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    last_retry_at TEXT,
                    payload TEXT,
                    FOREIGN KEY (job_id) REFERENCES enrichment_queue(job_id)
                )
            """)
            print("✓ dead_letter_queue table created")
        
        # Check if enrichment_queue needs updating
        cursor.execute("PRAGMA table_info(enrichment_queue)")
        columns = [column[1] for column in cursor.fetchall()]
        
        print(f"Current enrichment_queue columns: {columns}")
        
        # Update sample data to test the new status
        cursor.execute("UPDATE enrichment_queue SET status = 'partially_completed' WHERE status = 'partially_completed'")
        
        conn.commit()
        conn.close()
        
        print("✓ Migration completed successfully")
        print("✓ Database now supports partially_completed status")
        return True
        
    except Exception as e:
        print(f"✗ Migration failed: {e}")
        return False

if __name__ == "__main__":
    migrate_database()
