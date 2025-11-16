#!/usr/bin/env python3
"""
记忆巩固功能的集成测试

此测试验证 Enrichment Worker 中的记忆巩固机制是否正确工作，
包括检索-比较-仲裁三个阶段的完整流程。
"""

import pytest
import asyncio
import sqlite3
import os
from unittest.mock import Mock, patch, AsyncMock
import sys

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# 模拟连接器
class MockWeaviateClient:
    def __init__(self):
        self.data_store = {}
        
    def query(self, class_name):
        return MockQueryBuilder(self)
        
    def data_object(self):
        return MockDataObject(self)

class MockQueryBuilder:
    def __init__(self, client):
        self.client = client
        self.properties = []
        self.near_vector = None
        self.limit_value = None
        self.where_clause = None
        
    def get(self, class_name, properties):
        self.properties = properties
        return self
        
    def with_near_vector(self, vector_config):
        self.near_vector = vector_config
        return self
        
    def with_limit(self, limit):
        self.limit_value = limit
        return self
        
    def with_where(self, where_clause):
        self.where_clause = where_clause
        return self
        
    def do(self):
        # 模拟搜索结果
        if self.near_vector and self.limit_value:
            return {
                "data": {
                    "Get": {
                        "MemoryFragment": [
                            {
                                "_additional": {
                                    "id": "test_fragment_1",
                                    "certainty": 0.95
                                },
                                "raw_text": "这是旧的记忆片段",
                                "speaker": "user",
                                "timestamp": "2024-01-01T00:00:00Z",
                                "source_file": "test.md",
                                "enrichment_status": "pending"
                            }
                        ]
                    }
                }
            }
        elif self.where_clause:
            return {
                "data": {
                    "Get": {
                        "MemoryFragment": [
                            {
                                "raw_text": "这是测试记忆片段"
                            }
                        ]
                    }
                }
            }
        return {"data": {"Get": {"MemoryFragment": []}}}

class MockDataObject:
    def __init__(self, client):
        self.client = client
        
    def get(self, uuid, class_name, with_vector=False):
        return {
            "properties": {
                "timestamp": "2024-01-01T00:00:00Z",
                "raw_text": "测试内容"
            }
        }
        
    def update(self, uuid, class_name, data_object=None, vector=None, vector_config=None):
        pass

class MockVectorDbConnector:
    def __init__(self):
        self.client = MockWeaviateClient()
        
    @staticmethod
    def get_weaviate_client():
        return MockVectorDbConnector().client
        
    @staticmethod
    def search_similar_fragments(client, query_vector, limit=5):
        # 模拟返回相似片段
        return [
            {
                "id": "test_fragment_1",
                "raw_text": "这是旧的记忆片段",
                "speaker": "user", 
                "timestamp": "2024-01-01T00:00:00Z",
                "source_file": "test.md",
                "enrichment_status": "pending",
                "certainty": 0.95
            }
        ]
        
    @staticmethod
    def get_fragment_text(client, weaviate_id):
        return "这是测试记忆片段"
        
    @staticmethod
    def update_fragment_content(client, weaviate_id, new_text):
        pass

class MockGraphDbConnector:
    @staticmethod
    def get_neo4j_driver():
        return Mock()

# 设置模拟模块
sys.modules['connectors.vector_db_connector'] = MockVectorDbConnector()
sys.modules['connectors.graph_db_connector'] = MockGraphDbConnector()

# 现在导入我们要测试的模块
import enrichment_worker.tasks as enrichment_tasks
import enrichment_worker

