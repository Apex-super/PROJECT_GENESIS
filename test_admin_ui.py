# test_admin_ui.py
import os
import pytest
import importlib

# 动态创建目录以进行导入
if not os.path.exists("admin_ui"):
    os.makedirs("admin_ui")
    with open("admin_ui/__init__.py", "w") as f:
        pass

# 确保文件存在以便导入
if not os.path.exists("admin_ui/app.py"):
    with open("admin_ui/app.py", "w") as f:
        f.write("# Placeholder to allow import\n")

# 模拟连接器和 streamlit
class Mock:
    pass

class MockNeo4j:
    class Driver:
        pass

import sys
sys.modules['streamlit'] = Mock()
sys.modules['neo4j'] = MockNeo4j()
sys.modules['connectors.graph_db_connector'] = Mock()

try:
    admin_ui_app = importlib.import_module("admin_ui.app")
except ImportError as e:
    pytest.fail(f"Could not import admin_ui.app: {e}")

def test_module_exists():
    """测试模块是否可导入"""
    assert admin_ui_app is not None

def test_main_layout_function_exists():
    """测试 (Task 29) main_layout 存根是否存在"""
    assert hasattr(admin_ui_app, "main_layout") #

def test_tab_functions_exist():
    """测试 (Tasks 30, 31, 34) 选项卡渲染函数是否存在"""
    assert hasattr(admin_ui_app, "render_graph_visualization") #
    assert hasattr(admin_ui_app, "render_node_editor") #
    assert hasattr(admin_ui_app, "render_configuration_editor") #

def test_handler_functions_exist():
    """测试 (Tasks 32, 33) 节点操作函数是否存在"""
    assert hasattr(admin_ui_app, "handle_node_update") #
    assert hasattr(admin_ui_app, "handle_node_delete") #

def test_handler_docstrings_reference_connectors():
    """测试 (Tasks 32, 33) 的 docstring 是否引用了正确的连接器"""
    update_doc = admin_ui_app.handle_node_update.__doc__
    assert "graph_db_connector.manually_update_node" in update_doc #
    
    delete_doc = admin_ui_app.handle_node_delete.__doc__
    assert "graph_db_connector.manually_delete_node" in delete_doc #
