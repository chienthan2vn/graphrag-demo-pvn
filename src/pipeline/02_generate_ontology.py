import os
import json
import glob
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.utils.model import generate_text
from src.prompts.ontology_generation_prompts import GENERATE_ONTOLOGY_SYSTEM_PROMPT, GENERATE_ONTOLOGY_USER_PROMPT

def generate_ontology(summary_file_path: str, output_dir: str):
    """Call LLM to generate an ontology JSON based on document summary."""
    os.makedirs(output_dir, exist_ok=True)
    
    doc_id = os.path.basename(summary_file_path).split(".")[0]
    out_path = os.path.join(output_dir, f"{doc_id}_ontology.json")
    
    if os.path.exists(out_path):
        print(f"Ontology already exists in cache: {out_path}. Skipping generation.")
        return
        
    with open(summary_file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    document_summary = data.get("summary", "")
    domain_name = ", ".join(data.get("domain_name", [])) if isinstance(data.get("domain_name"), list) else data.get("domain_name", "")
    doc_type = data.get("doc_type", "")
    
    user_prompt = GENERATE_ONTOLOGY_USER_PROMPT.format(
        summary=document_summary,
        domain_name=domain_name,
        doc_type=doc_type
    )
    
    print(f"Generating Ontology for Domain: {domain_name}, Type: {doc_type}...")
    response = generate_text(user_prompt, system_prompt=GENERATE_ONTOLOGY_SYSTEM_PROMPT)
    
    try:
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.endswith("```"):
            response = response[:-3]
        ontology = json.loads(response.strip())
        
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(ontology, f, indent=2)
            
        print(f"Ontology saved successfully to {out_path}")
    except json.JSONDecodeError:
        print("Failed to decode JSON. Raw output:")
        print(response)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate ontology from summary JSON.")
    parser.add_argument("--summary_file", type=str, required=True, help="Path to the summary JSON file")
    parser.add_argument("--output_dir", type=str, default="data/ontology", help="Directory to save the ontology JSON")
    args = parser.parse_args()
    
    generate_ontology(args.summary_file, args.output_dir)
