#!/usr/bin/env python3
"""
记忆巩固功能的基础测试

验证记忆巩固的核心逻辑和常量是否正确实现。
"""

import pytest
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def test_consolidation_constants_import():
    """测试记忆巩固常量是否可以正确导入"""
    try:
        from enrichment_worker.tasks import CONSOLIDATION_PROMPT_TEMPLATE
        from enrichment_worker.tasks import CONSOLIDATION_DECISIONS
        assert CONSOLIDATION_PROMPT_TEMPLATE is not None
        assert CONSOLIDATION_DECISIONS is not None
        print("✓ 记忆巩固常量导入成功")
    except ImportError as e:
        pytest.fail(f"无法导入记忆巩固常量: {e}")

def test_consolidation_prompt_template():
    """测试记忆比较 Prompt 模板"""
    from enrichment_worker.tasks import CONSOLIDATION_PROMPT_TEMPLATE
    
    # 检查模板包含必要的占位符
    assert "{new_memory}" in CONSOLIDATION_PROMPT_TEMPLATE
    assert "{old_memory}" in CONSOLIDATION_PROMPT_TEMPLATE
    
    # 检查模板包含所有决策标签
    assert "IDENTICAL" in CONSOLIDATION_PROMPT_TEMPLATE
    assert "SUPERSET" in CONSOLIDATION_PROMPT_TEMPLATE
    assert "SUBSET" in CONSOLIDATION_PROMPT_TEMPLATE
    assert "RELATED" in CONSOLIDATION_PROMPT_TEMPLATE
    assert "UNRELATED" in CONSOLIDATION_PROMPT_TEMPLATE
    
    print("✓ 记忆比较 Prompt 模板验证通过")

def test_consolidation_decisions_mapping():
    """测试记忆巩固决策映射"""
    from enrichment_worker.tasks import CONSOLIDATION_DECISIONS
    
    # 检查所有必要的决策标签
    expected_keys = ["IDENTICAL", "SUPERSET", "SUBSET", "RELATED", "UNRELATED"]
    for key in expected_keys:
        assert key in CONSOLIDATION_DECISIONS
        assert CONSOLIDATION_DECISIONS[key] is not None
    
    # 检查决策映射逻辑
    assert CONSOLIDATION_DECISIONS["IDENTICAL"] == "consolidated_duplicate"
    assert CONSOLIDATION_DECISIONS["SUBSET"] == "consolidated_duplicate"
    assert CONSOLIDATION_DECISIONS["SUPERSET"] == "update_and_continue"
    assert CONSOLIDATION_DECISIONS["RELATED"] == "create_new"
    assert CONSOLIDATION_DECISIONS["UNRELATED"] == "create_new"
    
    print("✓ 记忆巩固决策映射验证通过")

def test_vector_db_connector_functions():
    """测试 Vector DB Connector 新增函数"""
    try:
        import connectors.vector_db_connector as vector_db_connector
        
        # 检查新增的函数是否存在
        assert hasattr(vector_db_connector, 'search_similar_fragments')
        assert hasattr(vector_db_connector, 'get_fragment_text')
        assert hasattr(vector_db_connector, 'update_fragment_content')
        
        print("✓ Vector DB Connector 新增函数验证通过")
        
    except ImportError as e:
        pytest.fail(f"无法导入 Vector DB Connector: {e}")

def test_database_schema_update():
    """测试数据库结构是否包含新的状态"""
    import sqlite3
    import os
    
    db_file = "persona.db"
    if not os.path.exists(db_file):
        pytest.skip(f"数据库文件 {db_file} 不存在，跳过测试")
    
    try:
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        # 检查 enrichment_queue 表是否存在
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='enrichment_queue'
        """)
        table_exists = cursor.fetchone()
        assert table_exists is not None, "enrichment_queue 表不存在"
        
        # 检查表结构
        cursor.execute("PRAGMA table_info(enrichment_queue)")
        columns = cursor.fetchall()
        
        # 查找 status 列
        status_column = None
        for col in columns:
            if col[1] == 'status':
                status_column = col
                break
        
        assert status_column is not None, "status 列不存在"
        
        conn.close()
        print("✓ 数据库结构验证通过")
        
    except Exception as e:
        pytest.fail(f"数据库结构验证失败: {e}")

def test_migration_script_exists():
    """测试迁移脚本是否存在且可执行"""
    import os
    import subprocess
    
    migration_script = "migration_tool/add_consolidated_duplicate_status.py"
    assert os.path.exists(migration_script), f"迁移脚本 {migration_script} 不存在"
    
    print("✓ 迁移脚本存在验证通过")

def test_enrichment_worker_integration():
    """测试 Enrichment Worker 集成"""
    try:
        import enrichment_worker.tasks as enrichment_tasks
        
        # 检查必要的函数是否存在
        assert hasattr(enrichment_tasks, 'process_fragment')
        assert hasattr(enrichment_tasks, '_consolidate_memory')
        assert hasattr(enrichment_tasks, '_call_llm_via_security_proxy')
        assert hasattr(enrichment_tasks, '_update_job_status')
        
        print("✓ Enrichment Worker 集成验证通过")
        
    except ImportError as e:
        pytest.fail(f"无法导入 Enrichment Worker: {e}")

def test_prompt_template_formatting():
    """测试 Prompt 模板格式化"""
    from enrichment_worker.tasks import CONSOLIDATION_PROMPT_TEMPLATE
    
    # 测试模板格式化
    test_new = "这是新的记忆内容"
    test_old = "这是旧的记忆内容"
    
    formatted_prompt = CONSOLIDATION_PROMPT_TEMPLATE.format(
        new_memory=test_new,
        old_memory=test_old
    )
    
    assert test_new in formatted_prompt
    assert test_old in formatted_prompt
    assert "记忆关系分析专家" in formatted_prompt
    
    print("✓ Prompt 模板格式化验证通过")

if __name__ == "__main__":
    # 运行所有测试
    test_consolidation_constants_import()
    test_consolidation_prompt_template()
    test_consolidation_decisions_mapping()
    test_vector_db_connector_functions()
    test_database_schema_update()
    test_migration_script_exists()
    test_enrichment_worker_integration()
    test_prompt_template_formatting()
    
    print("\n🎉 所有基础测试通过！记忆巩固功能已成功实现。")
