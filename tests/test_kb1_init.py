# test_kb1_init.py
import os
import sqlite3
import pytest
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from initialize_config_db import main as init_db_main, DB_FILE

@pytest.fixture
def db_setup():
    # 确保在测试前删除旧的数据库文件
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)
    
    # 运行初始化脚本
    init_db_main()
    
    yield
    
    # 测试后清理
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

def test_db_file_created(db_setup):
    """测试 persona.db 文件是否被创建"""
    assert os.path.exists(DB_FILE), "Database file was not created."

def get_table_names(conn):
    """ 辅助函数：获取所有表名 """
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]
    return tables

def test_tables_created(db_setup):
    """测试所有必需的表是否都已创建"""
    conn = sqlite3.connect(DB_FILE)
    tables = get_table_names(conn)
    conn.close()
    
    assert "api_keys" in tables, "Table 'api_keys' was not created."
    assert "api_tiering_strategy" in tables, "Table 'api_tiering_strategy' was not created."
    assert "enrichment_queue" in tables, "Table 'enrichment_queue' was not created."

def get_table_info(conn, table_name):
    """ 辅助函数：获取表结构信息 """
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name});")
    columns = {row[1]: row[2] for row in cursor.fetchall()} # {name: type}
    return columns

def test_api_keys_schema(db_setup):
    """测试 'api_keys' 表的模式是否正确"""
    conn = sqlite3.connect(DB_FILE)
    columns = get_table_info(conn, "api_keys")
    conn.close()
    
    assert "service_name" in columns and columns["service_name"] == "TEXT"
    assert "api_key" in columns and columns["api_key"] == "TEXT"
    assert "target_url" in columns and columns["target_url"] == "TEXT"

def test_enrichment_queue_schema(db_setup):
    """测试 'enrichment_queue' 表的模式是否正确"""
    conn = sqlite3.connect(DB_FILE)
    columns = get_table_info(conn, "enrichment_queue")
    conn.close()
    
    assert "job_id" in columns and columns["job_id"] == "TEXT"
    assert "weaviate_fragment_id" in columns and columns["weaviate_fragment_id"] == "TEXT"
    assert "status" in columns and columns["status"] == "TEXT"
    assert "created_at" in columns and columns["created_at"] == "TEXT"
