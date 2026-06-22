"""
Pipeline Step 4: Build Knowledge Graph
Iterates through extracted triplets from 03_extract_graph.py.
For each node, resolves the entity using Qdrant (cosine similarity > 0.90).
Upserts the resolved nodes into Neo4j.
Upserts the relationships between the resolved nodes into Neo4j, appending chunk_id to edge metadata.
"""

import os
import glob
import json
import argparse
import sys
from typing import List, Dict, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.utils.qdrant_client import resolve_entity
from src.utils.neo4j_client import upsert_node, upsert_edge
from src.utils.model import get_embedding

def build_kg_for_chunk(triplets: List[Dict[str, Any]]):
    """
    Process a list of triplets and update Qdrant and Neo4j.
    """
    node_id_map = {} # Maps original node_id to resolved node_id
    
    # 1. Process all nodes (Subjects and Objects)
    for triplet in triplets:
        for node_key in ["subject", "object"]:
            node = triplet.get(node_key)
            if not node or not isinstance(node, dict):
                continue
                
            orig_node_id = node.get("node_id")
            if not orig_node_id or orig_node_id in node_id_map:
                continue # Already processed this node
                
            name = node.get("name", "")
            desc = node.get("description", "")
            node_type = node.get("type", "Entity")
            metadata = node.get("metadata", {})
            
            # B1: Calculate embedding for name + description
            text_to_embed = f"Name: {name}. Description: {desc}"
            try:
                embedding = get_embedding(text_to_embed)
            except Exception as e:
                print(f"Failed to get embedding for node {orig_node_id}: {e}")
                continue
                
            # B2: Compare node with Qdrant, resolve entity
            try:
                resolved_id, is_new = resolve_entity(
                    node_id=orig_node_id,
                    name=name,
                    description=desc,
                    embedding=embedding,
                    similarity_threshold=0.8
                )
                node_id_map[orig_node_id] = resolved_id
            except Exception as e:
                print(f"Failed to resolve entity {orig_node_id} in Qdrant: {e}")
                continue
                
            # B3: Update Neo4j (Node)
            # We want to keep original properties, passing everything except node_id and type.
            node_props = {k: v for k, v in node.items() if k not in ["node_id", "type", "metadata"]}
            metadata = node.get("metadata", {})
            if isinstance(metadata, dict):
                for mk, mv in metadata.items():
                    if isinstance(mv, dict) or (isinstance(mv, list) and any(isinstance(x, (dict, list)) for x in mv)):
                        node_props[mk] = json.dumps(mv, ensure_ascii=False)
                    else:
                        node_props[mk] = mv
            elif metadata:
                node_props["metadata"] = json.dumps(metadata, ensure_ascii=False) if isinstance(metadata, (list, dict)) else str(metadata)
                
            try:
                upsert_node(node_id=resolved_id, label=node_type, properties=node_props)
            except Exception as e:
                print(f"Failed to upsert node {resolved_id} to Neo4j: {e}")
                continue
                
    # 2. Process Relationships
    for triplet in triplets:
        rel = triplet.get("relationship")
        if not rel or not isinstance(rel, dict):
            continue
            
        orig_source_id = rel.get("source_node")
        orig_target_id = rel.get("target_node")
        
        resolved_source_id = node_id_map.get(orig_source_id)
        resolved_target_id = node_id_map.get(orig_target_id)
        
        if not resolved_source_id or not resolved_target_id:
            # Skip if we couldn't resolve either node
            continue
            
        edge_type = rel.get("type", "RELATED_TO")
        desc = rel.get("description", "")
        
        # Get chunk_id from subject metadata if available
        chunk_id = None
        subj = triplet.get("subject", {})
        if isinstance(subj, dict):
            subj_meta = subj.get("metadata", {})
            chunk_ids = subj_meta.get("chunk_id", [])
            if chunk_ids and isinstance(chunk_ids, list):
                chunk_id = chunk_ids[0]
                
        # Extract edge_id if it exists
        edge_id = rel.get("edge_id")
        
        # Start with all relationship properties (except those handled explicitly)
        edge_props = {k: v for k, v in rel.items() if k not in ["source_node", "target_node", "type", "edge_id", "metadata"]}
        
        # Merge metadata
        metadata = rel.get("metadata", {})
        if isinstance(metadata, dict):
            for mk, mv in metadata.items():
                if isinstance(mv, dict) or (isinstance(mv, list) and any(isinstance(x, (dict, list)) for x in mv)):
                    edge_props[mk] = json.dumps(mv, ensure_ascii=False)
                else:
                    edge_props[mk] = mv
        elif metadata:
            edge_props["metadata"] = json.dumps(metadata, ensure_ascii=False) if isinstance(metadata, (list, dict)) else str(metadata)
            
        if chunk_id and "chunk_id" not in edge_props:
            edge_props["chunk_id"] = chunk_id
            
        try:
            upsert_edge(
                source_id=resolved_source_id,
                target_id=resolved_target_id,
                edge_type=edge_type,
                properties=edge_props,
                edge_id=edge_id
            )
        except Exception as e:
            print(f"Failed to upsert edge between {resolved_source_id} and {resolved_target_id}: {e}")

if __name__ == "__main__":
    import importlib
    extract_graph = importlib.import_module("src.pipeline.03_extract_graph")
    extract_graph_for_chunk = extract_graph.extract_graph_for_chunk

    parser = argparse.ArgumentParser(description="End-to-End Build KG Pipeline")
    parser.add_argument("--raw_chunks_file", type=str, required=True, help="Path to raw chunks JSON file")
    parser.add_argument("--ontology_file", type=str, default=None, help="Optional: Path to ontology JSON")
    parser.add_argument("--summary_file", type=str, default=None, help="Optional: Path to summary JSON")
    
    args = parser.parse_args()
    
    print(f"Loading raw chunks from {args.raw_chunks_file}...")
    with open(args.raw_chunks_file, "r", encoding="utf-8") as f:
        chunks_data = json.load(f)
        
    if isinstance(chunks_data, dict):
        chunks_data = [chunks_data]
        
    try:
        from tqdm import tqdm
    except ImportError:
        def tqdm(iterable, **kwargs): return iterable
        
    for chunk in tqdm(chunks_data, desc="Building KG from chunks"):
        chunk_id = chunk.get("chunk_id", "unknown")
        
        try:
            triplets = extract_graph_for_chunk(chunk, args.ontology_file, args.summary_file)
            
            if not triplets:
                continue
                
            build_kg_for_chunk(triplets)
        except Exception as e:
            try:
                tqdm.write(f"Error processing chunk {chunk_id}: {e}")
            except:
                print(f"Error processing chunk {chunk_id}: {e}")
