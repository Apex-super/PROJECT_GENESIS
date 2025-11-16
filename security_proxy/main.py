# File: security_proxy/main.py
from fastapi import FastAPI, HTTPException, status
import httpx
import sqlite3
import re
from pydantic import BaseModel
from typing import Any, Dict, Union, List
import os
import json
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Task 10: Pydantic Model ---
class ProxyRequest(BaseModel):
    endpoint_path: str
    payload: Dict

app = FastAPI()

@app.get("/health")
async def health_check():
    """Health check endpoint for Docker health checks"""
    return {"status": "healthy", "service": "security_proxy"}

# --- NER Integration Helper Functions ---
def _extract_strings_from_payload(data: Any) -> List[str]:
    """
    递归地遍历 payload 中的所有字符串值并收集它们。
    这些字符串将被拼接起来发送给 NER API。
    """
    strings = []
    
    def _recursive_extract(data: Any) -> None:
        if isinstance(data, str):
            strings.append(data)
        elif isinstance(data, dict):
            for value in data.values():
                _recursive_extract(value)
        elif isinstance(data, list):
            for item in data:
                _recursive_extract(item)
        # 其他类型（数字、布尔值等）忽略
    
    _recursive_extract(data)
    return strings

async def _call_ner_api(text: str) -> List[Dict[str, str]]:
    """
    调用外部 NER API 识别命名实体。
    返回格式：[{"text": "John Doe", "type": "PERSON"}, ...]
    
    注意：Security Proxy 不能调用自己，所以直接调用外部服务。
    """
    # NER API 配置 - 从环境变量获取
    ner_api_url = os.getenv("NER_API_URL", "http://localhost:8000/ner")
    ner_api_key = os.getenv("NER_API_KEY", "")
    
    # 如果没有配置 NER API，返回空列表
    if not ner_api_url:
        logger.warning("NER_API_URL not configured, skipping NER processing")
        return []
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {"Content-Type": "application/json"}
            if ner_api_key:
                headers["Authorization"] = f"Bearer {ner_api_key}"
            
            # 使用 OpenAI 兼容的 NER API（如果可用）
            payload = {
                "text": text,
                "model": "ner-v1"  # 可配置的模型名称
            }
            
            response = await client.post(ner_api_url, headers=headers, json=payload)
            response.raise_for_status()
            
            result = response.json()
            
            # 解析 NER 结果 - 支持多种格式
            entities = []
            if "entities" in result:
                entities = result["entities"]
            elif "data" in result and "entities" in result["data"]:
                entities = result["data"]["entities"]
            
            # 过滤只保留我们关心的实体类型
            target_types = {"PERSON", "GPE", "ORG"}
            filtered_entities = [
                {
                    "text": entity.get("text", ""),
                    "type": entity.get("type", entity.get("label", ""))
                }
                for entity in entities
                if entity.get("type", entity.get("label", "")) in target_types
            ]
            
            logger.info(f"NER identified {len(filtered_entities)} entities of target types")
            return filtered_entities
            
    except httpx.RequestError as e:
        logger.error(f"NER API request failed: {e}")
        return []
    except httpx.HTTPStatusError as e:
        logger.error(f"NER API returned error: {e.response.status_code} - {e.response.text}")
        return []
    except Exception as e:
        logger.error(f"Unexpected error calling NER API: {e}")
        return []

def _apply_ner_replacements(data: Any, entities: List[Dict[str, str]]) -> Any:
    """
    将 NER 识别的实体从原始 payload 中替换为占位符。
    
    Args:
        data: 原始 payload 数据
        entities: NER 识别的实体列表
    
    Returns:
        替换后的 payload 数据
    """
    if not entities:
        return data
    
    # 创建实体到占位符的映射
    entity_to_placeholder = {
        entity["text"]: f"[REDACTED_{entity['type']}]"
        for entity in entities
    }
    
    def _recursive_replace(data: Any) -> Any:
        if isinstance(data, str):
            # 替换字符串中的实体
            result = data
            for entity_text, placeholder in entity_to_placeholder.items():
                # 使用词边界确保精确匹配
                pattern = r'\b' + re.escape(entity_text) + r'\b'
                result = re.sub(pattern, placeholder, result, flags=re.IGNORECASE)
            return result
        elif isinstance(data, dict):
            return {key: _recursive_replace(value) for key, value in data.items()}
        elif isinstance(data, list):
            return [_recursive_replace(item) for item in data]
        else:
            return data
    
    return _recursive_replace(data)

