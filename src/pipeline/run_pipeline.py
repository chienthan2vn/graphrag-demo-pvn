"""
End-to-End GraphRAG Pipeline Runner
Coordinates all steps from PDF extraction to Knowledge Graph construction.
"""

import os
import sys
import argparse
import json
import importlib

# Ensure project root is in path (3 levels up: run_pipeline.py -> pipeline -> src -> root)
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Import Step 1
from src.pipeline.step1_extract_pdf import process_pdf

# Use importlib for files starting with numbers
summarize_mod = importlib.import_module("src.pipeline.01_summarize")
process_document = summarize_mod.process_document

ontology_mod = importlib.import_module("src.pipeline.02_generate_ontology")
generate_ontology = ontology_mod.generate_ontology

extract_graph_mod = importlib.import_module("src.pipeline.03_extract_graph")
extract_graph_for_chunk = extract_graph_mod.extract_graph_for_chunk

build_kg_mod = importlib.import_module("src.pipeline.04_build_kg")
build_kg_for_chunk = build_kg_mod.build_kg_for_chunk

class TeeLogger:
    def __init__(self, filepath):
        self.file = open(filepath, "w", encoding="utf-8")
        self.terminal = sys.stdout
        
    def write(self, message):
        self.terminal.write(message)
        self.file.write(message)
        self.flush()
        
    def flush(self):
        self.terminal.flush()
        self.file.flush()
        
    def close(self):
        self.file.close()

def run_pipeline(pdf_path: str):
    # Check if PDF exists before creating files
    if not os.path.exists(pdf_path):
        print(f"Error: PDF file '{pdf_path}' not found.")
        return
        
    filename = os.path.basename(pdf_path)
    name = os.path.splitext(filename)[0]
    
    # Setup temp dir and logging
    os.makedirs("temp", exist_ok=True)
    log_path = os.path.join("temp", f"{name}_pipeline.log")
    tee = TeeLogger(log_path)
    original_stdout = sys.stdout
    original_stderr = sys.stderr
    sys.stdout = tee
    sys.stderr = tee
    
    try:
        print(f"=== Starting End-to-End GraphRAG Pipeline ===")
        print(f"Target Document: {pdf_path}")
        print(f"Logging to: {log_path}")
    
        # Define paths
        raw_chunks_dir = "data/raw_chunks"
        raw_chunks_file = os.path.join(raw_chunks_dir, f"{name}_chunks.json")
        summary_dir = "data/summary"
        ontology_dir = "data/ontology"
        
        # ---------------------------------------------------------
        # STEP 1: PDF Extraction & Chunking
        # ---------------------------------------------------------
        print("\n[Step 1/4] Extracting PDF and Chunking...")
        process_pdf(pdf_path, raw_chunks_dir, chunk_size=250, overlap=50)
        
        if not os.path.exists(raw_chunks_file):
            print(f"Error: Failed to generate chunks at {raw_chunks_file}")
            return
            
        # Read chunks to get document_id
        with open(raw_chunks_file, 'r', encoding='utf-8') as f:
            chunks_data = json.load(f)
            
        if not chunks_data:
            print("Error: No chunks extracted.")
            return
            
        document_id = chunks_data[0].get("document_id")
        summary_file = os.path.join(summary_dir, f"{document_id}.json")
        ontology_file = os.path.join(ontology_dir, f"{document_id}_ontology.json")
        
        # ---------------------------------------------------------
        # STEP 2: Summarization & Metadata Extraction
        # ---------------------------------------------------------
        print("\n[Step 2/4] Summarizing document and extracting metadata...")
        process_document(raw_chunks_file, summary_dir)
        
        if not os.path.exists(summary_file):
            print(f"Error: Failed to generate summary at {summary_file}")
            return
            
        # ---------------------------------------------------------
        # STEP 3: Domain-Specific Ontology Generation
        # ---------------------------------------------------------
        print("\n[Step 3/4] Generating Domain-Specific Ontology...")
        generate_ontology(summary_file, ontology_dir)
        
        # ---------------------------------------------------------
        # STEP 4: Graph Extraction & Knowledge Graph Construction
        # ---------------------------------------------------------
        print("\n[Step 4/4] Extracting Graph and Upserting to Qdrant & Neo4j...")
        
        try:
            from tqdm import tqdm
        except ImportError:
            def tqdm(iterable, **kwargs): return iterable

        all_triplets = []
        for chunk in tqdm(chunks_data, desc="Building Knowledge Graph"):
            chunk_id = chunk.get("chunk_id", "unknown")
            try:
                # Extract Triplets via LLM
                triplets = extract_graph_for_chunk(chunk, ontology_file, summary_file)
                
                if not triplets:
                    continue
                    
                all_triplets.extend(triplets)
                    
                # Embed via Qdrant & Store via Neo4j
                build_kg_for_chunk(triplets)
            except Exception as e:
                try:
                    tqdm.write(f"Error processing chunk {chunk_id}: {e}")
                except:
                    print(f"Error processing chunk {chunk_id}: {e}")
                    
        # Save aggregated triplets to temp/{name}.json
        sro_output_file = os.path.join("temp", f"{name}.json")
        with open(sro_output_file, "w", encoding="utf-8") as f:
            json.dump(all_triplets, f, indent=2, ensure_ascii=False)
        print(f"\nSaved {len(all_triplets)} extracted triplets to {sro_output_file}")

        print("\n=== Pipeline Execution Completed Successfully! ===")
    finally:
        sys.stdout = original_stdout
        sys.stderr = original_stderr
        tee.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run End-to-End GraphRAG Pipeline")
    parser.add_argument("pdf_path", help="Path to the input PDF file")
    
    args = parser.parse_args()
    run_pipeline(args.pdf_path)
