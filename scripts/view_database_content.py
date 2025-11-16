#!/usr/bin/env python3
"""
查看数据库完整内容的脚本
显示 persona.db 中所有表的详细信息
"""

import sqlite3
from datetime import datetime

def format_timestamp(timestamp_str):
    """格式化时间戳"""
    if not timestamp_str:
        return "N/A"
    try:
        # 尝试解析ISO格式时间戳
        if 'T' in timestamp_str:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            return dt.strftime('%Y-%m-%d %H:%M:%S')
        else:
            return timestamp_str
    except:
        return timestamp_str

def view_enrichment_queue():
    """查看 enrichment_queue 表"""
    print("🔍 ENRICHMENT_QUEUE 表内容:")
    print("=" * 80)
    
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        # 获取所有记录
        cursor.execute("""
            SELECT job_id, weaviate_fragment_id, status, created_at, 
                   last_attempt_at, error_message
            FROM enrichment_queue 
            ORDER BY created_at DESC
        """)
        
        records = cursor.fetchall()
        
        if not records:
            print("📭 表中没有记录")
            return
        
        # 打印表头
        print(f"{'Job ID':<36} {'Fragment ID':<36} {'Status':<12} {'Created':<20} {'Attempted':<20}")
        print("-" * 120)
        
        # 打印每条记录
        for record in records:
            job_id, fragment_id, status, created_at, last_attempt_at, error_msg = record
            
            created_str = format_timestamp(created_at)
            attempted_str = format_timestamp(last_attempt_at)
            
            print(f"{job_id:<36} {fragment_id:<36} {status:<12} {created_str:<20} {attempted_str:<20}")
            
            if error_msg:
                print(f"    ❌ 错误: {error_msg}")
        
        print(f"\n📊 总计: {len(records)} 条记录")
        
        # 统计状态
        cursor.execute("SELECT status, COUNT(*) FROM enrichment_queue GROUP BY status")
        status_stats = cursor.fetchall()
        print("📈 状态统计:")
        for status, count in status_stats:
            print(f"   {status}: {count}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 查询 enrichment_queue 失败: {e}")

def view_api_keys():
    """查看 api_keys 表"""
    print("\n🔑 API_KEYS 表内容:")
    print("=" * 80)
    
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT service_name, api_key, target_url
            FROM api_keys 
            ORDER BY service_name
        """)
        
        records = cursor.fetchall()
        
        if not records:
            print("📭 表中没有记录")
            return
        
        # 打印表头
        print(f"{'Service Name':<20} {'API Key':<30} {'Target URL':<40}")
        print("-" * 100)
        
        # 打印每条记录
        for record in records:
            service_name, api_key, target_url = record
            
            # 隐藏API密钥的大部分内容
            masked_key = api_key[:8] + "..." + api_key[-4:] if api_key else "N/A"
            
            print(f"{service_name:<20} {masked_key:<30} {target_url or 'N/A':<40}")
        
        print(f"\n📊 总计: {len(records)} 条API密钥")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 查询 api_keys 失败: {e}")

def view_api_tiering_strategy():
    """查看 api_tiering_strategy 表"""
    print("\n🎯 API_TIERING_STRATEGY 表内容:")
    print("=" * 80)
    
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT task_name, service_name, model_id, priority
            FROM api_tiering_strategy 
            ORDER BY priority ASC, task_name
        """)
        
        records = cursor.fetchall()
        
        if not records:
            print("📭 表中没有记录")
            return
        
        # 打印表头
        print(f"{'Task Name':<25} {'Service':<15} {'Model':<25} {'Priority':<10}")
        print("-" * 80)
        
        # 打印每条记录
        for record in records:
            task_name, service_name, model_id, priority = record
            
            print(f"{task_name or 'N/A':<25} {service_name or 'N/A':<15} {model_id or 'N/A':<25} {priority or 'N/A':<10}")
        
        print(f"\n📊 总计: {len(records)} 条策略")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 查询 api_tiering_strategy 失败: {e}")

def view_dead_letter_queue():
    """查看 dead_letter_queue 表"""
    print("\n💀 DEAD_LETTER_QUEUE 表内容:")
    print("=" * 80)
    
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        # 先检查表结构
        cursor.execute("PRAGMA table_info(dead_letter_queue)")
        columns = cursor.fetchall()
        
        if not columns:
            print("📭 表不存在或无法访问")
            return
        
        # 获取所有记录
        cursor.execute(f"""
            SELECT {', '.join([col[1] for col in columns])}
            FROM dead_letter_queue 
            ORDER BY rowid DESC
            LIMIT 10
        """)
        
        records = cursor.fetchall()
        
        if not records:
            print("📭 表中没有记录")
            return
        
        # 打印表头
        column_names = [col[1] for col in columns]
        print(f"{' | '.join([name[:15].ljust(15) for name in column_names])}")
        print("-" * (len(column_names) * 18))
        
        # 打印每条记录
        for record in records:
            formatted_values = []
            for i, value in enumerate(record):
                if isinstance(value, str) and len(value) > 15:
                    formatted_values.append(value[:12] + "...")
                else:
                    formatted_values.append(str(value)[:15] if value else "N/A")
            print(f"{' | '.join([val.ljust(15) for val in formatted_values])}")
        
        print(f"\n📊 总计: {len(records)} 条记录 (显示前10条)")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 查询 dead_letter_queue 失败: {e}")

def view_all_tables():
    """查看所有表的基本信息"""
    print("📋 数据库表结构概览:")
    print("=" * 50)
    
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        # 获取所有表名
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print("📁 数据库中的表:")
        for table in tables:
            table_name = table[0]
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"   📄 {table_name}: {count} 条记录")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ 获取表信息失败: {e}")

def main():
    """主函数"""
    print("🗃️  Project Genesis 数据库完整内容查看器")
    print("=" * 60)
    print(f"⏰ 查看时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # 查看所有表概览
    view_all_tables()
    
    # 查看各个表的详细内容
    view_enrichment_queue()
    view_api_keys()
    view_api_tiering_strategy()
    view_dead_letter_queue()
    
    print("\n" + "=" * 60)
    print("✅ 数据库内容查看完成")

if __name__ == "__main__":
    main()
