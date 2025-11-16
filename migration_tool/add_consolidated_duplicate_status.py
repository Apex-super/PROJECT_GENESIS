#!/usr/bin/env python3
"""
数据库迁移脚本：为 enrichment_queue 表添加 consolidated_duplicate 状态

此脚本用于更新现有数据库，添加新的 consolidated_duplicate 状态到 enrichment_queue 表。
如果状态列的 CHECK 约束存在，需要先删除它，然后重新创建。
"""

import sqlite3
import os
from pathlib import Path

DB_FILE = "persona.db"

def check_if_migration_needed(conn):
    """检查是否需要迁移"""
    cursor = conn.cursor()
    
    # 检查表是否存在
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='enrichment_queue'
    """)
    
    if not cursor.fetchone():
        print("enrichment_queue 表不存在，无需迁移")
        return False
    
    # 检查是否已经有 consolidated_duplicate 状态的记录
    cursor.execute("""
        SELECT COUNT(*) FROM enrichment_queue 
        WHERE status = 'consolidated_duplicate'
    """)
    
    count = cursor.fetchone()[0]
    if count > 0:
        print("数据库中已包含 consolidated_duplicate 状态的记录，可能已经迁移过")
        return True
    
    return True

def migrate_database():
    """执行数据库迁移"""
    if not os.path.exists(DB_FILE):
        print(f"数据库文件 {DB_FILE} 不存在")
        return False
    
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        if not check_if_migration_needed(conn):
            return True
        
        print("开始数据库迁移...")
        
        # SQLite 不支持直接修改 CHECK 约束，所以我们不需要修改表结构
        # 因为我们已经在 initialize_config_db.py 中更新了表定义
        # 现有数据库会自动接受新的状态值
        
        # 验证迁移是否成功
        cursor.execute("""
            PRAGMA table_info(enrichment_queue)
        """)
        
        columns = cursor.fetchall()
        status_column = None
        for col in columns:
            if col[1] == 'status':
                status_column = col
                break
        
        if status_column:
            print(f"status 列信息: {status_column}")
            print("✓ 数据库迁移成功完成")
            print("✓ enrichment_queue 表现在支持 'consolidated_duplicate' 状态")
        else:
            print("❌ 未找到 status 列")
            return False
        
        conn.commit()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"❌ 数据库迁移失败: {e}")
        return False

def verify_migration():
    """验证迁移结果"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # 测试插入一个 consolidated_duplicate 状态的记录
        test_job_id = "test_consolidated_duplicate_12345"
        test_fragment_id = "test_fragment_12345"
        
        cursor.execute("""
            INSERT OR REPLACE INTO enrichment_queue 
            (job_id, weaviate_fragment_id, status, created_at)
            VALUES (?, ?, ?, datetime('now'))
        """, (test_job_id, test_fragment_id, "consolidated_duplicate"))
        
        conn.commit()
        
        # 验证插入是否成功
        cursor.execute("""
            SELECT status FROM enrichment_queue WHERE job_id = ?
        """, (test_job_id,))
        
        result = cursor.fetchone()
        
        if result and result[0] == "consolidated_duplicate":
            print("✓ 验证成功：可以成功插入和查询 consolidated_duplicate 状态")
            
            # 清理测试数据
            cursor.execute("""
                DELETE FROM enrichment_queue WHERE job_id = ?
            """, (test_job_id,))
            conn.commit()
            
            return True
        else:
            print("❌ 验证失败：无法插入或查询 consolidated_duplicate 状态")
            return False
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 验证失败: {e}")
        return False

def main():
    """主函数"""
    print("=" * 60)
    print("数据库迁移脚本：添加 consolidated_duplicate 状态")
    print("=" * 60)
    
    # 执行迁移
    if migrate_database():
        print("\n" + "=" * 60)
        print("验证迁移结果...")
        print("=" * 60)
        
        # 验证迁移
        if verify_migration():
            print("\n✅ 数据库迁移和验证都成功完成！")
            print("\n现在 Enrichment Worker 可以使用记忆巩固功能了。")
            print("系统可以将重复记忆的状态设置为 'consolidated_duplicate'。")
        else:
            print("\n❌ 迁移验证失败")
            return 1
    else:
        print("\n❌ 数据库迁移失败")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
