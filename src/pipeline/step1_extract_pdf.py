"""
Step 1: Ingestion & Chunking
Reads a PDF document using PyMuPDF (fitz), extracts text,
and chunks the content into fixed-size tokens with overlap.
Saves the extracted chunks and metadata to a JSON file (Document Store).
"""
import os
import sys
import json
import uuid
import logging
from typing import List, Dict, Any
from datetime import datetime
import pymupdf4llm
from pathlib import Path
from dotenv import load_dotenv

# Add src to path so we can import utils
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.chunking import chunk_text

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def extract_pdf_content(pdf_path: str) -> str:
    """
    Extract all text from a PDF file using PyMuPDF.
    Combines text from all pages to allow cross-page chunking.
    """
    logging.info(f"Extracting content from PDF: {pdf_path}")
    name = pdf_path.split("\\")[-1].split("/")[-1].replace(".pdf", "")
    md_content = pymupdf4llm.to_markdown(pdf_path)
    Path(f"data/processed/{name}.md").write_bytes(md_content.encode())
    return md_content

def process_pdf(pdf_path: str, output_dir: str, chunk_size: int = 250, overlap: int = 50):
    """
    End-to-end processing of a PDF file: extraction, chunking, and JSON export.
    """
    load_dotenv()
    
    if not os.path.exists(pdf_path):
        logging.error(f"File not found: {pdf_path}")
        return
        
    name = pdf_path.split("\\")[-1].split("/")[-1].replace(".pdf", "")
    # Extract
    if os.path.exists(f"data/processed/{name}.md"):
        logging.info(f"Found pre-extracted content for {name}")
        with open(f"data/processed/{name}.md", 'r', encoding='utf-8') as f:
            text = f.read()
    else:
        text = extract_pdf_content(pdf_path)
    
    # Chunk
    if os.path.exists(f"data/raw_chunks/{name}_chunks.json"):
        logging.info(f"Found pre-chunked content for {name}")
        with open(f"data/raw_chunks/{name}_chunks.json", 'r', encoding='utf-8') as f:
            chunks = json.load(f)
    else:
        logging.info(f"Chunking text (size: {chunk_size}, overlap: {overlap})")
        chunks = chunk_text(text, chunk_size=chunk_size, overlap=overlap)
    
        # Generate Metadata and Format
        doc_id = str(uuid.uuid4())
        filename = os.path.basename(pdf_path)
        timestamp = datetime.utcnow().isoformat()
        
        formatted_chunks = []
        for i, chunk_text_content in enumerate(chunks):
            chunk_id = f"{doc_id}_chunk_{i}"
            formatted_chunks.append({
                "chunk_id": chunk_id,
                "document_id": doc_id,
                "source_filename": filename,
                "text": chunk_text_content.strip(),
                "metadata": {
                    "chunk_index": i,
                    "extracted_at": timestamp
                }
            })
            
        # Export to JSON
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"{os.path.splitext(filename)[0]}_chunks.json")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(formatted_chunks, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Successfully processed {filename}. Extracted {len(formatted_chunks)} chunks.")
        logging.info(f"Output saved to: {output_path}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Extract and chunk a PDF file.")
    parser.add_argument("pdf_path", help="Path to the PDF file")
    parser.add_argument("--out", default="data/raw_chunks", help="Output directory for JSON")
    parser.add_argument("--chunk-size", type=int, default=250, help="Tokens per chunk")
    parser.add_argument("--overlap", type=int, default=50, help="Token overlap between chunks")
    
    args = parser.parse_args()
    process_pdf(args.pdf_path, args.out, args.chunk_size, args.overlap)
