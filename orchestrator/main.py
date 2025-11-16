# File: orchestrator/main.py
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Dict, Any, Optional
import httpx
import os
import uuid

# 假设连接器已在 python 路径中
import connectors.vector_db_connector as vector_db_connector
import connectors.graph_db_connector as graph_db_connector
# (Imports for connectors and Security Proxy client are assumed)

# --- Task 21: Pydantic Model ---
class InsightQuery(BaseModel):
    query_text: str
    force_regenerate: bool = False

# --- RequestContext: 统一的请求上下文容器 ---
class RequestContext(BaseModel):
    query: str
    user_id: str
    request_id: str

# --- CacheService: 缓存服务存根 ---
class CacheService:
    def get(self, request_context: RequestContext) -> Optional[dict]:
        """
        为未来的"洞察缓存"逻辑预留接口
        当前实现：永远返回 None
        """
        return None
    
    def set(self, request_context: RequestContext, insight: dict) -> None:
        """
        为未来的"缓存写入"逻辑预留接口
        当前实现：空操作
        """
        pass

app = FastAPI()

@app.get("/health")
async def health_check():
    """Health check endpoint for Docker health checks"""
    return {"status": "healthy", "service": "orchestrator"}

# --- Task 23: Helper Function Stub ---
async def _run_query_analyzer(request_context: RequestContext) -> Dict:
    """
    (Milestone 3) Calls external API (via Proxy) to classify query
    and extract parameters for retrieval.
    """
    # 使用 request_context.query 替代 query_text
    query_text = request_context.query
    pass

# --- Task 24: Helper Function Stub ---
async def _get_semantic_hash(text: str) -> str:
    """
    通过 Security Proxy 调用嵌入模型获取文本的语义哈希。
    
    实现步骤：
    1. 通过 Security Proxy 调用嵌入服务
    2. 将返回的向量转换为稳定的哈希值
    3. 返回 SHA256 哈希字符串
    
    Args:
        text: 要生成语义哈希的文本
        
    Returns:
        str: 语义哈希值
    """
    try:
        # Security Proxy endpoint for embedding service
        proxy_url = "http://localhost:8001"  # Security Proxy 端口
        service_name = "embedding_service"
        endpoint_path = "/v1/embeddings"
        
        # 构建请求负载
        payload = {
            "model": "text-embedding-ada-002",  # OpenAI 嵌入模型
            "input": text,
            "encoding_format": "float"  # 获取浮点数向量
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{proxy_url}/proxy/v1/{service_name}",
                json={
                    "endpoint_path": endpoint_path,
                    "payload": payload
                }
            )
            response.raise_for_status()
            
            result = response.json()
            if result.get("status") == "success":
                # 提取嵌入向量
                llm_response = result.get("data", {})
                if "data" in llm_response and len(llm_response["data"]) > 0:
                    embedding_vector = llm_response["data"][0]["embedding"]
                    
                    # 将向量转换为字符串并进行哈希
                    import hashlib
                    import json
                    
                    # 将向量转换为 JSON 字符串以确保一致性
                    vector_str = json.dumps(embedding_vector, separators=(',', ':'))
                    
                    # 生成 SHA256 哈希
                    semantic_hash = hashlib.sha256(vector_str.encode('utf-8')).hexdigest()
                    
                    print(f"Generated semantic hash for text (length {len(text)}): {semantic_hash[:16]}...")
                    return semantic_hash
            
            raise Exception("Invalid response format from embedding service")
            
    except httpx.HTTPStatusError as e:
        print(f"HTTP error calling embedding service: {e.response.status_code} - {e.response.text}")
        raise
    except Exception as e:
        print(f"Error generating semantic hash: {e}")
        # 如果嵌入服务失败，使用文本的简单哈希作为降级方案
        import hashlib
        fallback_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
        print(f"Using fallback hash: {fallback_hash[:16]}...")
        return fallback_hash

