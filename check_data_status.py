import sqlite3
import os

def check_data_status():
    """检查当前数据状态"""
    print("=== Project Genesis 数据状态检查 ===")
    
    # 检查 SQLite DB (KB-1)
    if os.path.exists('persona.db'):
        try:
            conn = sqlite3.connect('persona.db')
            cursor = conn.cursor()
            
            # 检查 enrichment_queue 表
            cursor.execute('SELECT COUNT(*) FROM enrichment_queue')
            total_jobs = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM enrichment_queue WHERE status = "pending"')
            pending_jobs = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM enrichment_queue WHERE status = "complete"')
            complete_jobs = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM enrichment_queue WHERE status = "failed"')
            failed_jobs = cursor.fetchone()[0]
            
            print(f"KB-1 (SQLite) 状态:")
            print(f"  总作业数: {total_jobs}")
            print(f"  待处理: {pending_jobs}")
            print(f"  已完成: {complete_jobs}")
            print(f"  失败: {failed_jobs}")
            
            conn.close()
        except Exception as e:
            print(f"访问 SQLite DB 时出错: {e}")
    else:
        print("persona.db 文件不存在")
    
    # 检查 Weaviate (KB-3) - 简单检查
    try:
        import connectors.vector_db_connector as vector_db_connector
        client = vector_db_connector.get_weaviate_client()
        
        # 尝试获取 schema
        schema = client.schema.get()
        classes = [cls["class"] for cls in schema.get("classes", [])]
        
        if "MemoryFragment" in classes:
            # 尝试获取对象数量
            try:
                result = client.query.aggregate("MemoryFragment").with_meta_count().do()
                fragment_count = result["data"]["Aggregate"]["MemoryFragment"][0]["meta"]["count"]
                print(f"KB-3 (Weaviate) 状态:")
                print(f"  MemoryFragment 数量: {fragment_count}")
            except Exception as e:
                print(f"获取 Weaviate 对象数量时出错: {e}")
        else:
            print("Weaviate 中未找到 MemoryFragment schema")
            
    except Exception as e:
        print(f"连接 Weaviate 时出错: {e}")

if __name__ == "__main__":
    check_data_status()
