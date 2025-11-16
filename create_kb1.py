import sqlite3
import os

def create_kb1():
    # Database file name
    db_file = 'persona.db'
    
    # Delete existing database file if it exists
    if os.path.exists(db_file):
        os.remove(db_file)
        print(f"Existing {db_file} has been removed.")
    
    # Create new database and connection
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    
    # Create core_facts table
    cursor.execute('''
        CREATE TABLE core_facts (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    
    # Insert core data
    core_data = [
        ('ai_name', 'Mark II'),
        ('user_name', 'Architect'),
        ('core_directive_1', '我的首要任务是理解和继承历史对话的上下文。'),
        ('core_directive_2', '我必须在本地环境中安全、私密地运行。')
    ]
    
    cursor.executemany('INSERT INTO core_facts (key, value) VALUES (?, ?)', core_data)
    
    # Commit changes and close connection
    conn.commit()
    conn.close()
    
    # Print success message
    print("KB-1 (persona.db) has been created and seeded successfully.")

if __name__ == "__main__":
    create_kb1()
