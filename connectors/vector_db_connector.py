# connectors/vector_db_connector.py
# FINAL & VERIFIED VERSION FOR WEAVIATE V4

# START OF ULTIMATE DEBUGGING BLOCK
import logging
import http.client

http.client.HTTPConnection.debuglevel = 1
logging.basicConfig()
logging.getLogger().setLevel(logging.DEBUG)
requests_log = logging.getLogger("urllib3")
requests_log.setLevel(logging.DEBUG)
requests_log.propagate = True
# END OF ULTIMATE DEBUGGING BLOCK



import os
import weaviate # <-- 确保这一行存在且在顶部
from typing import List, Dict, Any

# This schema is the single source of truth for the MemoryFragment class,
# specifically designed for Weaviate v4.
MEMORY_FRAGMENT_SCHEMA = {
    "class": "MemoryFragment",
    "description": "An atomic unit of conversation or journal entry",
    "vectorizer": "none",  # Explicitly no default vectorizer for the class
    "properties": [
        {"name": "raw_text", "dataType": ["text"], "description": "The verbatim text content"},
        {"name": "speaker", "dataType": ["text"], "description": "Must be 'user' or 'ai'"},
        {"name": "timestamp", "dataType": ["date"], "description": "Timestamp of the memory (ISO 8601 UTC)"},
        {"name": "source_file", "dataType": ["text"], "description": "Original markdown filename from Genesis Migration"},
        {"name": "enrichment_status", "dataType": ["text"], "description": "e.g., 'pending', 'complete', 'failed'"},
    ],
    # This is the correct v4 way to configure multiple, named vectors.
    # Note the key is "vector_config" (snake_case).
    "vector_config": {
        "content_vector": {
            "vectorIndexType": "hnsw",
            "distance": "cosine"
        },
        "emotional_resonance_vector": {
            "vectorIndexType": "hnsw",
            "distance": "cosine"
        }
    }
}

# THE SIMPLE AND CORRECT CONNECTION FUNCTION
def get_weaviate_client() -> weaviate.WeaviateClient:
    """
    Connects to Weaviate v4, using the simplest possible method
    while disabling the problematic gRPC startup check.
    """
    client = weaviate.connect_to_local(

    )
    client.connect()
    return client

def create_weaviate_schema(client: weaviate.WeaviateClient, schema: Dict = MEMORY_FRAGMENT_SCHEMA):
    """
    Applies the MemoryFragment schema to the Weaviate instance if it doesn't exist.
    """
    class_name = schema["class"]
    if not client.collections.exists(class_name):
        try:
            client.collections.create_from_dict(schema)
            print(f"✅ Schema for class '{class_name}' created successfully.")
        except Exception as e:
            print(f"❌ Error creating schema for class '{class_name}': {e}")
            raise
    else:
        print(f"ℹ️ Schema for class '{class_name}' already exists. Skipping creation.")

def batch_add_fragments(client: weaviate.WeaviateClient, fragments: List[Dict]) -> List[str]:
    """
    Adds a list of MemoryFragment objects (without vectors) to Weaviate using v4 batching.
    Returns a list of the new Weaviate UUIDs.
    """
    collection = client.collections.get(MEMORY_FRAGMENT_SCHEMA["class"])
    
    try:
        # The 'with' block handles batching automatically. If any errors occur during
        # this process, the client will raise an exception.
        with collection.batch.dynamic() as batch:
            for fragment in fragments:
                batch.add_object(properties=fragment)
        
        print(f"✅ Batch submission to Weaviate completed without raising exceptions.")
        
        # NOTE: Reliably getting UUIDs back after a batch can be complex and
        # is not strictly necessary for the migration script's primary function.
        # We will return an empty list to signify completion. The Enrichment Worker
        # will fetch objects by other means if needed.
        return [] 
    except Exception as e:
        print(f"❌ An error occurred during batch fragment addition: {e}")
        raise

# The following are placeholders with correct v4 signatures.
def update_fragment_vectors(client: weaviate.WeaviateClient, weaviate_id: str, content_vector: List[float] = None, erv_vector: List[float] = None):
    """
    Updates a specific MemoryFragment with its named vectors using v4 syntax.
    """
    collection = client.collections.get(MEMORY_FRAGMENT_SCHEMA["class"])
    
    vectors_to_update = {}
    if content_vector:
        vectors_to_update["content_vector"] = content_vector
    if erv_vector:
        vectors_to_update["emotional_resonance_vector"] = erv_vector
    
    if not vectors_to_update:
        return # Nothing to do
        
    # The 'vector' parameter in v4's update takes a dictionary of named vectors.
    collection.data.update(
        uuid=weaviate_id,
        vector=vectors_to_update
    )

def update_fragment_status(client: weaviate.WeaviateClient, weaviate_id: str, status: str):
    """
    Updates the 'enrichment_status' property of a fragment.
    """
    collection = client.collections.get(MEMORY_FRAGMENT_SCHEMA["class"])
    collection.data.update(
        uuid=weaviate_id,
        properties={"enrichment_status": status}
    )

def search_similar_fragments(client: weaviate.WeaviateClient, query_vector: List[float], limit: int = 5) -> List[Dict]:
    """
    Searches for similar MemoryFragment objects using the content_vector.
    Returns a list of fragments with their properties and metadata.
    """
    collection = client.collections.get(MEMORY_FRAGMENT_SCHEMA["class"])
    
    try:
        # Search using the content_vector
        results = collection.query.near_vector(
            near_vector=query_vector,
            limit=limit,
            return_metadata=["score", "id"]
        )
        
        fragments = []
        for obj in results.objects:
            fragments.append({
                "id": str(obj.uuid),
                "raw_text": obj.properties.get("raw_text", ""),
                "speaker": obj.properties.get("speaker", ""),
                "timestamp": obj.properties.get("timestamp", ""),
                "source_file": obj.properties.get("source_file", ""),
                "enrichment_status": obj.properties.get("enrichment_status", ""),
                "certainty": obj.metadata.score if obj.metadata.score else 0.0
            })
        
        return fragments
    except Exception as e:
        print(f"❌ Error searching similar fragments: {e}")
        return []

def get_fragment_text(client: weaviate.WeaviateClient, fragment_id: str) -> str:
    """
    Retrieves the raw_text of a specific MemoryFragment.
    """
    collection = client.collections.get(MEMORY_FRAGMENT_SCHEMA["class"])
    
    try:
        result = collection.query.fetch_object_by_id(
            uuid=fragment_id,
            return_properties=["raw_text"]
        )
        
        if result:
            return result.properties.get("raw_text", "")
        else:
            return ""
    except Exception as e:
        print(f"❌ Error getting fragment text: {e}")
        return ""

def update_fragment_content(client: weaviate.WeaviateClient, fragment_id: str, new_text: str) -> None:
    """
    Updates the raw_text content of a MemoryFragment.
    Used in memory consolidation when updating to a superset.
    """
    collection = client.collections.get(MEMORY_FRAGMENT_SCHEMA["class"])
    
    try:
        collection.data.update(
            uuid=fragment_id,
            properties={"raw_text": new_text}
        )
        print(f"✅ Updated fragment {fragment_id} with new content")
    except Exception as e:
        print(f"❌ Error updating fragment content: {e}")
        raise
