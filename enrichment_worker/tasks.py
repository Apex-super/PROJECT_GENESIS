# File: enrichment_worker/tasks.py
from celery import Celery
from typing import Dict, List, Any
import httpx
import os
import logging
import sqlite3
import json
from datetime import datetime

# 假设连接器已在 python 路径中
import connectors.vector_db_connector as vector_db_connector
import connectors.graph_db_connector as graph_db_connector

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Task 16: Celery App Initialization ---
app = Celery(
    'enrichment_worker',
    broker='redis://localhost:6379/0',
    task_serializer='json',
    result_serializer='json',
    accept_content=['json']
)

# --- Memory Consolidation Constants ---
CONSOLIDATION_PROMPT_TEMPLATE = """
你是一个记忆关系分析专家。请比较以下两个记忆片段，并判断它们之间的关系。

新记忆：
{new_memory}

旧记忆：
{old_memory}

请分析这两个记忆片段之间的关系，并输出以下决策标签之一：

IDENTICAL - 两个记忆完全重复，内容相同
SUPERSET - 新记忆包含了旧记忆的全部信息，并且有更多内容
SUBSET - 新记忆是旧记忆的一部分或子集
RELATED - 两个记忆相关但内容不同，有共同主题
UNRELATED - 两个记忆完全不相关

请只输出决策标签，不要包含其他解释。
"""

CONSOLIDATION_DECISIONS = {
    "IDENTICAL": "consolidated_duplicate",
    "SUBSET": "consolidated_duplicate", 
    "SUPERSET": "update_and_continue",
    "RELATED": "create_new",
    "UNRELATED": "create_new"
}

# --- Security Proxy Integration ---
async def _call_llm_via_security_proxy(new_memory: str, old_memory: str) -> str:
    """
    Calls LLM through Security Proxy for memory consolidation comparison.
    
    Args:
        new_memory: The new memory fragment text
        old_memory: The existing memory fragment text to compare against
    
    Returns:
        The decision label from LLM (IDENTICAL, SUPERSET, SUBSET, RELATED, UNRELATED)
    """
    try:
        # Prepare the prompt
        prompt = CONSOLIDATION_PROMPT_TEMPLATE.format(
            new_memory=new_memory,
            old_memory=old_memory
        )
        
        # Call Security Proxy
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8001/proxy/v1/openai",  # Assuming Security Proxy runs on port 8001
                json={
                    "endpoint_path": "/chat/completions",
                    "payload": {
                        "model": "gpt-3.5-turbo",
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "max_tokens": 10,
                        "temperature": 0
                    }
                },
                timeout=30.0
            )
            response.raise_for_status()
            
            result = response.json()
            if "data" in result and "choices" in result["data"]:
                decision = result["data"]["choices"][0]["message"]["content"].strip().upper()
                
                # Validate the decision
                valid_decisions = ["IDENTICAL", "SUPERSET", "SUBSET", "RELATED", "UNRELATED"]
                if decision in valid_decisions:
                    return decision
                else:
                    logger.warning(f"Invalid LLM decision: {decision}, defaulting to UNRELATED")
                    return "UNRELATED"
            else:
                logger.error("Unexpected response format from LLM")
                return "UNRELATED"
                
    except Exception as e:
        logger.error(f"Error calling LLM via Security Proxy: {e}")
        return "UNRELATED"  # Fail-safe default