# --- Task 13: Enhanced Helper Function with NER Integration ---
async def _scrub_pii_from_payload(payload: Union[Dict, list, str, Any]) -> Union[Dict, list, str, Any]:
    """
    递归地遍历 payload dict/list 并清理所有匹配已知 PII 模式的字符串值
    （emails, UUIDs, ISO 8601 timestamps），然后使用 NER 模型进行增强清理。
    这是一个不可协商的步骤。
    
    增强流程：
    1. 使用正则表达式清理基本 PII 模式
    2. 调用 NER API 识别命名实体
    3. 将识别的实体替换为类型特定的占位符
    """
    # PII patterns for scrubbing
    PII_PATTERNS = {
        'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        'uuid': r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b',
        'iso8601': r'\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?(?:Z|[+-]\d{2}:\d{2})?\b'
    }
    
    def _scrub_string(value: str) -> str:
        """Scrub PII from a single string value"""
        scrubbed_value = value
        for pattern_name, pattern in PII_PATTERNS.items():
            scrubbed_value = re.sub(pattern, '[REDACTED]', scrubbed_value, flags=re.IGNORECASE)
        return scrubbed_value
    
    def _recursive_scrub(data: Any) -> Any:
        """Recursively scrub PII from data structure"""
        if isinstance(data, str):
            return _scrub_string(data)
        elif isinstance(data, dict):
            return {key: _recursive_scrub(value) for key, value in data.items()}
        elif isinstance(data, list):
            return [_recursive_scrub(item) for item in data]
        else:
            return data
    
    try:
        # Step 1: 基本正则表达式清理
        regex_cleaned_payload = _recursive_scrub(payload)
        
        # Step 2: NER 增强清理
        # 提取所有字符串用于 NER 处理
        all_strings = _extract_strings_from_payload(regex_cleaned_payload)
        
        if all_strings:
            # 拼接所有字符串用于 NER 分析
            combined_text = " ".join(all_strings)
            
            # 调用 NER API
            logger.info(f"Calling NER API for text length: {len(combined_text)}")
            entities = await _call_ner_api(combined_text)
            
            if entities:
                logger.info(f"NER found {len(entities)} entities, applying replacements")
                # Step 3: 应用 NER 替换
                final_payload = _apply_ner_replacements(regex_cleaned_payload, entities)
                logger.info("NER-based PII scrubbing completed successfully")
                return final_payload
            else:
                logger.info("No entities found by NER, returning regex-cleaned payload")
                return regex_cleaned_payload
        else:
            logger.info("No strings found in payload for NER processing")
            return regex_cleaned_payload
            
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"errorCode": "PII_SCRUB_FAILURE", "message": f"Failed to scrub PII: {str(e)}"}
        )

# --- Task 12: Helper Function Stub ---
def _get_service_credentials(db_conn: sqlite3.Connection, service_name: str) -> tuple[str, str]:
    """
    Fetches the (api_key, target_url) from the 'api_keys' table in KB-1.
    Throws an exception if not found, leading to a 401.
    """
    try:
        cursor = db_conn.cursor()
        cursor.execute(
            "SELECT api_key, target_url FROM api_keys WHERE service_name = ?",
            (service_name,)
        )
        result = cursor.fetchone()
        
        if not result:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"errorCode": "UNAUTHORIZED_ACCESS", "message": f"Service '{service_name}' not found or not authorized"}
            )
        
        api_key, target_url = result
        if not api_key or not target_url:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"errorCode": "UNAUTHORIZED_ACCESS", "message": f"Invalid credentials for service '{service_name}'"}
            )
        
        return api_key, target_url
        
    except sqlite3.Error as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"errorCode": "DATABASE_ERROR", "message": f"Database error: {str(e)}"}
        )

# --- Task 14: Helper Function Stub ---
async def _make_external_request(client: httpx.AsyncClient, 
                                target_url: str, 
                                headers: Dict, 
                                json_payload: Dict) -> httpx.Response:
    """
    Uses httpx to make the actual outbound API call.
    """
    try:
        response = await client.post(
            target_url,
            headers=headers,
            json=json_payload,
            timeout=30.0
        )
        response.raise_for_status()
        return response
        
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"errorCode": "EXTERNAL_API_FAILURE", "message": f"External API error: {e.response.status_code} - {e.response.text}"}
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"errorCode": "EXTERNAL_API_FAILURE", "message": f"Request to external service failed: {str(e)}"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"errorCode": "EXTERNAL_API_FAILURE", "message": f"Unexpected error during external request: {str(e)}"}
        )

# --- Task 11: Main Endpoint Stub ---
@app.post("/proxy/v1/{service_name}")
async def handle_proxy_request(service_name: str, request: ProxyRequest):
    """
    The main proxy endpoint. It orchestrates scrubbing, credential lookup,
    the external call, and response forwarding.
    
    Logic:
    1. Get DB connection to KB-1.
    2. Call _get_service_credentials() -> (api_key, base_url).
       - (Catch exception -> 401)
    3. Call _scrub_pii_from_payload() -> scrubbed_payload.
       - (Catch exception -> 500)
    4. Construct headers (e.g., 'Authorization': f'Bearer {api_key}').
    5. Construct full_url (e.g., f"{base_url}{request.endpoint_path}").
    6. Call _make_external_request() -> response.
       - (Catch exception -> 502)
    7. Return response.
    """
    db_file = "persona.db"
    
    try:
        # 1. Get DB connection to KB-1
        if not os.path.exists(db_file):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"errorCode": "DATABASE_ERROR", "message": "Database file not found"}
            )
        
        db_conn = sqlite3.connect(db_file)
        
        try:
            # 2. Call _get_service_credentials() -> (api_key, base_url)
            api_key, base_url = _get_service_credentials(db_conn, service_name)
            
            # 3. Call _scrub_pii_from_payload() -> scrubbed_payload
            scrubbed_payload = await _scrub_pii_from_payload(request.payload)
            
            # 4. Construct headers
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            
            # 5. Construct full_url
            full_url = f"{base_url.rstrip('/')}{request.endpoint_path}"
            
            # 6. Call _make_external_request() -> response
            async with httpx.AsyncClient() as client:
                response = await _make_external_request(client, full_url, headers, scrubbed_payload)
            
            # 7. Return response
            return {
                "status": "success",
                "data": response.json() if response.headers.get("content-type", "").startswith("application/json") else response.text
            }
            
        finally:
            db_conn.close()
            
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"errorCode": "INTERNAL_ERROR", "message": f"Unexpected error: {str(e)}"}
        )
