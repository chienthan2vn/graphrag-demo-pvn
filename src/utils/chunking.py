"""
Utility for chunking text into fixed-size tokens with overlap.
"""
import tiktoken
from typing import List

def chunk_text(text: str, chunk_size: int = 250, overlap: int = 50, model_name: str = "gpt-3.5-turbo") -> List[str]:
    """
    Splits text into chunks of `chunk_size` tokens with `overlap` tokens using tiktoken.
    """
    if not text.strip():
        return []
        
    encoder = tiktoken.encoding_for_model(model_name)
    tokens = encoder.encode(text)
    
    chunks = []
    start = 0
    while start < len(tokens):
        end = start + chunk_size
        chunk_tokens = tokens[start:end]
        chunks.append(encoder.decode(chunk_tokens))
        
        # If we've reached the end, break
        if end >= len(tokens):
            break
            
        start += (chunk_size - overlap)
        
    return chunks
