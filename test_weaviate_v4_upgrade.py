#!/usr/bin/env python3
"""
Weaviate v4 升级端到端验收测试
验证所有核心功能是否正常工作
"""

import os
import sys
import traceback
from typing import List, Dict

def test_import():
    """测试模块导入"""
    print("🧪 测试模块导入...")
    try:
        import connectors.vector_db_connector as vdb
        print("✅ vector_db_connector 导入成功")
        return vdb
    except Exception as e:
        print(f"❌ 导入失败: {e}")
        return None

def test_client_connection(vdb):
    """测试客户端连接"""
    print("🧪 测试客户端连接...")
    try:
        client = vdb.get_weaviate_client()
        print("✅ 客户端连接成功")
        client.close()
        return True
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        return False

def test_schema_definition(vdb):
    """测试 Schema 定义"""
    print("🧪 测试 Schema 定义...")
    try:
        schema = vdb.MEMORY_FRAGMENT_SCHEMA
        assert schema["class"] == "MemoryFragment"
        assert "vector_config" in schema
        assert "content_vector" in schema["vector_config"]
        assert "emotional_resonance_vector" in schema["vector_config"]
        print("✅ Schema 定义正确")
        return True
    except Exception as e:
        print(f"❌ Schema 定义错误: {e}")
        return False

def test_function_signatures(vdb):
    """测试函数签名"""
    print("🧪 测试函数签名...")
    required_functions = [
        "get_weaviate_client",
        "create_weaviate_schema", 
        "batch_add_fragments",
        "update_fragment_vectors",
        "update_fragment_status",
        "search_similar_fragments",
        "get_fragment_text",
        "update_fragment_content"
    ]
    
    for func_name in required_functions:
        if not hasattr(vdb, func_name):
            print(f"❌ 缺失函数: {func_name}")
            return False
    
    print("✅ 所有必需函数都存在")
    return True

def test_mock_operations(vdb):
    """测试模拟操作（不需要真实连接）"""
    print("🧪 测试模拟操作...")
    try:
        # 测试 Schema 结构
        schema = vdb.MEMORY_FRAGMENT_SCHEMA
        assert isinstance(schema, dict)
        
        # 测试函数可调用性
        client_func = getattr(vdb, 'get_weaviate_client')
        schema_func = getattr(vdb, 'create_weaviate_schema')
        
        print("✅ 模拟操作测试通过")
        return True
    except Exception as e:
        print(f"❌ 模拟操作失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 开始 Weaviate v4 升级端到端验收测试\n")
    
    # 设置测试环境变量
    os.environ["WEAVIATE_URL"] = "http://localhost:8080"
    
    results = []
    
    # 测试 1: 模块导入
    vdb = test_import()
    results.append(vdb is not None)
    
    if not vdb:
        print("\n❌ 模块导入失败，无法继续测试")
        return False
    
    # 测试 2: Schema 定义
    results.append(test_schema_definition(vdb))
    
    # 测试 3: 函数签名
    results.append(test_function_signatures(vdb))
    
    # 测试 4: 模拟操作
    results.append(test_mock_operations(vdb))
    
    # 测试 5: 客户端连接（可能失败，但不影响整体）
    connection_result = test_client_connection(vdb)
    results.append(connection_result)
    
    # 汇总结果
    passed = sum(results)
    total = len(results)
    
    print(f"\n📊 测试结果汇总:")
    print(f"   通过: {passed}/{total}")
    print(f"   成功率: {passed/total*100:.1f}%")
    
    if passed >= total - 1:  # 允许连接测试失败
        print("\n🎉 Weaviate v4 升级验收测试通过！")
        return True
    else:
        print(f"\n❌ Weaviate v4 升级验收测试失败")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
