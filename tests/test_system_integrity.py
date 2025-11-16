# -*- coding: utf-8 -*-
"""
系统完整性测试 - Project Genesis

此测试文件执行全项目结构完整性验证，确保所有模块可以成功导入，
并且关键应用实例已正确初始化。

测试范围：
1. 验证所有8个模块的可导入性
2. 检查关键应用实例的存在性
3. 确认项目结构完整性

注意：此测试仅验证导入和语法正确性，不执行任何业务逻辑。
"""

import pytest


def test_project_structure_and_imports():
    """
    测试项目结构和导入完整性
    
    此函数尝试导入项目中所有的关键模块。如果导入失败，
    测试应立即失败。这验证了模块的可导入性和语法正确性。
    """
    # Module 1: 验证 initialize_config_db
    import initialize_config_db
    
    # Module 2: 验证 vector_db_connector
    import connectors.vector_db_connector
    
    # Module 3: 验证 graph_db_connector
    import connectors.graph_db_connector
    
    # Module 4: 验证 security_proxy
    from security_proxy import main as security_app
    
    # Module 5: 验证 genesis_migration
    import scripts.genesis_migration
    
    # Module 6: 验证 enrichment_worker
    from enrichment_worker import tasks as worker_app
    
    # Module 7: 验证 orchestrator
    from orchestrator import main as orchestrator_app
    
    # Module 8: 验证 admin_ui
    from admin_ui import app as admin_app
    
    # 验证关键应用实例存在性
    # FastAPI应用实例验证
    assert security_app.app is not None, "Security Proxy FastAPI app should not be None"
    assert hasattr(security_app.app, 'title'), "Security Proxy app should be a FastAPI instance"
    
    # Celery应用实例验证
    assert worker_app.app is not None, "Enrichment Worker Celery app should not be None"
    assert hasattr(worker_app.app, 'tasks'), "Worker app should be a Celery instance"
    
    # FastAPI应用实例验证
    assert orchestrator_app.app is not None, "Orchestrator FastAPI app should not be None"
    assert hasattr(orchestrator_app.app, 'title'), "Orchestrator app should be a FastAPI instance"
    
    # Admin UI模块验证（Streamlit应用）
    # 注意：admin_ui是Streamlit应用，不使用app属性模式
    assert admin_app is not None, "Admin UI module should be imported successfully"
    assert hasattr(admin_app, 'main_layout'), "Admin UI should have main_layout function"
    
    # 验证连接器模块的关键功能
    assert hasattr(connectors.vector_db_connector, 'update_fragment_vectors'), \
        "Vector DB connector should have update_fragment_vectors function"
    
    assert hasattr(connectors.graph_db_connector, 'add_enriched_data_to_graph'), \
        "Graph DB connector should have add_enriched_data_to_graph function"
    
    # 验证脚本模块的关键功能
    assert hasattr(scripts.genesis_migration, 'main'), \
        "Genesis migration script should have main function"
    
    # 验证配置数据库模块的关键功能
    assert hasattr(initialize_config_db, 'main'), \
        "Initialize config DB should have main function"


if __name__ == "__main__":
    # 允许直接运行此测试文件
    test_project_structure_and_imports()
    print("✅ 所有系统完整性测试通过！")
