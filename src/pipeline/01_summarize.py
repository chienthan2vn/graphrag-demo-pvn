import os
import json
import sys
import time
from tqdm import tqdm
# Add the project root to sys.path to allow imports from src.utils
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.utils.model import generate_text
from src.prompts.summarize_prompts import SUMMARIZE_SYSTEM_PROMPT, SUMMARIZE_USER_PROMPT_PREFIX
from src.prompts.metadata_prompts import METADATA_SYSTEM_PROMPT, METADATA_USER_PROMPT_TEMPLATE

def chunk_list(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]

def summarize_chunks(chunks_texts: list[str]) -> str:
    """Summarize a list of chunks."""
    prompt = SUMMARIZE_USER_PROMPT_PREFIX
    for i, text in enumerate(chunks_texts):
        prompt += f"--- Chunk {i+1} ---\n{text}\n\n"
    
    return generate_text(prompt, system_prompt=SUMMARIZE_SYSTEM_PROMPT)

def recursive_summarize(texts: list[str], group_size: int = 5) -> str:
    """Recursively summarize texts until only one summary remains."""
    if not texts:
        return ""
    
    current_texts = texts
    iteration = 1
    while len(current_texts) > 1:
        print(f"Summarization iteration {iteration}: {len(current_texts)} chunks to process.")
        next_texts = []
        groups = list(chunk_list(current_texts, group_size))
        for group in tqdm(groups, desc=f"Iteration {iteration}"):
            summary = summarize_chunks(group)
            next_texts.append(summary)
        current_texts = next_texts
        iteration += 1
    
    return current_texts[0]

def extract_metadata(final_summary: str) -> dict:
    """Extract domain and document type from the final summary."""
    prompt = METADATA_USER_PROMPT_TEMPLATE.format(final_summary=final_summary)
    response = generate_text(prompt, system_prompt=METADATA_SYSTEM_PROMPT)
    
    try:
        # Strip markdown if LLM added it
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.endswith("```"):
            response = response[:-3]
        return json.loads(response.strip())
    except json.JSONDecodeError:
        print(f"Error decoding JSON metadata: {response}")
        return {"domain_name": [], "doc_type": "Unknown"}

def process_document(chunks_file_path: str, output_dir: str):
    """Process a document chunks file, summarize, and extract metadata."""
    os.makedirs(output_dir, exist_ok=True)
    
    with open(chunks_file_path, "r", encoding="utf-8") as f:
        chunks = json.load(f)
    
    if not chunks:
        print("No chunks found in file.")
        return
    
    document_id = chunks[0]["document_id"]
    output_path = os.path.join(output_dir, f"{document_id}.json")
    
    # Task 2.3: Implement caching mechanism
    if os.path.exists(output_path):
        print(f"Cache hit: Summary already exists at {output_path}. Skipping LLM calls.")
        return
    
    print(f"Processing document: {document_id}")
    texts = [chunk["text"] for chunk in chunks]
    
    # Task 2.1: Recursive summarization
    final_summary = recursive_summarize(texts, group_size=5)
    
    # Task 2.2: Extract metadata
    metadata = extract_metadata(final_summary)
    
    # Save results
    result = {
        "summary": final_summary,
        "domain_name": metadata.get("domain_name", []),
        "doc_type": metadata.get("doc_type", "Unknown"),
        "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    
    print(f"Saved final summary and metadata to {output_path}")

if __name__ == "__main__":
    # Test execution on sample input
    input_file = "data/raw_chunks/2603.10387v1_chunks.json"
    output_directory = "data/summary"
    process_document(input_file, output_directory)