async def _check_insight_cache(query_text: str) -> Optional[Dict]:
    """
    (Milestone 4) Queries Neo4j for a semantically similar, recent
    InsightNode to avoid re-computation.
    
    实现步骤：
    1. 生成查询文本的语义哈希
    2. 在 Neo4j 中查找具有相同语义哈希的洞察
    3. 如果找到且在有效期内，返回缓存的洞察
    """
    try:
        # 1. 生成查询的语义哈希
        semantic_hash = await _get_semantic_hash(query_text)
        
        # 2. 查找相似的洞察
        neo4j_driver = graph_db_connector.get_neo4j_driver()
        similar_insights = graph_db_connector.find_similar_insights(
            neo4j_driver, semantic_hash, limit=1
        )
        
        # 3. 如果找到缓存的结果，返回它
        if similar_insights:
            cached_insight = similar_insights[0]
            print(f"Found cached insight: {cached_insight['id']}")
            
            return {
                "status": "success",
                "cached": True,
                "insight_id": cached_insight["id"],
                "synthesis_text": cached_insight["text"],
                "created_at": cached_insight["created_at"],
                "semantic_hash": semantic_hash
            }
        
        print(f"No cached insight found for semantic hash: {semantic_hash[:16]}...")
        return None
        
    except Exception as e:
        print(f"Error checking insight cache: {e}")
        return None

# --- Task 25: Helper Function Stub ---
async def _execute_phase_1_retrieval(request_context: RequestContext, analyzer_results: Dict) -> Dict:
    """
    (Milestone 3) Executes parallel queries against KB-2 (Neo4j)
    and KB-3 (Weaviate) to gather all relevant context.
    
    Modified for reranking: Retrieves N=50 candidates instead of default amount
    to provide sufficient context for the reranking layer.
    """
    try:
        # 使用 request_context.query 替代 query_text
        query_text = request_context.query
        
        # Get Weaviate client for vector search
        weaviate_client = vector_db_connector.get_weaviate_client()
        
        # Get Neo4j driver for graph queries
        neo4j_driver = graph_db_connector.get_neo4j_driver()
        
        # For now, we'll use a simple approach: get more fragments from Weaviate
        # In a full implementation, we would:
        # 1. Generate query vector from query_text using embedding service
        # 2. Search Weaviate with higher limit (N=50)
        # 3. Query Neo4j for related entities and concepts
        # 4. Combine results
        
        # Placeholder implementation - in real scenario, need embedding service
        # For now, return mock data structure with 50 fragments
        mock_fragments = []
        for i in range(50):
            mock_fragments.append({
                "id": f"mock_fragment_{i}",
                "raw_text": f"Mock fragment content {i} related to {query_text}",
                "speaker": "user" if i % 2 == 0 else "ai",
                "timestamp": "2024-01-01T00:00:00Z",
                "source_file": f"mock_file_{i}.md",
                "enrichment_status": "complete",
                "certainty": 0.8 - (i * 0.01)  # Decreasing relevance
            })
        
        # Mock entities and concepts from Neo4j
        mock_entities = [
            {"id": "entity_1", "name": "user", "type": "PERSON"},
            {"id": "entity_2", "name": "ai_assistant", "type": "PERSON"}
        ]
        
        mock_concepts = [
            {"id": "concept_1", "name": "query_understanding", "description": "Understanding user queries"},
            {"id": "concept_2", "name": "context_retrieval", "description": "Retrieving relevant context"}
        ]
        
        return {
            "fragments": mock_fragments,
            "entities": mock_entities,
            "concepts": mock_concepts
        }
        
    except Exception as e:
        print(f"Error in _execute_phase_1_retrieval: {e}")
        # Return empty structure as fallback
        return {
            "fragments": [],
            "entities": [],
            "concepts": []
        }

# --- Reranking Function ---
async def _rerank_retrieved_context(request_context: RequestContext, fragments: list) -> list:
    """
    Reranks retrieved context fragments using a lightweight LLM via Security Proxy.
    
    Args:
        request_context: The request context containing query information
        fragments: List of N=50 retrieved MemoryFragment dictionaries
    
    Returns:
        List of Top-K (K=10) most relevant fragments, reranked by relevance
    """
    # 使用 request_context.query 替代 query
    query = request_context.query
    
    if not fragments:
        return []
    
    try:
        # Build the reranking prompt
        prompt = _build_reranking_prompt(query, fragments)
        
        # Call the reranking LLM via Security Proxy
        rerank_response = await _call_reranking_llm(prompt)
        
        # Parse the response to get top indices
        top_indices = _parse_reranking_response(rerank_response)
        
        # Validate and filter indices
        valid_indices = [idx for idx in top_indices if 0 <= idx < len(fragments)]
        
        # If we don't have enough valid indices, use fallback strategy
        if len(valid_indices) < 10:
            # Supplement with original order fragments
            used_indices = set(valid_indices)
            for i in range(len(fragments)):
                if i not in used_indices and len(valid_indices) < 10:
                    valid_indices.append(i)
                    used_indices.add(i)
        
        # Return the reranked fragments (top 10)
        reranked_fragments = [fragments[idx] for idx in valid_indices[:10]]
        
        print(f"Reranking completed: {len(fragments)} -> {len(reranked_fragments)} fragments")
        return reranked_fragments
        
    except Exception as e:
        print(f"Error in reranking: {e}")
        # Fallback: return first 10 fragments in original order
        return fragments[:10]

