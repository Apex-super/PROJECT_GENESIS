# test_enrichment_worker.py
import os
import pytest
import importlib

# 动态创建目录以进行导入
if not os.path.exists("enrichment_worker"):
    os.makedirs("enrichment_worker")
    with open("enrichment_worker/__init__.py", "w") as f:
        pass

# 确保文件存在以便导入
if not os.path.exists("enrichment_worker/tasks.py"):
    with open("enrichment_worker/tasks.py", "w") as f:
        f.write("# Placeholder to allow import\nfrom celery import Celery\napp=Celery()\n")

# 模拟连接器
class MockConnector:
    pass

import sys
sys.modules['connectors.vector_db_connector'] = MockConnector()
sys.modules['connectors.graph_db_connector'] = MockConnector()

try:
    enrichment_tasks = importlib.import_module("enrichment_worker.tasks")
    app = enrichment_tasks.app
except ImportError as e:
    pytest.fail(f"Could not import enrichment_worker.tasks: {e}")

def test_module_and_app_exist():
    """测试模块和 Celery app 实例是否存在"""
    assert enrichment_tasks is not None
    assert app is not None
    assert app.main == 'enrichment_worker'

def test_main_task_registered():
    """测试 (Task 16) 'process_fragment' 任务是否已注册"""
    assert "enrichment_worker.process_fragment" in app.tasks
    task = app.tasks["enrichment_worker.process_fragment"]
    assert task.name == "enrichment_worker.process_fragment"

def test_helper_function_stubs_exist():
    """测试 (Tasks 17, 18, 19, 20) 辅助函数存根是否存在"""
    assert hasattr(enrichment_tasks, "_get_fragment_text")
    assert hasattr(enrichment_tasks, "_call_enrichment_apis")
    assert hasattr(enrichment_tasks, "_update_weaviate_vectors")
    assert hasattr(enrichment_tasks, "_update_neo4j_graph")
    # New memory consolidation functions
    assert hasattr(enrichment_tasks, "_call_llm_via_security_proxy")
    assert hasattr(enrichment_tasks, "_update_job_status")
    assert hasattr(enrichment_tasks, "_consolidate_memory")

def test_memory_consolidation_constants_exist():
    """测试记忆巩固相关常量是否存在"""
    assert hasattr(enrichment_tasks, "CONSOLIDATION_PROMPT_TEMPLATE")
    assert hasattr(enrichment_tasks, "CONSOLIDATION_DECISIONS")
    
    # Test that the template contains expected placeholders
    template = enrichment_tasks.CONSOLIDATION_PROMPT_TEMPLATE
    assert "{new_memory}" in template
    assert "{old_memory}" in template
    assert "IDENTICAL" in template
    assert "SUPERSET" in template
    assert "SUBSET" in template
    assert "RELATED" in template
    assert "UNRELATED" in template
    
    # Test that decisions mapping contains expected keys
    decisions = enrichment_tasks.CONSOLIDATION_DECISIONS
    assert "IDENTICAL" in decisions
    assert "SUPERSET" in decisions
    assert "SUBSET" in decisions
    assert "RELATED" in decisions
    assert "UNRELATED" in decisions
    assert decisions["IDENTICAL"] == "consolidated_duplicate"
    assert decisions["SUPERSET"] == "update_and_continue"

def test_call_enrichment_apis_docstring():
    """测试 (Task 18) 契约是否在 docstring 中"""
    docstring = enrichment_tasks._call_enrichment_apis.__doc__
    assert "ContentVector" in docstring
    assert "EmotionalResonanceVector" in docstring
    assert "Entities (NER)" in docstring
    assert "Security Proxy" in docstring

def test_update_connectors_docstrings():
    """测试 (Tasks 19, 20) 存根是否引用了正确的连接器"""
    vectors_doc = enrichment_tasks._update_weaviate_vectors.__doc__
    assert "vector_db_connector" in vectors_doc
    
    graph_doc = enrichment_tasks._update_neo4j_graph.__doc__
    assert "graph_db_connector" in graph_doc
