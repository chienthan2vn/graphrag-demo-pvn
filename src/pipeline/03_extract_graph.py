import os
import json
import argparse
import sys
import base64
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.utils.model import generate_text
from src.prompts.graph_extraction_prompts import GRAPH_EXTRACTION_SYSTEM_PROMPT_TEMPLATE, GRAPH_EXTRACTION_USER_PROMPT_PREFIX

def generate_id(prefix: str, text: str) -> str:
    """Encode text to a base64 string to be used as an ID."""
    encoded_bytes = base64.urlsafe_b64encode(text.strip().encode("utf-8"))
    return f"{prefix}_{encoded_bytes.decode('utf-8').rstrip('=')}"

def assemble_system_prompt(summary_file_path: str, ontology_file_path: str, output_dir: str = "data/prompt") -> str:
    """Read summary and ontology to construct the final static System Prompt. Caches to output_dir."""
    os.makedirs(output_dir, exist_ok=True)
    doc_id = os.path.basename(summary_file_path).split(".")[0]
    out_path = os.path.join(output_dir, f"{doc_id}_prompt.txt")
    
    if os.path.exists(out_path):
        with open(out_path, "r", encoding="utf-8") as f:
            return f.read()

    with open(summary_file_path, "r", encoding="utf-8") as f:
        summary_data = json.load(f)
        
    with open(ontology_file_path, "r", encoding="utf-8") as f:
        ontology_data = json.load(f)
        
    # document_summary = summary_data.get("summary", "")
    domain_name = ", ".join(summary_data.get("domain_name", [])) if isinstance(summary_data.get("domain_name"), list) else summary_data.get("domain_name", "")
    doc_type = summary_data.get("doc_type", "")
    
    # Format Node Types
    node_types_str = ""
    for i, nt in enumerate(ontology_data.get("node_types", [])):
        node_types_str += f"{i+1}. **{nt.get('type', '')}**: {nt.get('description', '')}\n"
        
    # Format Edge Types
    edge_types_str = ""
    for et in ontology_data.get("edge_types", []):
        source = et.get("source_node", "")
        target = et.get("target_node", "")
        edge_types_str += f"- `{et.get('type', '')}`: Source: `{source}` -> Target: `{target}`. {et.get('description', '')}\n"
        
    # Format Extraction Rules
    extraction_rules_str = ""
    rules_data = ontology_data.get("extraction_rules", {})
    if isinstance(rules_data, dict):
        for rule_category, rules in rules_data.items():
            extraction_rules_str += f"**{rule_category.replace('_', ' ').title()}**:\n"
            if isinstance(rules, list):
                for rule in rules:
                    extraction_rules_str += f"- {rule}\n"
            else:
                extraction_rules_str += f"- {rules}\n"
            extraction_rules_str += "\n"

    system_prompt = GRAPH_EXTRACTION_SYSTEM_PROMPT_TEMPLATE.format(
        doc_type=doc_type,
        domain_name=domain_name,
        ontology_node_types=node_types_str.strip(),
        ontology_edge_types=edge_types_str.strip(),
        ontology_extraction_rules=extraction_rules_str.strip()
    )
    
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(system_prompt)
        
    return system_prompt