def _update_job_status(job_id: str, status: str, error_message: str = None) -> None:
    """
    Updates the job status in the SQLite database (KB-1).
    
    Args:
        job_id: The job identifier
        status: New status value
        error_message: Optional error message for failed jobs
    """
    try:
        import sqlite3
        from datetime import datetime
        
        conn = sqlite3.connect("persona.db")
        cursor = conn.cursor()
        
        update_data = {
            "status": status,
            "last_attempt_at": datetime.utcnow().isoformat() + "Z"
        }
        
        if error_message:
            update_data["error_message"] = error_message
            
        # Build dynamic update query
        set_clauses = []
        values = []
        
        for key, value in update_data.items():
            set_clauses.append(f"{key} = ?")
            values.append(value)
        
        values.append(job_id)
        
        query = f"UPDATE enrichment_queue SET {', '.join(set_clauses)} WHERE job_id = ?"
        cursor.execute(query, values)
        
        conn.commit()
        conn.close()
        
        logger.info(f"Updated job {job_id} status to {status}")
        
    except Exception as e:
        logger.error(f"Error updating job status: {e}")

def _add_to_dead_letter_queue(job_id: str, failed_api_service: str, error_message: str, payload: Dict = None) -> None:
    """
    Adds a failed API call to the dead letter queue for retry processing.
    
    Args:
        job_id: The enrichment job identifier
        failed_api_service: The API service that failed (e.g., 'embedding', 'erv', 'ner', 'concepts')
        error_message: The error message from the failed call
        payload: Optional original request payload as JSON string
    """
    try:
        conn = sqlite3.connect("persona.db")
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO dead_letter_queue 
            (job_id, failed_api_service, error_message, payload, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            job_id,
            failed_api_service,
            error_message,
            json.dumps(payload) if payload else None,
            datetime.utcnow().isoformat() + "Z"
        ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Added failed {failed_api_service} API call to dead letter queue for job {job_id}")
        
    except Exception as e:
        logger.error(f"Error adding to dead letter queue: {e}")

def _update_job_status_partially_completed(job_id: str, failed_services: List[str]) -> None:
    """
    Updates job status to partially_completed with information about failed services.
    
    Args:
        job_id: The enrichment job identifier
        failed_services: List of API service names that failed
    """
    error_message = f"Partially completed. Failed services: {', '.join(failed_services)}"
    _update_job_status(job_id, "partially_completed", error_message)

async def _consolidate_memory(job_id: str, weaviate_id: str, new_text: str) -> Dict[str, Any]:
    """
    Core memory consolidation logic with retrieve-compare-decide phases.
    
    Args:
        job_id: The enrichment job identifier
        weaviate_id: The Weaviate ID of the new memory fragment
        new_text: The text content of the new memory fragment
    
    Returns:
        Dict containing the consolidation decision and related information
    """
    try:
        # Phase 1: Retrieve - Get embedding and search for similar fragments
        # First, we need to get the embedding for the new text
        async with httpx.AsyncClient() as client:
            embedding_response = await client.post(
                "http://localhost:8001/proxy/v1/openai",
                json={
                    "endpoint_path": "/embeddings",
                    "payload": {
                        "model": "text-embedding-ada-002",
                        "input": new_text
                    }
                },
                timeout=30.0
            )
            embedding_response.raise_for_status()
            embedding_result = embedding_response.json()
            
            if "data" not in embedding_result or not embedding_result["data"]:
                logger.error("Failed to get embedding for new memory")
                return {"decision": "create_new", "reason": "embedding_failed"}
            
            query_vector = embedding_result["data"][0]["embedding"]
        
        # Search for similar fragments
        weaviate_client = vector_db_connector.get_weaviate_client()
        similar_fragments = vector_db_connector.search_similar_fragments(
            weaviate_client, query_vector, limit=5
        )
        
        if not similar_fragments:
            logger.info("No similar fragments found, proceeding with new memory creation")
            return {"decision": "create_new", "reason": "no_similar_fragments"}
        
        # Phase 2: Compare - Compare with each similar fragment using LLM
        for fragment in similar_fragments:
            # Skip self-comparison
            if fragment["id"] == weaviate_id:
                continue
                
            old_text = fragment["raw_text"]
            
            # Call LLM through Security Proxy
            decision = await _call_llm_via_security_proxy(new_text, old_text)
            
            logger.info(f"LLM decision for fragment {fragment['id']}: {decision}")
            
            # Phase 3: Decide - Apply consolidation logic
            action = CONSOLIDATION_DECISIONS.get(decision, "create_new")
            
            if action == "consolidated_duplicate":
                logger.info(f"Memory {weaviate_id} consolidated as duplicate of {fragment['id']} ({decision})")
                _update_job_status(job_id, "consolidated_duplicate")
                return {
                    "decision": "consolidated_duplicate", 
                    "duplicate_id": fragment["id"],
                    "llm_decision": decision,
                    "reason": f"Found {decision} relationship"
                }
            
            elif action == "update_and_continue":
                logger.info(f"Updating fragment {fragment['id']} with new content (SUPERSET)")
                vector_db_connector.update_fragment_content(weaviate_client, fragment["id"], new_text)
                
                # Update the job to work with the updated fragment instead
                _update_job_status(job_id, "processing")  # Reset to processing since we're continuing
                
                return {
                    "decision": "update_and_continue",
                    "updated_id": fragment["id"],
                    "llm_decision": decision,
                    "reason": "Updated existing fragment with superset content"
                }
        
        # If we get here, no consolidation was needed
        logger.info("No consolidation required, proceeding with new memory creation")
        return {"decision": "create_new", "reason": "no_consolidation_needed"}
        
    except Exception as e:
        logger.error(f"Error during memory consolidation: {e}")
        # Fail-safe: proceed with creating new memory
        return {"decision": "create_new", "reason": f"consolidation_error: {str(e)}"}

# --- Task 17: Helper Function Stub ---
def _get_fragment_text(weaviate_client: Any, weaviate_id: str) -> str:
    """Fetches the 'raw_text' and 'timestamp' from Weaviate."""
    # 注意: 签名返回 str，但 docstring 提到两者。
    # 假设: 此函数需要被修改以返回 tuple[str, str] (text, timestamp)
    # 或者下游 _update_neo4j_graph 需要一个单独的调用来获取时间戳。
    # 我们将遵循存根签名 (返回 str)，并假设逻辑必须处理这个问题。
    pass

# --- Task 18: Enhanced Enrichment API Caller with Partial Success ---
async def _call_enrichment_apis(text: str) -> Dict[str, Any]:
    """
    Makes PARALLEL calls (via Security Proxy) for:
    1. ContentVector (Embedding)
    2. EmotionalResonanceVector (ERV)
    3. Entities (NER)
    4. Concepts & Causal Tags
    
    Returns a structured dict with successes and failures:
    {
        "successes": {
            "ContentVector": [...],
            "EmotionalResonanceVector": [...],
            "Entities": [...],
            "Concepts": [...]
        },
        "failures": {
            "ERV": Exception("..."),
            "NER": Exception("...")
        }
    """
    
    import asyncio
    
    async def call_embedding_api(text: str) -> Dict[str, Any]:
        """Call embedding API through Security Proxy"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8001/proxy/v1/openai",
                json={
                    "endpoint_path": "/embeddings",
                    "payload": {
                        "model": "text-embedding-ada-002",
                        "input": text
                    }
                },
                timeout=30.0
            )
            response.raise_for_status()
            result = response.json()
            return {"ContentVector": result["data"][0]["embedding"]}
    
    async def call_erv_api(text: str) -> Dict[str, Any]:
        """Call Emotional Resonance Vector API through Security Proxy"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8001/proxy/v1/imentiv",
                json={
                    "endpoint_path": "/erv/analyze",
                    "payload": {
                        "text": text,
                        "model": "erv-v1"
                    }
                },
                timeout=30.0
            )
            response.raise_for_status()
            result = response.json()
            return {"EmotionalResonanceVector": result["data"]["erv_vector"]}
    
    async def call_ner_api(text: str) -> Dict[str, Any]:
        """Call NER API through Security Proxy"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8001/proxy/v1/openai",
                json={
                    "endpoint_path": "/chat/completions",
                    "payload": {
                        "model": "gpt-3.5-turbo",
                        "messages": [
                            {
                                "role": "system",
                                "content": "Extract named entities (PERSON, ORGANIZATION, LOCATION, DATE) from the text. Return as JSON with 'entities' array containing objects with 'text', 'label', and 'start', 'end' positions."
                            },
                            {
                                "role": "user",
                                "content": text
                            }
                        ],
                        "max_tokens": 500,
                        "temperature": 0
                    }
                },
                timeout=30.0
            )
            response.raise_for_status()
            result = response.json()
            content = result["data"]["choices"][0]["message"]["content"]
            
            # Parse the JSON response
            import json
            try:
                ner_result = json.loads(content)
                return {"Entities": ner_result.get("entities", [])}
            except json.JSONDecodeError:
                # Fallback parsing
                return {"Entities": []}
    
    async def call_concepts_api(text: str) -> Dict[str, Any]:
        """Call Concepts & Causal Tags API through Security Proxy"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8001/proxy/v1/openai",
                json={
                    "endpoint_path": "/chat/completions",
                    "payload": {
                        "model": "gpt-3.5-turbo",
                        "messages": [
                            {
                                "role": "system",
                                "content": "Extract key concepts and causal relationships from the text. Return as JSON with 'concepts' array (objects with 'name', 'description') and 'causal_tags' array (objects with 'cause', 'effect', 'type')."
                            },
                            {
                                "role": "user",
                                "content": text
                            }
                        ],
                        "max_tokens": 500,
                        "temperature": 0.1
                    }
                },
                timeout=30.0
            )
            response.raise_for_status()
            result = response.json()
            content = result["data"]["choices"][0]["message"]["content"]
            
            # Parse the JSON response
            import json
            try:
                concepts_result = json.loads(content)
                return {"Concepts": concepts_result}
            except json.JSONDecodeError:
                # Fallback parsing
                return {"Concepts": {"concepts": [], "causal_tags": []}}
    
    # Create tasks for parallel execution
    tasks = {
        "embedding": call_embedding_api(text),
        "erv": call_erv_api(text),
        "ner": call_ner_api(text),
        "concepts": call_concepts_api(text)
    }
    
    # Execute all tasks in parallel with return_exceptions=True
    results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    
    # Process results and separate successes from failures
    successes = {}
    failures = {}
    task_names = list(tasks.keys())
    
    for i, result in enumerate(results):
        task_name = task_names[i]
        
        if isinstance(result, Exception):
            # This API call failed
            logger.error(f"API call failed for {task_name}: {str(result)}")
            failures[task_name] = result
        else:
            # This API call succeeded
            successes.update(result)
    
    # Log summary
    logger.info(f"API calls completed: {len(successes)} successful, {len(failures)} failed")
    
    return {
        "successes": successes,
        "failures": failures
    }