class TestMemoryConsolidationIntegration:
    """记忆巩固集成测试类"""
    
    @pytest.fixture
    def mock_database(self):
        """创建测试数据库"""
        test_db = "test_persona.db"
        
        # 创建测试数据库
        conn = sqlite3.connect(test_db)
        cursor = conn.cursor()
        
        # 创建测试表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS enrichment_queue (
                job_id TEXT PRIMARY KEY NOT NULL,
                weaviate_fragment_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                last_attempt_at TEXT,
                error_message TEXT
            )
        """)
        
        conn.commit()
        conn.close()
        
        yield test_db
        
        # 清理
        if os.path.exists(test_db):
            os.remove(test_db)
    
    @pytest.mark.asyncio
    async def test_consolidate_memory_no_similar_fragments(self, mock_database):
        """测试没有相似片段的情况"""
        with patch('enrichment_tasks.vector_db_connector.search_similar_fragments', return_value=[]):
            result = await enrichment_tasks._consolidate_memory(
                "test_job_1", 
                "test_fragment_1", 
                "这是新的记忆片段"
            )
            
            assert result["decision"] == "create_new"
            assert result["reason"] == "no_similar_fragments"
    
    @pytest.mark.asyncio
    async def test_consolidate_memory_identical_duplicate(self, mock_database):
        """测试完全重复的情况"""
        with patch('enrichment_tasks._call_llm_via_security_proxy', return_value="IDENTICAL"):
            result = await enrichment_tasks._consolidate_memory(
                "test_job_1", 
                "test_fragment_1", 
                "这是旧的记忆片段"  # 与测试数据中的文本相同
            )
            
            assert result["decision"] == "consolidated_duplicate"
            assert result["llm_decision"] == "IDENTICAL"
            assert "duplicate_id" in result
    
    @pytest.mark.asyncio
    async def test_consolidate_memory_superset_update(self, mock_database):
        """测试 SUPERSET 情况 - 更新现有片段"""
        with patch('enrichment_tasks._call_llm_via_security_proxy', return_value="SUPERSET"):
            result = await enrichment_tasks._consolidate_memory(
                "test_job_1", 
                "test_fragment_1", 
                "这是旧的记忆片段，但包含了更多的新信息"
            )
            
            assert result["decision"] == "update_and_continue"
            assert result["llm_decision"] == "SUPERSET"
            assert "updated_id" in result
    
    @pytest.mark.asyncio
    async def test_consolidate_memory_subset_duplicate(self, mock_database):
        """测试 SUBSET 情况 - 标记为重复"""
        with patch('enrichment_tasks._call_llm_via_security_proxy', return_value="SUBSET"):
            result = await enrichment_tasks._consolidate_memory(
                "test_job_1", 
                "test_fragment_1", 
                "这是部分信息"  # 比旧片段信息少
            )
            
            assert result["decision"] == "consolidated_duplicate"
            assert result["llm_decision"] == "SUBSET"
    
    @pytest.mark.asyncio
    async def test_consolidate_memory_related_create_new(self, mock_database):
        """测试 RELATED 情况 - 创建新记忆"""
        with patch('enrichment_tasks._call_llm_via_security_proxy', return_value="RELATED"):
            result = await enrichment_tasks._consolidate_memory(
                "test_job_1", 
                "test_fragment_1", 
                "这是相关但不同的记忆"
            )
            
            assert result["decision"] == "create_new"
            assert result["reason"] == "no_consolidation_needed"
    
    @pytest.mark.asyncio
    async def test_call_llm_via_security_proxy_success(self):
        """测试通过 Security Proxy 成功调用 LLM"""
        mock_response = {
            "data": {
                "choices": [
                    {
                        "message": {
                            "content": "UNRELATED"
                        }
                    }
                ]
            }
        }
        
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.return_value.raise_for_status = Mock()
            mock_post.return_value.json = Mock(return_value=mock_response)
            
            result = await enrichment_tasks._call_llm_via_security_proxy(
                "新记忆", "旧记忆"
            )
            
            assert result == "UNRELATED"
    
    @pytest.mark.asyncio
    async def test_call_llm_via_security_proxy_failure(self):
        """测试 LLM 调用失败时的默认行为"""
        with patch('httpx.AsyncClient.post', side_effect=Exception("Network error")):
            result = await enrichment_tasks._call_llm_via_security_proxy(
                "新记忆", "旧记忆"
            )
            
            # 失败时应该返回 UNRELATED 作为安全默认值
            assert result == "UNRELATED"
    
    def test_update_job_status(self, mock_database):
        """测试任务状态更新功能"""
        # 先插入一个测试任务
        conn = sqlite3.connect(mock_database)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO enrichment_queue (job_id, weaviate_fragment_id, status, created_at)
            VALUES (?, ?, ?, datetime('now'))
        """, ("test_job_1", "test_fragment_1", "pending"))
        conn.commit()
        conn.close()
        
        # 模拟数据库连接
        with patch('sqlite3.connect') as mock_connect:
            mock_connect.return_value = sqlite3.connect(mock_database)
            
            # 测试状态更新
            enrichment_tasks._update_job_status("test_job_1", "processing")
            
            # 验证状态是否更新
            conn = sqlite3.connect(mock_database)
            cursor = conn.cursor()
            cursor.execute("SELECT status FROM enrichment_queue WHERE job_id = ?", ("test_job_1",))
            result = cursor.fetchone()
            conn.close()
            
            assert result[0] == "processing"
    
    def test_consolidation_constants(self):
        """测试记忆巩固相关常量"""
        # 测试 Prompt 模板
        template = enrichment_tasks.CONSOLIDATION_PROMPT_TEMPLATE
        assert "{new_memory}" in template
        assert "{old_memory}" in template
        assert "IDENTICAL" in template
        assert "SUPERSET" in template
        assert "SUBSET" in template
        assert "RELATED" in template
        assert "UNRELATED" in template
        
        # 测试决策映射
        decisions = enrichment_tasks.CONSOLIDATION_DECISIONS
        assert decisions["IDENTICAL"] == "consolidated_duplicate"
        assert decisions["SUBSET"] == "consolidated_duplicate"
        assert decisions["SUPERSET"] == "update_and_continue"
        assert decisions["RELATED"] == "create_new"
        assert decisions["UNRELATED"] == "create_new"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
