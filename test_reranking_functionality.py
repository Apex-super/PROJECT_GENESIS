#!/usr/bin/env python3
"""
测试重排序功能的单元测试和集成测试

此测试文件验证重排序层的各个组件是否正常工作：
1. 重排序 prompt 构建
2. LLM 响应解析
3. 完整的重排序流程
4. 错误处理和降级机制
"""

import asyncio
import os
import sys
import pytest
from unittest.mock import Mock, patch, AsyncMock
import json

# 添加项目路径到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 模拟连接器模块
class MockVectorDbConnector:
    def get_weaviate_client(self):
        return Mock()

class MockGraphDbConnector:
    def get_neo4j_driver(self):
        return Mock()

sys.modules['connectors.vector_db_connector'] = MockVectorDbConnector()
sys.modules['connectors.graph_db_connector'] = MockGraphDbConnector()

# 导入要测试的模块
try:
    from orchestrator.main import (
        _rerank_retrieved_context,
        _build_reranking_prompt,
        _call_reranking_llm,
        _parse_reranking_response,
        _execute_phase_1_retrieval
    )
    ORCHESTRATOR_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import orchestrator.main: {e}")
    ORCHESTRATOR_AVAILABLE = False

class TestRerankingPrompt:
    """测试重排序 prompt 构建功能"""
    
    def setup_method(self):
        """设置测试数据"""
        self.test_query = "我为什么感到焦虑？"
        self.test_fragments = [
            {"id": "frag_1", "raw_text": "用户提到最近工作压力很大"},
            {"id": "frag_2", "raw_text": "用户描述了失眠的症状"},
            {"id": "frag_3", "raw_text": "用户谈论家庭关系紧张"},
        ]
    
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    def test_build_reranking_prompt_basic(self):
        """测试基本的 prompt 构建"""
        prompt = _build_reranking_prompt(self.test_query, self.test_fragments)
        
        # 验证 prompt 包含查询
        assert self.test_query in prompt
        
        # 验证 prompt 包含所有片段
        for i, fragment in enumerate(self.test_fragments):
            assert f"[{i}]" in prompt
            assert fragment["raw_text"][:200] in prompt
        
        # 验证 prompt 包含指令
        assert "最相关的10个片段" in prompt
        assert "逗号分隔的数字" in prompt
    
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    def test_build_reranking_prompt_long_text_truncation(self):
        """测试长文本截断功能"""
        long_fragment = {
            "id": "long_frag",
            "raw_text": "这是一个很长的文本片段。" * 50  # 超过200字符
        }
        
        prompt = _build_reranking_prompt(self.test_query, [long_fragment])
        
        # 验证长文本被截断
        assert "..." in prompt
        # 验证包含原始文本的开头部分
        assert long_fragment["raw_text"][:200] in prompt

class TestResponseParsing:
    """测试 LLM 响应解析功能"""
    
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    def test_parse_valid_response(self):
        """测试解析有效的响应"""
        response = "3,15,7,22,1,9,14,8,31,5"
        indices = _parse_reranking_response(response)
        
        expected = [3, 15, 7, 22, 1, 9, 14, 8, 31, 5]
        assert indices == expected
    
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    def test_parse_response_with_spaces(self):
        """测试解析带空格的响应"""
        response = " 3, 15, 7 , 22, 1 , 9 , 14, 8, 31, 5 "
        indices = _parse_reranking_response(response)
        
        expected = [3, 15, 7, 22, 1, 9, 14, 8, 31, 5]
        assert indices == expected
    
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    def test_parse_invalid_response(self):
        """测试解析无效响应"""
        response = "invalid response"
        indices = _parse_reranking_response(response)
        assert indices == []
    
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    def test_parse_mixed_response(self):
        """测试解析混合有效/无效的响应"""
        response = "3,invalid,7,22,text,9"
        indices = _parse_reranking_response(response)
        
        expected = [3, 7, 22, 9]
        assert indices == expected