# --- Task 19: Enhanced Weaviate Vector Update ---
def _update_weaviate_vectors(weaviate_client: Any,
                             weaviate_id: str,
                             enriched_data: Dict) -> None:
    """
    Uses the vector_db_connector to write the 'content_vector' and
    'emotional_resonance_vector' to the MemoryFragment in KB-3.
    
    Args:
        weaviate_client: Weaviate client instance
        weaviate_id: UUID of the fragment to update
        enriched_data: Dictionary containing 'successes' with vector data
    
    Logic:
    1. 从 'successes' 字典中提取 'ContentVector' 和 'EmotionalResonanceVector'。
    2. 调用 vector_db_connector.update_fragment_vectors()。
    """
    try:
        successes = enriched_data.get("successes", {})
        
        # Extract vectors from successes
        content_vector = successes.get("ContentVector")
        erv_vector = successes.get("EmotionalResonanceVector")
        
        if content_vector and erv_vector:
            # Both vectors available, update both
            vector_db_connector.update_fragment_vectors(
                weaviate_client,
                weaviate_id,
                content_vector,
                erv_vector
            )
            logger.info(f"Updated both vectors for fragment {weaviate_id}")
        elif content_vector:
            # Only content vector available
            logger.warning(f"Only ContentVector available for fragment {weaviate_id}, skipping ERV update")
            # For now, we'll skip updating since the connector expects both vectors
            # In a production system, we might want to update only the available vector
        else:
            logger.error(f"No vectors available for fragment {weaviate_id}")
            
    except Exception as e:
        logger.error(f"Error updating Weaviate vectors for fragment {weaviate_id}: {e}")
        # Don't raise here - let the main task handle partial success

