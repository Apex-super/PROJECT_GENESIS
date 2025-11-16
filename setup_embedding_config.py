#!/usr/bin/env python3
"""
配置嵌入服务脚本
此脚本在 persona.db 的 api_keys 表中添加嵌入服务的配置，
确保 Orchestrator 可以通过 Security Proxy 安全地调用嵌入服务来生成语义哈希。
"""

import sqlite3
import hashlib
from pathlib import Path
from typing import Dict, Any

# 嵌入服务配置
EMBEDDING_CONFIG = {
    'service_name': 'embedding_service',
    'api_key': 'your_embedding_api_key_here',  # 需要替换为实际的 API 密钥
    'target_url': 'https://api.openai.com/v1',  # 示例：OpenAI 的嵌入服务
    'tier_priority': 1
}

def setup_embedding_service():
    """在 persona.db 中配置嵌入服务"""
    
    # 数据库路径
    db_path = Path("database/persona.db")
    
    print("🔧 开始配置嵌入服务...")
    
    try:
        # 确保数据库目录存在
        db_path.parent.mkdir(exist_ok=True)
        
        # 连接数据库
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 创建 api_keys 表（如果不存在）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS api_keys (
                service_name TEXT PRIMARY KEY NOT NULL,
                api_key TEXT NOT NULL,
                target_url TEXT NOT NULL,
                tier_priority INTEGER DEFAULT 3,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 插入或更新嵌入服务配置
        cursor.execute('''
            INSERT OR REPLACE INTO api_keys (service_name, api_key, target_url)
            VALUES (?, ?, ?)
        ''', (
            EMBEDDING_CONFIG['service_name'],
            EMBEDDING_CONFIG['api_key'],
            EMBEDDING_CONFIG['target_url']
        ))
        
        # 提交事务
        conn.commit()
        print(f"✅ 成功配置嵌入服务: {EMBEDDING_CONFIG['service_name']}")
        
        # 验证配置
        cursor.execute('SELECT service_name, target_url FROM api_keys WHERE service_name = ?',
                      (EMBEDDING_CONFIG['service_name'],))
        result = cursor.fetchone()
        
        if result:
            service_name, target_url = result
            print(f"📋 验证配置:")
            print(f"   服务名称: {service_name}")
            print(f"   目标URL: {target_url}")
        else:
            raise Exception("配置验证失败")
            
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ 配置嵌入服务失败: {e}")
        return False

def test_embedding_config():
    """测试嵌入服务配置是否正确"""
    
    db_path = Path("database/persona.db")
    
    if not db_path.exists():
        print("❌ 数据库文件不存在")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查 api_keys 表和配置
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='api_keys'
        """)
        
        if cursor.fetchone():
            print("✅ api_keys 表存在")
            
            # 检查嵌入服务配置
            cursor.execute("""
                SELECT service_name, target_url 
                FROM api_keys 
                WHERE service_name = 'embedding_service'
            """)
            
            result = cursor.fetchone()
            if result:
                service_name, target_url = result
                print(f"✅ 嵌入服务配置存在:")
                print(f"   服务名称: {service_name}")
                print(f"   目标URL: {target_url}")
                return True
            else:
                print("❌ 嵌入服务配置不存在")
                return False
        else:
            print("❌ api_keys 表不存在")
            return False
            
        conn.close()
        
    except Exception as e:
        print(f"❌ 测试嵌入服务配置失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 开始配置嵌入服务...")
    
    # 配置嵌入服务
    if setup_embedding_service():
        print("✅ 嵌入服务配置完成")
        
        # 测试配置
        if test_embedding_config():
            print("✅ 嵌入服务配置验证成功")
            print("\n📝 下一步:")
            print("1. 请更新 API 密钥为实际的嵌入服务密钥")
            print("2. 确保 Security Proxy 正在运行")
            print("3. 运行图谱查询优化和缓存机制实现")
        else:
            print("❌ 嵌入服务配置验证失败")
    else:
        print("❌ 嵌入服务配置失败")

if __name__ == "__main__":
    main()
