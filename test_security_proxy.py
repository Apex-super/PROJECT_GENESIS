# test_security_proxy.py
import os
import pytest
import importlib
from fastapi.testclient import TestClient

# 动态创建目录以进行导入
if not os.path.exists("security_proxy"):
    os.makedirs("security_proxy")
    with open("security_proxy/__init__.py", "w") as f:
        pass

# 确保文件存在以便导入
if not os.path.exists("security_proxy/main.py"):
    with open("security_proxy/main.py", "w") as f:
        f.write("# Placeholder to allow import\nfrom fastapi import FastAPI\napp=FastAPI()\n")

try:
    proxy_main = importlib.import_module("security_proxy.main")
    app = proxy_main.app
    client = TestClient(app)
except ImportError:
    pytest.fail("Could not import security_proxy.main")

def test_module_and_app_exist():
    """测试模块和 FastAPI app 实例是否存在"""
    assert proxy_main is not None
    assert app is not None

def test_pydantic_model_exists():
    """测试 (Task 10) ProxyRequest 模型是否存在"""
    assert hasattr(proxy_main, "ProxyRequest")
    ProxyRequest = proxy_main.ProxyRequest
    # 测试模型
    data = {"endpoint_path": "/test", "payload": {"key": "value"}}
    model_instance = ProxyRequest(**data)
    assert model_instance.endpoint_path == "/test"
    assert model_instance.payload["key"] == "value"

def test_function_stubs_exist():
    """测试 (Tasks 12, 13, 14) 辅助函数存根是否存在"""
    assert hasattr(proxy_main, "_get_service_credentials")
    assert hasattr(proxy_main, "_scrub_pii_from_payload")
    assert hasattr(proxy_main, "_make_external_request")

def test_endpoint_exists():
    """测试 (Task 11) /proxy/v1/{service_name} 端点是否已注册"""
    # 查找注册的路由
    found = False
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            if route.path == "/proxy/v1/{service_name}" and "POST" in route.methods:
                found = True
                break
    assert found, "Endpoint POST /proxy/v1/{service_name} not found."

def test_endpoint_stub_call():
    """测试调用端点存根 (它应该返回错误，因为数据库不存在)"""
    response = client.post("/proxy/v1/test-service", json={
        "endpoint_path": "/chat",
        "payload": {"message": "hello"}
    })
    # 由于数据库文件不存在，应该返回 500 错误
    assert response.status_code == 500
    response_data = response.json()
    assert "detail" in response_data
    assert "errorCode" in response_data["detail"]

def test_pii_scrubbing_function():
    """测试 PII 清理功能是否正确工作"""
    # 测试邮箱清理
    test_payload = {
        "user_info": {
            "email": "test@example.com",
            "name": "John Doe",
            "contact": "john@test.org"
        },
        "metadata": ["user123@example.com", "some other data"],
        "timestamp": "2023-12-01T10:30:00Z"
    }
    
    result = proxy_main._scrub_pii_from_payload(test_payload)
    
    # 验证邮箱被清理
    assert result["user_info"]["email"] == "[REDACTED]"
    assert result["user_info"]["contact"] == "[REDACTED]"
    assert result["metadata"][0] == "[REDACTED]"
    # 验证非邮箱数据保持不变
    assert result["user_info"]["name"] == "John Doe"
    assert result["metadata"][1] == "some other data"

def test_uuid_scrubbing_function():
    """测试 UUID 清理功能"""
    test_payload = {
        "session_id": "550e8400-e29b-41d4-a716-446655440000",
        "user_data": "some data",
        "nested": {
            "correlation_id": "123e4567-e89b-12d3-a456-426614174000"
        }
    }
    
    result = proxy_main._scrub_pii_from_payload(test_payload)
    
    # 验证 UUID 被清理
    assert result["session_id"] == "[REDACTED]"
    assert result["nested"]["correlation_id"] == "[REDACTED]"
    # 验证非 UUID 数据保持不变
    assert result["user_data"] == "some data"

def test_iso8601_scrubbing_function():
    """测试 ISO 8601 时间戳清理功能"""
    test_payload = {
        "created_at": "2023-12-01T10:30:00Z",
        "updated_at": "2023-12-01T15:45:30.123+08:00",
        "description": "Created on 2023-12-01T10:30:00Z"
    }
    
    result = proxy_main._scrub_pii_from_payload(test_payload)
    
    # 验证 ISO 8601 时间戳被清理
    assert result["created_at"] == "[REDACTED]"
    assert result["updated_at"] == "[REDACTED]"
    assert result["description"] == "Created on [REDACTED]"
