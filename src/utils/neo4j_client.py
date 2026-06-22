"""
Neo4j Client Utility
Provides a simple procedural interface to connect to Neo4j and execute Cypher queries.
Credentials should be provided via environment variables:
- NEO4J_URI
- NEO4J_USER
- NEO4J_PASSWORD
"""

import os
from typing import List, Dict, Any, Optional
from neo4j import GraphDatabase, Driver
from dotenv import load_dotenv

load_dotenv()

# Global driver instance
_driver: Optional[Driver] = None

def get_driver() -> Driver:
    """
    Get or create the Neo4j driver instance.
    """
    global _driver
    if _driver is None:
        uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        user = os.environ.get("NEO4J_USERNAME", os.environ.get("NEO4J_USER", "neo4j"))
        password = os.environ.get("NEO4J_PASSWORD", "password")
        _driver = GraphDatabase.driver(uri, auth=(user, password))
    return _driver

def execute_query(query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Execute a single Cypher query and return the results.
    """
    driver = get_driver()
    with driver.session() as session:
        result = session.run(query, parameters or {})
        return [record.data() for record in result]

def execute_batch(query: str, batch_data: List[Dict[str, Any]]) -> None:
    """
    Execute a Cypher query for a batch of data. 
    The Cypher query should expect a parameter named $batch which is a list of maps,
    e.g., UNWIND $batch AS row ...
    """
    driver = get_driver()
    with driver.session() as session:
        def _do_batch(tx):
            tx.run(query, parameters={"batch": batch_data})
            
        session.execute_write(_do_batch)

def close_driver() -> None:
    """
    Close the global Neo4j driver connection.
    """
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None

def upsert_node(node_id: str, label: str, properties: Dict[str, Any]) -> None:
    """
    Upsert a Node in Neo4j using MERGE on node_id.
    Updates the properties of the node and intelligently merges array properties for provenance.
    """
    # Sanitize label to prevent injection (labels can't be parameterized)
    label = "".join(c for c in label if c.isalnum() or c == '_')
    if not label:
        label = "Entity"
        
    # Extract provenance arrays to handle them manually
    chunk_ids = properties.pop("chunk_id", [])
    if isinstance(chunk_ids, str): chunk_ids = [chunk_ids]
    
    source_filenames = properties.pop("source_filename", [])
    if isinstance(source_filenames, str): source_filenames = [source_filenames]
        
    query = f"""
    MERGE (n:`{label}` {{id: $node_id}})
    ON CREATE SET n += $properties,
                  n.description = $description,
                  n.chunk_id = coalesce($chunk_ids, []),
                  n.source_filename = coalesce($source_filenames, [])
    ON MATCH SET n += $properties,
                 n.description = CASE 
                                   WHEN $description = '' THEN n.description
                                   WHEN n.description IS NULL THEN $description
                                   WHEN n.description CONTAINS $description THEN n.description
                                   ELSE n.description + '\\n' + $description 
                                 END,
                 n.chunk_id = coalesce(n.chunk_id, []) + [x IN coalesce($chunk_ids, []) WHERE NOT x IN coalesce(n.chunk_id, [])],
                 n.source_filename = coalesce(n.source_filename, []) + [x IN coalesce($source_filenames, []) WHERE NOT x IN coalesce(n.source_filename, [])]
    """
    
    # Do not overwrite the ID property
    description = properties.pop("description", "")
    props_to_set = {k: v for k, v in properties.items() if k != "id"}
    execute_query(query, {
        "node_id": node_id, 
        "properties": props_to_set,
        "description": description,
        "chunk_ids": chunk_ids,
        "source_filenames": source_filenames
    })

def upsert_edge(source_id: str, target_id: str, edge_type: str, properties: Dict[str, Any], edge_id: Optional[str] = None) -> None:
    """
    Upsert an Edge in Neo4j using MERGE between source and target nodes.
    If the edge exists, append the new chunk_id to its chunk_id array for provenance.
    """
    edge_type = "".join(c for c in edge_type if c.isalnum() or c == '_').upper()
    if not edge_type:
        edge_type = "RELATED_TO"
        
    chunk_ids = properties.pop("chunk_id", [])
    if isinstance(chunk_ids, str): chunk_ids = [chunk_ids]
    
    source_filenames = properties.pop("source_filename", [])
    if isinstance(source_filenames, str): source_filenames = [source_filenames]

    description = properties.pop("description", "")
    props_to_set = {k: v for k, v in properties.items() if k != "id" and k != "edge_id"}
    
    # Use edge_id only on create to avoid duplicate edges between same nodes
    query = f"""
    MATCH (source {{id: $source_id}})
    MATCH (target {{id: $target_id}})
    MERGE (source)-[r:`{edge_type}`]->(target)
    ON CREATE SET r += $properties,
                  r.id = $edge_id,
                  r.description = $description,
                  r.chunk_ids = coalesce($chunk_ids, []),
                  r.source_filenames = coalesce($source_filenames, [])
    ON MATCH SET r += $properties,
                 r.description = CASE 
                                   WHEN $description = '' THEN r.description
                                   WHEN r.description IS NULL THEN $description
                                   WHEN r.description CONTAINS $description THEN r.description
                                   ELSE r.description + '\\n' + $description 
                                 END,
                 r.chunk_ids = coalesce(r.chunk_ids, []) + [x IN coalesce($chunk_ids, []) WHERE NOT x IN coalesce(r.chunk_ids, [])],
                 r.source_filenames = coalesce(r.source_filenames, []) + [x IN coalesce($source_filenames, []) WHERE NOT x IN coalesce(r.source_filenames, [])]
    """
    
    execute_query(query, {
        "source_id": source_id, 
        "target_id": target_id, 
        "edge_id": edge_id,
        "properties": props_to_set,
        "description": description,
        "chunk_ids": chunk_ids,
        "source_filenames": source_filenames
    })

if __name__ == "__main__":
    print("Testing Neo4j Client...")
    try:
        sample = {
            "subject": {
                "node_id": "node_T3BlbkNsYXccc",
                "name": "OpenClawcc",
                "type": "Framework",
                "description": "An open-source AI agent framework that operates locally and enables code agents to execute system-level tool calls.",
                "metadata": {
                    "chunk_id": ["e53ee8bd-df74-421c-a1db-fe2f74e91b80_chunk_0"],
                    "source_filename": ["2603.10387v1.pdf"],
                    "date": "2026-06-19T11:19:54Z"
                }
            },
            "relationship": {
                "source_node": "node_T3BlbkNsYXccc",
                "target_node": "node_T3BlbkNsYXc",
                "type": "IMPLEMENTES",
                "description": "The OpenClaw framework implements the architecture of a CodeAgent that autonomously executes shell commands on behalf of users.",
                "edge_id": "edge_T3BlbkNsYXdfSU1QTEVNRU5URVNfT3BlbkNsYXc"
            },
            "object": {
                "node_id": "node_T3BlbkNsYXc",
                "name": "OpenClaw",
                "type": "CodeAgent",
                "description": "An autonomous software entity powered by a LargeLanguageModel that actively performs system-level operations such as shell commands, shifting from passive code completion to active system manipulation.",
                "metadata": {
                    "chunk_id": ["e53ee8bd-df74-421c-a1db-fe2f74e91b80_chunk_0"],
                    "source_filename": ["2603.10387v1.pdf"],
                    "date": "2026-06-19T11:19:54Z"
                }
            }
        }
        
        # 1. Upsert Subject
        subj = sample["subject"]
        subj_props = {k: v for k, v in subj.items() if k not in ["node_id", "type", "metadata"]}
        subj_meta = subj.get("metadata", {})
        if isinstance(subj_meta, dict): subj_props.update(subj_meta)
        else: subj_props["metadata"] = subj_meta
        print(f"Upserting Subject Node: {subj['node_id']}")
        upsert_node(subj["node_id"], subj["type"], subj_props)
        
        # 2. Upsert Object
        obj = sample["object"]
        obj_props = {k: v for k, v in obj.items() if k not in ["node_id", "type", "metadata"]}
        obj_meta = obj.get("metadata", {})
        if isinstance(obj_meta, dict): obj_props.update(obj_meta)
        else: obj_props["metadata"] = obj_meta
        print(f"Upserting Object Node: {obj['node_id']}")
        upsert_node(obj["node_id"], obj["type"], obj_props)
        
        # 3. Upsert Edge
        rel = sample["relationship"]
        edge_id = rel.get("edge_id")
        edge_props = {k: v for k, v in rel.items() if k not in ["source_node", "target_node", "type", "edge_id", "metadata"]}
        rel_meta = rel.get("metadata", {})
        if isinstance(rel_meta, dict): edge_props.update(rel_meta)
        else: edge_props["metadata"] = rel_meta
        print(f"Upserting Edge: {rel['type']}")
        upsert_edge(rel["source_node"], rel["target_node"], rel["type"], edge_props, edge_id=edge_id)
        
        print("Test complete. Check your Neo4j database.")
    except Exception as e:
        print(f"Error testing Neo4j Client: {e}")
    finally:
        close_driver()