class TestRerankingFlow:
    """测试完整的重排序流程"""
    
    def setup_method(self):
        """设置测试数据"""
        self.test_query = "我为什么感到焦虑？"
        self.test_fragments = []
        for i in range(50):
            self.test_fragments.append({
                "id": f"frag_{i}",
                "raw_text": f"测试片段 {i} - 包含与查询相关的内容",
                "speaker": "user" if i % 2 == 0 else "ai",
                "timestamp": "2024-01-01T00:00:00Z",
                "source_file": f"test_file_{i}.md",
                "enrichment_status": "complete",
                "certainty": 0.8 - (i * 0.01)
            })
    
    @pytest.mark.asyncio
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    @patch('orchestrator.main._call_reranking_llm')
    async def test_reranking_success(self, mock_llm_call):
        """测试成功的重排序流程"""
        # 模拟 LLM 返回前10个索引
        mock_llm_call.return_value = "5,2,8,1,9,3,7,0,4,6"
        
        result = await _rerank_retrieved_context(self.test_query, self.test_fragments)
        
        # 验证返回了10个片段
        assert len(result) == 10
        
        # 验证返回的片段是按照 LLM 排序的
        expected_order = [5, 2, 8, 1, 9, 3, 7, 0, 4, 6]
        for i, expected_idx in enumerate(expected_order):
            assert result[i]["id"] == f"frag_{expected_idx}"
    
    @pytest.mark.asyncio
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    async def test_reranking_with_empty_fragments(self):
        """测试空片段列表的重排序"""
        result = await _rerank_retrieved_context(self.test_query, [])
        assert result == []
    
    @pytest.mark.asyncio
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    @patch('orchestrator.main._call_reranking_llm')
    async def test_reranking_with_llm_error(self, mock_llm_call):
        """测试 LLM 调用失败时的降级处理"""
        # 模拟 LLM 调用异常
        mock_llm_call.side_effect = Exception("LLM service unavailable")
        
        result = await _rerank_retrieved_context(self.test_query, self.test_fragments)
        
        # 验证降级到前10个片段
        assert len(result) == 10
        for i in range(10):
            assert result[i]["id"] == f"frag_{i}"
    
    @pytest.mark.asyncio
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    @patch('orchestrator.main._call_reranking_llm')
    async def test_reranking_with_insufficient_valid_indices(self, mock_llm_call):
        """测试有效索引不足时的补充机制"""
        # 模拟 LLM 只返回3个有效索引
        mock_llm_call.return_value = "5,2,8"
        
        result = await _rerank_retrieved_context(self.test_query, self.test_fragments)
        
        # 验证仍然返回10个片段
        assert len(result) == 10
        
        # 验证前3个是 LLM 选择的
        assert result[0]["id"] == "frag_5"
        assert result[1]["id"] == "frag_2"
        assert result[2]["id"] == "frag_8"
        
        # 验证剩余的是按原顺序补充的
        remaining_ids = [frag["id"] for frag in result[3:]]
        expected_remaining = ["frag_0", "frag_1", "frag_3", "frag_4", "frag_6", "frag_7", "frag_9"]
        assert remaining_ids == expected_remaining

class TestPhase1Retrieval:
    """测试第一阶段检索功能"""
    
    @pytest.mark.asyncio
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    async def test_phase_1_retrieval_returns_50_fragments(self):
        """测试第一阶段检索返回50个片段"""
        analyzer_results = {"type": "test", "parameters": {}}
        result = await _execute_phase_1_retrieval("test query", analyzer_results)
        
        # 验证返回结构
        assert "fragments" in result
        assert "entities" in result
        assert "concepts" in result
        
        # 验证片段数量
        assert len(result["fragments"]) == 50
        
        # 验证片段结构
        for fragment in result["fragments"]:
            assert "id" in fragment
            assert "raw_text" in fragment
            assert "speaker" in fragment
            assert "timestamp" in fragment
            assert "source_file" in fragment
            assert "enrichment_status" in fragment
            assert "certainty" in fragment

class TestIntegration:
    """集成测试"""
    
    @pytest.mark.asyncio
    @pytest.mark.skipif(not ORCHESTRATOR_AVAILABLE, reason="Orchestrator module not available")
    @patch('orchestrator.main._call_reranking_llm')
    async def test_end_to_end_reranking(self, mock_llm_call):
        """测试端到端的重排序流程"""
        # 准备测试数据
        query = "测试查询"
        fragments = []
        for i in range(50):
            fragments.append({
                "id": f"frag_{i}",
                "raw_text": f"片段内容 {i}",
                "speaker": "user",
                "timestamp": "2024-01-01T00:00:00Z",
                "source_file": f"file_{i}.md",
                "enrichment_status": "complete",
                "certainty": 0.9
            })
        
        # 模拟 LLM 响应
        mock_llm_call.return_value = "10,5,15,0,20,1,25,2,30,3"
        
        # 执行重排序
        result = await _rerank_retrieved_context(query, fragments)
        
        # 验证结果
        assert len(result) == 10
        expected_ids = ["frag_10", "frag_5", "frag_15", "frag_0", "frag_20", 
                       "frag_1", "frag_25", "frag_2", "frag_30", "frag_3"]
        
        actual_ids = [frag["id"] for frag in result]
        assert actual_ids == expected_ids

def run_tests():
    """运行所有测试"""
    print("🚀 开始运行重排序功能测试...")
    
    # 运行 pytest
    exit_code = pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "--color=yes"
    ])
    
    if exit_code == 0:
        print("✅ 所有测试通过!")
    else:
        print("❌ 部分测试失败，请检查上述输出")
    
    return exit_code

if __name__ == "__main__":
    run_tests()