def extract_graph_for_chunk(chunk_data: dict, ontology_file_path: str = None, summary_file_path: str = None) -> list:
    """
    Extract S-R-O triplets for a single chunk.
    Assembles the system prompt (with caching) and calls the LLM.
    """
    document_id = chunk_data.get("document_id", "Unknown")
    source_filename = chunk_data.get("source_filename", "Unknown")
    chunk_id = chunk_data.get("chunk_id", "Unknown")
    chunk_text = chunk_data.get("text", "")
    
    if not ontology_file_path:
        ontology_file_path = os.path.join("data", "ontology", f"{document_id}_ontology.json")
    if not summary_file_path:
        summary_file_path = os.path.join("data", "summary", f"{document_id}.json")
        
    if not os.path.exists(ontology_file_path):
        raise FileNotFoundError(f"Ontology file not found at {ontology_file_path}")
    if not os.path.exists(summary_file_path):
        raise FileNotFoundError(f"Summary file not found at {summary_file_path}")
        
    # Get the assembled system prompt (from cache if exists)
    system_prompt = assemble_system_prompt(summary_file_path, ontology_file_path)
    
    with open(summary_file_path, "r", encoding="utf-8") as f:
        summary_data = json.load(f)
    document_date = summary_data.get("date", "")
    
    user_prompt = GRAPH_EXTRACTION_USER_PROMPT_PREFIX + chunk_text
    
    try:
        response = generate_text(user_prompt, system_prompt=system_prompt)
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.endswith("```"):
            response = response[:-3]
        
        triplets = json.loads(response.strip())
        
        if not isinstance(triplets, list):
            print(f"Warning: Expected a list of triplets for chunk {chunk_id}, got {type(triplets)}.")
            return []
            
        # Inject metadata and hash IDs
        for triplet in triplets:
            if not isinstance(triplet, dict):
                continue
                
            subject = triplet.get("subject")
            obj = triplet.get("object")
            rel = triplet.get("relationship")
            
            # Generate node IDs by encoding the name
            subj_name = subject.get("name", "") if isinstance(subject, dict) else ""
            obj_name = obj.get("name", "") if isinstance(obj, dict) else ""
            
            if subject and isinstance(subject, dict) and subj_name:
                subject["node_id"] = generate_id(f"node_{subject.get('type', 'Unknown')}", subj_name)
                
            if obj and isinstance(obj, dict) and obj_name:
                obj["node_id"] = generate_id(f"node_{obj.get('type', 'Unknown')}", obj_name)
                
            # Update relationship pointers and generate edge ID by encoding
            if rel and isinstance(rel, dict) and subj_name and obj_name:
                rel["source_node"] = generate_id(f"node_{subject.get('type', 'Unknown')}", subj_name)
                rel["target_node"] = generate_id(f"node_{obj.get('type', 'Unknown')}", obj_name)
                
                rel_type = rel.get("type", "")
                edge_text = f"{subj_name}_{rel_type}_{obj_name}"
                rel["edge_id"] = generate_id(f"edge_{rel_type}", edge_text)

            for node_key in ["subject", "object"]:
                node = triplet.get(node_key)
                if node and isinstance(node, dict):
                    if "metadata" not in node:
                        node["metadata"] = {}
                    node["metadata"]["chunk_id"] = [chunk_id]
                    node["metadata"]["source_filename"] = [source_filename]
                    if document_date:
                        node["metadata"]["date"] = document_date
                        
        return triplets
        
    except json.JSONDecodeError:
        print(f"Failed to decode JSON for chunk {chunk_id}.")
        return []
    except Exception as e:
        print(f"Error processing chunk {chunk_id}: {str(e)}")
        return []

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Assemble Prompt and Extract Graph for a Single Chunk.")
    parser.add_argument("--chunk_file", type=str, required=True, help="Path to the JSON file containing a SINGLE chunk object")
    parser.add_argument("--ontology_file", type=str, default=None, help="Optional: Path to the ontology JSON file (auto-located if omitted)")
    parser.add_argument("--summary_file", type=str, default=None, help="Optional: Path to the summary JSON file (auto-located if omitted)")
    parser.add_argument("--output_file", type=str, default=None, help="Optional: Path to save the resulting triplets JSON")
    args = parser.parse_args()
    
    with open(args.chunk_file, "r", encoding="utf-8") as f:
        chunk_data = json.load(f)
        
    chunk_obj = chunk_data[0] if isinstance(chunk_data, list) else chunk_data
    triplets = extract_graph_for_chunk(chunk_obj, args.ontology_file, args.summary_file)
    
    chunk_id = chunk_obj.get("chunk_id", "unknown_chunk")
    output_file = args.output_file if args.output_file else os.path.join("data", "graph", f"{chunk_id}_graph.json")
    
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    json_bytes = json.dumps(triplets, indent=2, ensure_ascii=False).encode("utf-8")
    Path(output_file).write_bytes(json_bytes)
    
    print(f"Extracted {len(triplets)} triplets for chunk {chunk_id}")
