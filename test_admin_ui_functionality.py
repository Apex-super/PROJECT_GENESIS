#!/usr/bin/env python3
"""
测试管理界面功能的脚本
验证 API 密钥和策略管理功能是否正常工作
"""

import sqlite3
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入我们的函数
from admin_ui.app import (
    get_sqlite_connection,
    add_api_key,
    delete_api_key,
    get_all_api_keys,
    get_service_names,
    add_api_strategy,
    delete_api_strategy,
    get_all_api_strategies
)

def test_api_key_management():
    """测试 API 密钥管理功能"""
    print("🔑 测试 API 密钥管理功能...")
    
    # 测试添加 API 密钥
    print("  - 测试添加 API 密钥...")
    result = add_api_key("test_service", "test_key_123", "https://api.test.com/v1")
    if result:
        print("    ✅ API 密钥添加成功")
    else:
        print("    ❌ API 密钥添加失败")
        return False
    
    # 测试获取 API 密钥列表
    print("  - 测试获取 API 密钥列表...")
    api_keys = get_all_api_keys()
    if len(api_keys) > 0:
        print(f"    ✅ 获取到 {len(api_keys)} 个 API 密钥")
        print(f"    📋 服务列表: {[key['service_name'] for key in api_keys]}")
    else:
        print("    ❌ 未获取到 API 密钥")
        return False
    
    # 测试获取服务名称列表
    print("  - 测试获取服务名称列表...")
    services = get_service_names()
    if len(services) > 0:
        print(f"    ✅ 获取到 {len(services)} 个服务名称: {services}")
    else:
        print("    ❌ 未获取到服务名称")
        return False
    
    # 测试删除 API 密钥
    print("  - 测试删除 API 密钥...")
    result = delete_api_key("test_service")
    if result:
        print("    ✅ API 密钥删除成功")
    else:
        print("    ❌ API 密钥删除失败")
        return False
    
    return True

def test_api_strategy_management():
    """测试 API 策略管理功能"""
    print("\n📋 测试 API 策略管理功能...")
    
    # 首先添加一个测试 API 密钥（策略需要引用存在的服务）
    print("  - 准备测试环境：添加测试 API 密钥...")
    add_api_key("test_service_for_strategy", "test_key_456", "https://api.test.com/v1")
    
    # 测试添加 API 策略
    print("  - 测试添加 API 策略...")
    result = add_api_strategy("test_task", "test_service_for_strategy", "test_model", 5)
    if result:
        print("    ✅ API 策略添加成功")
    else:
        print("    ❌ API 策略添加失败")
        return False
    
    # 测试获取 API 策略列表
    print("  - 测试获取 API 策略列表...")
    strategies = get_all_api_strategies()
    if len(strategies) > 0:
        print(f"    ✅ 获取到 {len(strategies)} 个 API 策略")
        for strategy in strategies:
            print(f"    📋 策略: {strategy['task_name']} -> {strategy['service_name']} ({strategy['model_id']})")
    else:
        print("    ❌ 未获取到 API 策略")
        return False
    
    # 测试删除 API 策略
    print("  - 测试删除 API 策略...")
    result = delete_api_strategy("test_task")
    if result:
        print("    ✅ API 策略删除成功")
    else:
        print("    ❌ API 策略删除失败")
        return False
    
    # 清理测试数据
    delete_api_key("test_service_for_strategy")
    
    return True

def test_database_connection():
    """测试数据库连接"""
    print("🗄️ 测试数据库连接...")
    
    conn = get_sqlite_connection()
    if conn:
        print("  ✅ 数据库连接成功")
        
        # 测试查询表是否存在
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            table_names = [table[0] for table in tables]
            print(f"  📋 数据库表: {table_names}")
            
            # 检查必要的表是否存在
            required_tables = ['api_keys', 'api_tiering_strategy']
            missing_tables = [table for table in required_tables if table not in table_names]
            
            if missing_tables:
                print(f"  ❌ 缺少必要的表: {missing_tables}")
                return False
            else:
                print("  ✅ 所有必要表都存在")
                
        except Exception as e:
            print(f"  ❌ 查询表失败: {e}")
            return False
        finally:
            conn.close()
        
        return True
    else:
        print("  ❌ 数据库连接失败")
        return False

def main():
    """主测试函数"""
    print("🚀 开始测试 Project Genesis 管理界面功能\n")
    
    # 测试数据库连接
    if not test_database_connection():
        print("\n❌ 数据库连接测试失败，停止测试")
        return False
    
    # 测试 API 密钥管理
    if not test_api_key_management():
        print("\n❌ API 密钥管理测试失败")
        return False
    
    # 测试 API 策略管理
    if not test_api_strategy_management():
        print("\n❌ API 策略管理测试失败")
        return False
    
    print("\n🎉 所有测试通过！管理界面功能正常工作。")
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