def _build_reranking_prompt(query: str, fragments: list) -> str:
    """
    Builds the prompt for the reranking LLM.
    """
    prompt_parts = [
        "你是一个专业的信息重排序专家。给定用户查询和50个候选文本片段，请评选出与查询最相关的10个片段。\n\n",
        f"用户查询：{query}\n\n",
        "候选片段：\n"
    ]
    
    for i, fragment in enumerate(fragments):
        # Only include first 200 characters of each fragment to keep prompt manageable
        text_preview = fragment.get('raw_text', '')[:200]
        if len(fragment.get('raw_text', '')) > 200:
            text_preview += "..."
        prompt_parts.append(f"[{i}] {text_preview}\n")
    
    prompt_parts.append("\n请返回最相关的10个片段的索引号（0-49），按相关性从高到低排序。\n")
    prompt_parts.append("格式：仅返回逗号分隔的数字，如：3,15,7,22,1,9,14,8,31,5")
    
    return ''.join(prompt_parts)

async def _call_reranking_llm(prompt: str) -> str:
    """
    Calls the reranking LLM via Security Proxy.
    """
    try:
        # Security Proxy endpoint for reranking service
        proxy_url = "http://localhost:8001"  # Assuming Security Proxy runs on port 8001
        service_name = "rerank_llm"
        endpoint_path = "/v1/chat/completions"
        
        # Build the request payload
        payload = {
            "model": "gpt-3.5-turbo",  # Lightweight model for reranking
            "messages": [
                {
                    "role": "system",
                    "content": "你是一个专业的信息重排序专家，专门评估文本片段与用户查询的相关性。"
                },
                {
                    "role": "user", 
                    "content": prompt
                }
            ],
            "max_tokens": 100,
            "temperature": 0.1  # Low temperature for consistent results
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{proxy_url}/proxy/v1/{service_name}",
                json={
                    "endpoint_path": endpoint_path,
                    "payload": payload
                }
            )
            response.raise_for_status()
            
            result = response.json()
            if result.get("status") == "success":
                # Extract the content from the LLM response
                llm_response = result.get("data", {})
                if "choices" in llm_response and len(llm_response["choices"]) > 0:
                    return llm_response["choices"][0]["message"]["content"]
            
            raise Exception("Invalid response format from reranking LLM")
            
    except httpx.HTTPStatusError as e:
        print(f"HTTP error calling reranking LLM: {e.response.status_code} - {e.response.text}")
        raise
    except Exception as e:
        print(f"Error calling reranking LLM: {e}")
        raise

def _parse_reranking_response(response: str) -> list:
    """
    Parses the reranking LLM response to extract top indices.
    """
    try:
        # Clean the response and extract numbers
        cleaned_response = response.strip()
        
        # Split by comma and convert to integers
        indices_str = [idx.strip() for idx in cleaned_response.split(',')]
        indices = []
        
        for idx_str in indices_str:
            try:
                idx = int(idx_str)
                indices.append(idx)
            except ValueError:
                continue  # Skip invalid numbers
        
        return indices
        
    except Exception as e:
        print(f"Error parsing reranking response: {e}")
        return []

# --- Task 26: Helper Function Stub ---
def _build_working_memory_payload(retrieved_data: Dict) -> str:
    """
    (Milestone 3) Compiles all retrieved fragments, entities, and
    concepts into a single, large text "Dossier" for the synthesis API.
    """
    pass

# --- Task 27: Helper Function Stub ---
async def _execute_phase_2_synthesis(request_context: RequestContext, dossier: str) -> Dict:
    """
    (Milestone 3) Executes the sequential, three-stage reasoning chain
    (Distill, Synthesize, Formulate) via the Security Proxy.
    Returns the final text and structured Synthesized Understanding.
    """
    # 使用 request_context.query 替代 query_text
    query_text = request_context.query
    pass

