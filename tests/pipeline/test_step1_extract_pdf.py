import os
import json
import pytest
from unittest.mock import patch, mock_open, MagicMock

from src.pipeline.step1_extract_pdf import extract_pdf_content, process_pdf

@patch('src.pipeline.step1_extract_pdf.pymupdf4llm.to_markdown')
@patch('src.pipeline.step1_extract_pdf.Path.write_bytes')
def test_extract_pdf_content(mock_write_bytes, mock_to_markdown):
    # Setup mock returns
    mock_to_markdown.return_value = "# Markdown Content"
    
    # Run function
    result = extract_pdf_content("dummy_path/test_doc.pdf")
    
    # Assertions
    assert result == "# Markdown Content"
    mock_to_markdown.assert_called_once_with("dummy_path/test_doc.pdf")
    mock_write_bytes.assert_called_once()

@patch('src.pipeline.step1_extract_pdf.os.path.exists')
@patch('src.pipeline.step1_extract_pdf.extract_pdf_content')
@patch('src.pipeline.step1_extract_pdf.chunk_text')
@patch('src.pipeline.step1_extract_pdf.os.makedirs')
@patch('builtins.open', new_callable=mock_open)
def test_process_pdf_new_file(mock_open_func, mock_makedirs, mock_chunk_text, mock_extract_pdf, mock_exists):
    # Setup for a completely new PDF
    mock_exists.return_value = False
    mock_extract_pdf.return_value = "Extracted Text"
    mock_chunk_text.return_value = ["chunk1", "chunk2"]
    
    # Run function
    process_pdf("dummy/test_new.pdf", "output_dir", chunk_size=250, overlap=50)
    
    # Assertions
    mock_extract_pdf.assert_called_once_with("dummy/test_new.pdf")
    mock_chunk_text.assert_called_once_with("Extracted Text", chunk_size=250, overlap=50)
    mock_makedirs.assert_called_once_with("output_dir", exist_ok=True)
    
    # Verify file was written
    mock_open_func.assert_called_once_with(os.path.join("output_dir", "test_new_chunks.json"), 'w', encoding='utf-8')
    
    # Verify JSON was dumped
    # We can check the arguments passed to write
    write_calls = mock_open_func().write.call_args_list
    assert len(write_calls) > 0

@patch('src.pipeline.step1_extract_pdf.os.path.exists')
@patch('builtins.open', new_callable=mock_open, read_data='[{"chunk_id": "test_chunk"}]')
def test_process_pdf_existing_chunks(mock_open_func, mock_exists):
    # Setup for existing chunks
    # os.path.exists is called twice: first for pdf file, then for md file, then for chunk file.
    # We will simulate the pdf file exists, and the chunk file exists.
    def exists_side_effect(path):
        if path == "dummy/test_exist.pdf":
            return True
        if path.endswith("_chunks.json"):
            return True
        return False
    mock_exists.side_effect = exists_side_effect
    
    # Run function
    process_pdf("dummy/test_exist.pdf", "output_dir")
    
    # In this case, process_pdf just returns because it finds chunks and exits early 
    # Wait, process_pdf actually loads the chunks but does not return. It skips extraction and chunking.
    # Let's check step1_extract_pdf.py line 58. It loads chunks, then generates metadata and exports!
    # If it re-exports, then mock_open_func will be called twice (read and write).
    # Let's just assert it was called for reading chunks.
    mock_open_func.assert_any_call("data/raw_chunks/test_exist_chunks.json", 'r', encoding='utf-8')
