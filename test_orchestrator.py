# test_orchestrator.py
import os
import pytest
import importlib
from fastapi.testclient import TestClient

# 动态创建目录以进行导入
if not os.path.exists("orchestrator"):
    os.makedirs("orchestrator")
    with open("orchestrator/__init__.py", "w") as f:
        pass

# 模拟连接器
class MockConnector:
    pass

import sys
sys.modules['connectors.vector_db_connector'] = MockConnector()
sys.modules['connectors.graph_db_connector'] = MockConnector()

try:
    orchestrator_main = importlib.import_module("orchestrator.main")
    app = orchestrator_main.app
    client = TestClient(app)
except ImportError as e:
    pytest.fail(f"Could not import orchestrator.main: {e}")

def test_module_and_app_exist():
    """测试模块和 FastAPI app 实例是否存在"""
    assert orchestrator_main is not None
    assert app is not None

def test_pydantic_model_exists():
    """测试 (Task 21) InsightQuery 模型是否存在"""
    assert hasattr(orchestrator_main, "InsightQuery")
    InsightQuery = orchestrator_main.InsightQuery
    # 测试模型
    data = {"query_text": "hello", "force_regenerate": True}
    model_instance = InsightQuery(**data)
    assert model_instance.query_text == "hello"
    assert model_instance.force_regenerate is True

def test_all_helper_function_stubs_exist():
    """测试 (Tasks 23-28) 所有辅助函数存根是否存在"""
    assert hasattr(orchestrator_main, "_run_query_analyzer")
    assert hasattr(orchestrator_main, "_check_insight_cache")
    assert hasattr(orchestrator_main, "_execute_phase_1_retrieval")
    assert hasattr(orchestrator_main, "_build_working_memory_payload")
    assert hasattr(orchestrator_main, "_execute_phase_2_synthesis")
    assert hasattr(orchestrator_main, "_cache_insight_in_neo4j")

def test_endpoint_exists():
    """测试 (Task 22) /query/v1/insight 端点是否已注册"""
    found = False
    for route in app.routes:
        if route.path == "/query/v1/insight" and "POST" in getattr(route, 'methods', []):
            found = True
            break
    assert found, "Endpoint POST /query/v1/insight not found."

def test_endpoint_stub_call():
    """测试调用端点存根 (它应该返回 200 OK，因为存根是 'pass')"""
    response = client.post("/query/v1/insight", json={
        "query_text": "Why do I feel stuck?"
    })
    # 一个空的 'pass' 端点在 FastAPI 中会返回 200 OK 和 null body
    assert response.status_code == 200
    assert response.json() is None
