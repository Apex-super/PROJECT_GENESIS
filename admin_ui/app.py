# File: admin_ui/app.py
import streamlit as st
import sqlite3
import pandas as pd
from neo4j import Driver
from typing import Any, Dict, List, Tuple
import os


# 添加项目根目录到 Python 路径
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import connectors.graph_db_connector as graph_db_connector
from settings import PERSONA_DB_PATH

# 数据库文件路径
DB_FILE = str(PERSONA_DB_PATH)

def get_sqlite_connection() -> sqlite3.Connection:
    """获取 SQLite 数据库连接"""
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row  # 使结果可以按列名访问
        return conn
    except Exception as e:
        st.error(f"无法连接到数据库: {e}")
        return None

def initialize_database():
    """初始化数据库表结构，确保必要的表存在"""
    try:
        # 确保数据库目录存在
        db_dir = os.path.dirname(DB_FILE)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        # 创建 the api_keys 表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS api_keys (
            service_name TEXT PRIMARY KEY,
            api_key TEXT NOT NULL,
            target_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')

        # 创建 the api_policies 表
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS api_policies (
            policy_id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_name TEXT NOT NULL,
            parameter_name TEXT NOT NULL,
            parameter_value TEXT NOT NULL,
            FOREIGN KEY (service_name) REFERENCES api_keys (service_name)
        )
        ''')

        # 启用外键约束
        conn.execute("PRAGMA foreign_keys = ON;")
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"数据库初始化失败: {e}")
        raise e

def init_database_if_not_exists():
    """如果数据库不存在，则初始化它"""
    if not os.path.exists(DB_FILE):
        try:
            import initialize_config_db
            initialize_config_db.main()
            st.success("数据库初始化成功！")
        except Exception as e:
            st.error(f"数据库初始化失败: {e}")

# API 密钥管理函数
def add_api_key(service_name: str, api_key: str, target_url: str) -> bool:
    """添加或更新 API 密钥"""
    conn = get_sqlite_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO api_keys (service_name, api_key, target_url)
            VALUES (?, ?, ?)
        """, (service_name, api_key, target_url))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"添加 API 密钥失败: {e}")
        return False
    finally:
        conn.close()

def delete_api_key(service_name: str) -> bool:
    """删除 API 密钥"""
    conn = get_sqlite_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM api_keys WHERE service_name = ?", (service_name,))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"删除 API 密钥失败: {e}")
        return False
    finally:
        conn.close()

def get_all_api_keys() -> List[Dict]:
    """获取所有 API 密钥（不包含实际的密钥）"""
    conn = get_sqlite_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT service_name, target_url FROM api_keys ORDER BY service_name")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        st.error(f"获取 API 密钥列表失败: {e}")
        return []
    finally:
        conn.close()

def get_service_names() -> List[str]:
    """获取所有可用的服务名称"""
    api_keys = get_all_api_keys()
    return [key['service_name'] for key in api_keys]

# API 策略管理函数
def add_api_strategy(task_name: str, service_name: str, model_id: str, priority: int = 10) -> bool:
    """添加或更新 API 策略"""
    conn = get_sqlite_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO api_tiering_strategy (task_name, service_name, model_id, priority)
            VALUES (?, ?, ?, ?)
        """, (task_name, service_name, model_id, priority))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"添加 API 策略失败: {e}")
        return False
    finally:
        conn.close()

def delete_api_strategy(task_name: str) -> bool:
    """删除 API 策略"""
    conn = get_sqlite_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM api_tiering_strategy WHERE task_name = ?", (task_name,))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"删除 API 策略失败: {e}")
        return False
    finally:
        conn.close()

def get_all_api_strategies() -> List[Dict]:
    """获取所有 API 策略"""
    conn = get_sqlite_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT task_name, service_name, model_id, priority 
            FROM api_tiering_strategy 
            ORDER BY task_name
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        st.error(f"获取 API 策略列表失败: {e}")
        return []
    finally:
        conn.close()

# --- Task 30: Tab 1 Function Stub ---
def render_graph_visualization(neo4j_driver: Driver) -> None: #
    """
    (Milestone 4) Tab 1: Fetches data from Neo4j and uses a
    Streamlit graph component (e.g., agraph) to render the interactive graph.
    """
    st.subheader("Graph Explorer")
    st.write("Graph visualization will be rendered here.")
    pass #

# --- Task 32: Node Update Helper Stub ---
def handle_node_update(neo4j_driver: Driver, node_id: str, new_data: Dict) -> None: #
    """
    Called by 'Update' button. Uses graph_db_connector.manually_update_node.
    Shows a success/error toast.
    
    Logic:
    1. 调用 graph_db_connector.manually_update_node(neo4j_driver, node_id, new_data)
    2. st.toast("Node updated successfully!")
    """
    pass #

# --- Task 33: Node Delete Helper Stub ---
def handle_node_delete(neo4j_driver: Driver, node_id: str) -> None: #
    """
    Called by 'DELETE' button. Uses graph_db_connector.manually_delete_node.
    Shows a success/error toast.
    ADVANCED_LOGIC_WARNING: This is a destructive operation.
    
    Logic:
    1. (显示确认对话框)
    2. 调用 graph_db_connector.manually_delete_node(neo4j_driver, node_id)
    3. st.toast("Node deleted successfully!")
    """
    pass #

# --- Task 31: Tab 2 Function Stub ---
def render_node_editor(neo4j_driver: Driver) -> None: #
    """
    (Milestone 4) Tab 2: Provides search functionality to find a node by
    ID or property. Displays a form with its current properties.
    Includes 'Update' and 'DELETE' buttons.
    """
    st.subheader("Node Editor")
    st.write("Node search, edit forms, and Update/Delete buttons will be here.")
    
    # 存根逻辑:
    # node_id = st.text_input("Search Node by ID")
    # if node_id:
    #   ... (显示表单)
    #   if st.button("Update"):
    #       handle_node_update(...)
    #   if st.button("DELETE", type="primary"):
    #       handle_node_delete(...)
    
    pass #

# --- Task 34: Tab 3 Function Stub ---
def render_configuration_editor(sqlite_conn: Any) -> None:
    """
    (Milestone 4) Tab 3: Provides a UI to view and edit the
    'api_keys' and 'api_tiering_strategy' tables in KB-1.
    """
    st.subheader("Configuration Editor")
    
    # 初始化数据库（如果不存在）
    init_database_if_not_exists()
    
    # 创建两列布局
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 🔑 API 密钥管理")
        
        # API 密钥添加表单
        with st.form("api_key_form"):
            st.write("**添加/更新 API 密钥**")
            service_name = st.text_input("服务名称 (service_name)", placeholder="例如: openai_main")
            api_key = st.text_input("API 密钥", type="password", placeholder="例如: sk-xxxx...")
            target_url = st.text_input("目标 URL", placeholder="例如: https://api.openai.com/v1")
            
            submitted = st.form_submit_button("添加/更新密钥", type="primary")
            if submitted:
                if service_name and api_key and target_url:
                    if add_api_key(service_name, api_key, target_url):
                        st.success(f"API 密钥 '{service_name}' 已成功添加/更新！")
                        st.rerun()
                else:
                    st.error("请填写所有必填字段")
        
        # API 密钥列表
        st.write("**当前 API 密钥配置**")
        api_keys = get_all_api_keys()
        if api_keys:
            df_api_keys = pd.DataFrame(api_keys)
            st.dataframe(df_api_keys, use_container_width=True)
            
            # 删除 API 密钥
            if api_keys:
                service_to_delete = st.selectbox(
                    "选择要删除的服务", 
                    options=[key['service_name'] for key in api_keys],
                    key="delete_api_key"
                )
                if st.button("删除选中的 API 密钥", type="secondary"):
                    if delete_api_key(service_to_delete):
                        st.success(f"API 密钥 '{service_to_delete}' 已删除！")
                        st.rerun()
        else:
            st.info("暂无 API 密钥配置")
    
    with col2:
        st.markdown("### 📋 API 策略管理")
        
        # 获取可用的服务名称
        available_services = get_service_names()
        
        if available_services:
            # API 策略添加表单
            with st.form("api_strategy_form"):
                st.write("**添加/更新 API 策略**")
                task_name = st.text_input("任务名称 (task_name)", placeholder="例如: enrichment_synthesis")
                service_name = st.selectbox("服务名称", options=available_services)
                model_id = st.text_input("模型 ID", placeholder="例如: gpt-4-turbo")
                priority = st.number_input("优先级", min_value=1, max_value=100, value=10, help="数字越小优先级越高")
                
                submitted = st.form_submit_button("添加/更新策略", type="primary")
                if submitted:
                    if task_name and model_id:
                        if add_api_strategy(task_name, service_name, model_id, priority):
                            st.success(f"API 策略 '{task_name}' 已成功添加/更新！")
                            st.rerun()
                    else:
                        st.error("请填写任务名称和模型 ID")
            
            # API 策略列表
            st.write("**当前 API 策略配置**")
            strategies = get_all_api_strategies()
            if strategies:
                df_strategies = pd.DataFrame(strategies)
                st.dataframe(df_strategies, use_container_width=True)
                
                # 删除 API 策略
                if strategies:
                    strategy_to_delete = st.selectbox(
                        "选择要删除的策略", 
                        options=[strategy['task_name'] for strategy in strategies],
                        key="delete_strategy"
                    )
                    if st.button("删除选中的策略", type="secondary"):
                        if delete_api_strategy(strategy_to_delete):
                            st.success(f"API 策略 '{strategy_to_delete}' 已删除！")
                            st.rerun()
            else:
                st.info("暂无 API 策略配置")
        else:
            st.warning("请先添加至少一个 API 密钥，然后才能配置策略")

# --- Task 29: Main Layout Function Stub ---
def main_layout(neo4j_driver: Driver) -> None:
    """
    Sets up the main Streamlit page layout with tabs for
    'Graph Explorer', 'Node Editor', and 'Configuration'.
    """
    st.set_page_config(layout="wide")
    st.title("🚀 Project Genesis - Admin & Visualization UI")
    
    # 获取 SQLite 连接
    sqlite_conn = get_sqlite_connection()
    
    # 侧边栏信息
    with st.sidebar:
        st.markdown("## 📊 系统状态")
        
        # 检查数据库状态
        if sqlite_conn:
            st.success("✅ SQLite 数据库已连接")
            
            # 显示统计信息
            try:
                cursor = sqlite_conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM api_keys")
                api_count = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM api_tiering_strategy")
                strategy_count = cursor.fetchone()[0]
                
                st.metric("API 密钥数量", api_count)
                st.metric("策略数量", strategy_count)
            except Exception as e:
                st.error(f"获取统计信息失败: {e}")
        else:
            st.error("❌ 数据库连接失败")
        
        st.markdown("---")
        st.markdown("## 📝 使用说明")
        st.markdown("""
        **Configuration 标签页**用于：
        - 管理 API 密钥
        - 配置 API 策略
        
        **其他标签页**功能开发中...
        """)
    
    # 主标签页
    tab1, tab2, tab3 = st.tabs([
        "📊 Graph Explorer", 
        "🔧 Node Editor", 
        "⚙️ Configuration"
    ])

    with tab1:
        render_graph_visualization(neo4j_driver) # Task 30
    
    with tab2:
        render_node_editor(neo4j_driver) # Task 31
    
    with tab3:
        render_configuration_editor(sqlite_conn) # Task 34

# (主执行入口点)
if __name__ == "__main__":
    # 首先初始化数据库表结构
    try:
        initialize_database()
        print("数据库初始化完成")
    except Exception as e:
        print(f"数据库初始化失败: {e}")
    
    # TODO: 获取 neo4j_driver
    # driver = graph_db_connector.get_neo4j_driver()
    driver = None # 存根
    main_layout(driver)