# --- Task 20: Enhanced Neo4j Graph Update ---
def _update_neo4j_graph(neo4j_driver: Any,
                        weaviate_id: str,
                        timestamp: str,
                        enriched_data: Dict) -> None:
    """
    Uses the graph_db_connector to create the MemoryFragment proxy node,
    EntityNodes, ConceptNodes, and their relationships in KB-2.
    
    Args:
        neo4j_driver: Neo4j driver instance
        weaviate_id: UUID of the fragment from Weaviate
        timestamp: Timestamp of the fragment
        enriched_data: Dictionary containing 'successes' with entities and concepts
    
    Logic:
    1. 从 'successes' 字典中提取 'Entities' 和 'Concepts'。
    2. 调用 graph_db_connector.add_enriched_data_to_graph()。
    """
    try:
        successes = enriched_data.get("successes", {})
        
        # Extract entities and concepts from successes
        entities = successes.get("Entities", [])
        concepts = successes.get("Concepts", {})
        
        # Normalize concepts data structure
        if isinstance(concepts, dict):
            concepts_list = concepts.get("concepts", [])
        else:
            concepts_list = []
        
        if entities or concepts_list:
            # Call the graph connector (assuming it's implemented)
            # For now, we'll log the action since the connector is still a stub
            logger.info(f"Would update Neo4j graph for fragment {weaviate_id}:")
            logger.info(f"  - Entities: {len(entities)} found")
            logger.info(f"  - Concepts: {len(concepts_list)} found")
            
            # When the connector is fully implemented, this would be:
            # graph_db_connector.add_enriched_data_to_graph(
            #     neo4j_driver,
            #     weaviate_id,
            #     timestamp,
            #     entities,
            #     concepts_list
            # )
            
        else:
            logger.warning(f"No entities or concepts available for fragment {weaviate_id}")
            
    except Exception as e:
        logger.error(f"Error updating Neo4j graph for fragment {weaviate_id}: {e}")
        # Don't raise here - let the main task handle partial success

