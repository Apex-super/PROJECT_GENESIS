#!/usr/bin/env python3
"""
设置重排序服务的数据库配置

此脚本在 persona.db 的 api_keys 表中添加重排序 LLM 服务的配置，
确保 Orchestrator 可以通过 Security Proxy 安全地调用重排序服务。
"""

import sqlite3
import os
from pathlib import Path

def setup_reranking_config():
    """在数据库中设置重排序服务的配置"""
    
    # 数据库路径
    db_path = Path("database/persona.db")
    
    # 确保数据库目录存在
    db_path.parent.mkdir(exist_ok=True)
    
    try:
        # 连接数据库
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 创建 api_keys 表（如果不存在）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_name TEXT UNIQUE NOT NULL,
                api_key TEXT NOT NULL,
                target_url TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 插入重排序服务配置
        rerank_config = {
            'service_name': 'rerank_llm',
            'api_key': os.getenv('RERANK_LLM_API_KEY', 'your-rerank-llm-api-key-here'),
            'target_url': os.getenv('RERANK_LLM_BASE_URL', 'https://api.openai.com')
        }
        
        # 使用 INSERT OR REPLACE 确保配置可以更新
        cursor.execute('''
            INSERT OR REPLACE INTO api_keys (service_name, api_key, target_url)
            VALUES (?, ?, ?)
        ''', (
            rerank_config['service_name'],
            rerank_config['api_key'],
            rerank_config['target_url']
        ))
        
        # 提交更改
        conn.commit()
        
        print(f"✅ 重排序服务配置已成功添加到数据库:")
        print(f"   服务名称: {rerank_config['service_name']}")
        print(f"   目标URL: {rerank_config['target_url']}")
        print(f"   API密钥: {'*' * 20}{rerank_config['api_key'][-4:] if len(rerank_config['api_key']) > 4 else rerank_config['api_key']}")
        
        # 验证配置
        cursor.execute('SELECT service_name, target_url FROM api_keys WHERE service_name = ?', 
                      (rerank_config['service_name'],))
        result = cursor.fetchone()
        
        if result:
            print(f"✅ 配置验证成功: {result}")
        else:
            print("❌ 配置验证失败")
        
    except sqlite3.Error as e:
        print(f"❌ 数据库错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 配置错误: {e}")
        return False
    finally:
        if conn:
            conn.close()
    
    return True

def create_env_example():
    """创建环境变量示例文件"""
    
    env_example_content = """# 重排序服务配置
# 请将以下配置添加到您的 .env 文件中

# OpenAI 兼容的重排序 LLM API 密钥
RERANK_LLM_API_KEY=your-openai-api-key-here

# 重排序 LLM 服务的基础 URL
RERANK_LLM_BASE_URL=https://api.openai.com

# Security Proxy 配置
SECURITY_PROXY_PORT=8001
"""
    
    env_example_path = Path(".env.reranking.example")
    
    try:
        with open(env_example_path, 'w', encoding='utf-8') as f:
            f.write(env_example_content)
        
        print(f"✅ 环境变量示例文件已创建: {env_example_path}")
        print("请复制此文件为 .env 并填入您的实际 API 密钥")
        
    except Exception as e:
        print(f"❌ 创建环境变量示例文件失败: {e}")

if __name__ == "__main__":
    print("🚀 开始设置重排序服务配置...")
    
    # 创建环境变量示例
    create_env_example()
    
    # 设置数据库配置
    if setup_reranking_config():
        print("\n✨ 重排序服务配置完成!")
        print("\n📋 下一步操作:")
        print("1. 复制 .env.reranking.example 为 .env")
        print("2. 在 .env 中填入您的实际 API 密钥")
        print("3. 确保 Security Proxy 服务运行在配置的端口上")
        print("4. 重启 Orchestrator 服务以应用新配置")
    else:
        print("\n❌ 配置设置失败，请检查错误信息并重试")