# --- Task 28: Helper Function Stub ---
async def _cache_insight_in_neo4j(request_context: RequestContext, synthesis_data: Dict, source_data: Dict) -> str:
    """
    (Milestone 4) Uses graph_db_connector to create new 'InsightNode'
    and link it to its sources. Returns the new InsightNode UUID.
    
    Logic:
    1. 生成合成文本的语义哈希
    2. 调用 graph_db_connector.add_insight_to_graph()
    3. 返回新的 InsightNode UUID
    """
    try:
        # 1. 提取合成文本
        synthesis_text = synthesis_data.get("synthesis_text", "")
        if not synthesis_text:
            raise ValueError("No synthesis_text found in synthesis_data")
        
        # 2. 生成语义哈希
        semantic_hash = await _get_semantic_hash(synthesis_text)
        
        # 3. 提取源数据
        source_fragment_ids = [fragment.get("id", "") for fragment in source_data.get("fragments", [])]
        source_concept_ids = [concept.get("id", "") for concept in source_data.get("concepts", [])]
        
        # 4. 调用 graph_db_connector 创建洞察节点
        neo4j_driver = graph_db_connector.get_neo4j_driver()
        insight_id = graph_db_connector.add_insight_to_graph(
            driver=neo4j_driver,
            insight_text=synthesis_text,
            source_fragment_ids=source_fragment_ids,
            source_concept_ids=source_concept_ids,
            semantic_hash=semantic_hash
        )
        
        print(f"Successfully cached insight {insight_id} with semantic hash {semantic_hash[:16]}...")
        return insight_id
        
    except Exception as e:
        print(f"Error caching insight in Neo4j: {e}")
        raise

# --- execute_deep_path_query: 封装的"深度路径"原子服务单元 ---
async def execute_deep_path_query(request_context: RequestContext) -> dict:
    """
    高成本的、可被缓存的"原子服务单元"。
    包含完整的深度路径逻辑：分析→检索→重排序→合成→缓存
    """
    try:
        # 1. 分析查询
        analyzer_results = await _run_query_analyzer(request_context)
        
        # 2. 执行第一阶段 - 检索（获取 N=50 个候选片段）
        retrieved_data = await _execute_phase_1_retrieval(request_context, analyzer_results)
        
        # 3. 执行重排序（从 N=50 过滤到 K=10 个最相关片段）
        reranked_fragments = await _rerank_retrieved_context(request_context, retrieved_data['fragments'])
        
        # 4. 构建包含重排序片段的精炼数据结构
        refined_data = {
            'fragments': reranked_fragments,
            'entities': retrieved_data.get('entities', []),
            'concepts': retrieved_data.get('concepts', [])
        }
        
        # 5. 为合成构建工作记忆负载
        dossier = _build_working_memory_payload(refined_data)
        
        # 6. 执行第二阶段 - 合成
        synthesis_data = await _execute_phase_2_synthesis(request_context, dossier)
        
        # 7. 将洞察缓存到 Neo4j
        await _cache_insight_in_neo4j(request_context, synthesis_data, refined_data)
        
        # 8. 返回合成结果
        return synthesis_data
        
    except Exception as e:
        print(f"Error in execute_deep_path_query: {e}")
        # 返回错误响应
        return {
            "status": "error",
            "message": f"Failed to generate insight: {str(e)}",
            "query": request_context.query
        }

# --- Task 22: Main Endpoint Stub ---
@app.post("/query/v1/insight")
async def get_deep_path_insight(query: InsightQuery):
    """
    Main endpoint for the "Deep Path" Insight Engine.
    
    重构后的简洁控制流：
    1. 在请求入口处，创建统一的上下文对象
    2. 为未来的"缓存读取"逻辑预留接口
    3. 调用被完整封装的"深度路径"原子单元
    4. 为未来的"缓存写入"逻辑预留接口
    5. 返回结果
    """
    try:
        # 1. 在请求入口处，创建统一的上下文对象
        request_context = RequestContext(
            query=query.query_text, 
            user_id="default_user", 
            request_id=str(uuid.uuid4())
        )

        # 2. 为未来的"缓存读取"逻辑预留接口
        cache_service = CacheService()
        cached_result = cache_service.get(request_context)

        if cached_result:
            return cached_result
        else:
            # 3. 调用被完整封装的"深度路径"原子单元
            new_insight = await execute_deep_path_query(request_context)

            # 4. 为未来的"缓存写入"逻辑预留接口
            cache_service.set(request_context, new_insight)

            return new_insight
        
    except Exception as e:
        print(f"Error in get_deep_path_insight: {e}")
        # Return error response
        return {
            "status": "error",
            "message": f"Failed to generate insight: {str(e)}",
            "query": query.query_text
        }