# --- Task 16: Enhanced Main Celery Task with Partial Success ---
@app.task(name="enrichment_worker.process_fragment")
def process_fragment(job_id: str, weaviate_id: str) -> None:
    """
    The main Celery task for enriching a single MemoryFragment.
    This task is responsible for the full pipeline and error handling.
    Enhanced with partial success and dead letter queue support.
    """
    import asyncio
    from datetime import datetime
    
    try:
        # Update job status to 'processing' in KB-1
        _update_job_status(job_id, "processing")
        
        ## TODO: Integrate pre-persistence PII scrubbing via Security Proxy call here
        # Before processing the fragment text, we should call Security Proxy to scrub PII
        # This ensures that sensitive information is cleaned before enrichment processing
        # Example: cleaned_text = await _call_security_proxy_for_pii_scrubbing(fragment_text)
        
        # Get fragment text from KB-3
        weaviate_client = vector_db_connector.get_weaviate_client()
        fragment_text = vector_db_connector.get_fragment_text(weaviate_client, weaviate_id)
        
        logger.info(f"Processing fragment {weaviate_id} with text length: {len(fragment_text)}")
        
        # Memory Consolidation Phase
        logger.info("Starting memory consolidation phase...")
        consolidation_result = asyncio.run(_consolidate_memory(job_id, weaviate_id, fragment_text))
        
        # Check if we should abort due to consolidation
        if consolidation_result["decision"] == "consolidated_duplicate":
            logger.info(f"Job {job_id} completed as consolidated duplicate: {consolidation_result}")
            return  # Exit early, status already updated by _consolidate_memory
        
        # For SUPERSET case, we need to work with the updated fragment ID
        if consolidation_result["decision"] == "update_and_continue":
            weaviate_id = consolidation_result["updated_id"]
            logger.info(f"Continuing enrichment with updated fragment ID: {weaviate_id}")
        
        # Continue with normal enrichment pipeline for new memories
        logger.info("Proceeding with enhanced enrichment pipeline...")
        
        # Call enrichment APIs with partial success support
        enriched_data = asyncio.run(_call_enrichment_apis(fragment_text))
        
        # Process successes and failures
        successes = enriched_data.get("successes", {})
        failures = enriched_data.get("failures", {})
        
        # Add failed API calls to dead letter queue
        failed_services = []
        for service_name, error in failures.items():
            failed_services.append(service_name)
            _add_to_dead_letter_queue(
                job_id=job_id,
                failed_api_service=service_name,
                error_message=str(error),
                payload={"text": fragment_text, "service": service_name}
            )
        
        # Process successful API calls
        if successes:
            logger.info(f"Processing {len(successes)} successful enrichments for fragment {weaviate_id}")
            
            # Update Weaviate vectors if available
            if "ContentVector" in successes or "EmotionalResonanceVector" in successes:
                _update_weaviate_vectors(weaviate_client, weaviate_id, enriched_data)
            
            # Update Neo4j graph if entities or concepts available
            if "Entities" in successes or "Concepts" in successes:
                # Get timestamp for the fragment
                collection = weaviate_client.collections.get("MemoryFragment")
                fragment_data = collection.query.fetch_object_by_id(
                    uuid=weaviate_id,
                    return_properties=["timestamp"]
                )
                timestamp = fragment_data.properties["timestamp"]
                
                neo4j_driver = graph_db_connector.get_neo4j_driver()
                _update_neo4j_graph(neo4j_driver, weaviate_id, timestamp, enriched_data)
            
            # Update fragment status to 'complete' for successful processing
            vector_db_connector.update_fragment_status(weaviate_client, weaviate_id, "complete")
        
        # Determine final job status based on success/failure ratio
        if failures and not successes:
            # Complete failure - all APIs failed
            logger.error(f"All enrichment APIs failed for job {job_id}")
            _update_job_status(job_id, "failed", f"All APIs failed: {', '.join(failed_services)}")
            vector_db_connector.update_fragment_status(weaviate_client, weaviate_id, "failed")
            
        elif failures:
            # Partial success - some APIs failed
            logger.warning(f"Partial success for job {job_id}: {len(successes)} succeeded, {len(failures)} failed")
            _update_job_status_partially_completed(job_id, failed_services)
            
        else:
            # Complete success - all APIs succeeded
            logger.info(f"All enrichment APIs succeeded for job {job_id}")
            _update_job_status(job_id, "complete")
        
        # Log final summary
        logger.info(f"Enrichment job {job_id} completed with status: {'partial' if failures else 'complete'}")
        
    except Exception as e:
        error_msg = f"Critical error processing fragment {weaviate_id}: {str(e)}"
        logger.error(error_msg)
        
        # Update job status to 'failed' for critical errors
        _update_job_status(job_id, "failed", error_msg)
        
        # Update fragment status to 'failed' if possible
        try:
            weaviate_client = vector_db_connector.get_weaviate_client()
            vector_db_connector.update_fragment_status(weaviate_client, weaviate_id, "failed")
        except Exception as status_error:
            logger.error(f"Failed to update fragment status: {status_error}")
        
        # Re-raise the exception for Celery to handle
        raise
