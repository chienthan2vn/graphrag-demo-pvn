"""
Qdrant Client Utility
Provides interface to connect to Qdrant, setup collections, and perform entity resolution.
Credentials should be provided via environment variables:
- QDRANT_URL
- QDRANT_API_KEY
"""

import os
import uuid
from typing import List, Dict, Any, Optional, Tuple
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, ScoredPoint
from dotenv import load_dotenv

load_dotenv()

# Global client instance
_client: Optional[QdrantClient] = None
COLLECTION_NAME = "graph_entities"

def get_qdrant_client() -> QdrantClient:
    """
    Get or create the Qdrant client instance.
    """
    global _client
    if _client is None:
        url = os.environ.get("QDRANT_URL")
        api_key = os.environ.get("QDRANT_API_KEY")
        if url and api_key:
            _client = QdrantClient(url=url, api_key=api_key)
        else:
            # Fallback to local memory if not provided
            _client = QdrantClient(":memory:")
    return _client

def setup_collection(vector_size: int = 3072):
    """
    Ensure the collection exists. 
    NVIDIA nv-embed-v1 produces 3072 dimensional embeddings, but we take it dynamically.
    """
    client = get_qdrant_client()
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )

def generate_point_id(node_id: str) -> str:
    """
    Qdrant requires UUIDs or integers for point IDs.
    Generate a deterministic UUID based on the node_id string.
    """
    return str(uuid.uuid5(uuid.NAMESPACE_URL, node_id))

def search_entity(embedding: List[float], limit: int = 1) -> List[ScoredPoint]:
    """
    Search Qdrant for a similar entity using the provided embedding.
    """
    client = get_qdrant_client()
    setup_collection(len(embedding))
    
    hits = client.query_points(
        collection_name=COLLECTION_NAME,
        query=embedding,
        limit=limit
    ).points
    return hits

def upsert_entity(node_id: str, embedding: List[float], payload: Dict[str, Any]) -> str:
    """
    Upsert an entity into Qdrant. Returns the generated Qdrant point ID.
    """
    client = get_qdrant_client()
    setup_collection(len(embedding))
    
    point_id = generate_point_id(node_id)
    
    # Store original node_id in payload for mapping back
    payload["node_id"] = node_id
    
    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            PointStruct(
                id=point_id,
                vector=embedding,
                payload=payload
            )
        ]
    )
    return point_id

def resolve_entity(node_id: str, name: str, description: str, embedding: List[float], similarity_threshold: float = 0.90) -> Tuple[str, bool]:
    """
    Resolve an entity against existing entities in Qdrant.
    Returns a tuple: (resolved_node_id, is_new_entity)
    """
    hits = search_entity(embedding, limit=1)
    
    if hits and hits[0].score >= similarity_threshold:
        # Match found! Return the existing node_id (from payload)
        matched_node_id = hits[0].payload.get("node_id") if hits[0].payload else None
        if not matched_node_id:
            matched_node_id = node_id # Fallback
            
        return matched_node_id, False
        
    # No match found, or below threshold -> Insert new entity
    payload = {
        "name": name,
        "description": description
    }
    upsert_entity(node_id, embedding, payload)
    return node_id, True

if __name__ == "__main__":
    # Simple manual verification
    print("Testing Qdrant Client...")
    test_node_id = "node_dGVzdA"
    test_name = "Test Node"
    test_desc = "This is a test node."
    test_embed = [0.1] * 4096  # Dummy embedding
    
    resolved_id, is_new = resolve_entity(test_node_id, test_name, test_desc, test_embed)
    print(f"First resolution: Resolved ID = {resolved_id}, Is New = {is_new}")
    
    # Second time should match
    resolved_id2, is_new2 = resolve_entity(test_node_id + "_dup", test_name, "Duplicate desc", test_embed)
    print(f"Second resolution: Resolved ID = {resolved_id2}, Is New = {is_new2}")
