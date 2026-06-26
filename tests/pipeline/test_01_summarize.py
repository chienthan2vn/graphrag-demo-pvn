import os
import json
import pytest
from unittest.mock import patch, mock_open, MagicMock

import importlib

summarize_module = importlib.import_module("src.pipeline.01_summarize")
chunk_list = summarize_module.chunk_list
summarize_chunks = summarize_module.summarize_chunks
recursive_summarize = summarize_module.recursive_summarize
extract_metadata = summarize_module.extract_metadata
process_document = summarize_module.process_document

def test_chunk_list():
    lst = [1, 2, 3, 4, 5, 6, 7]
    chunks = list(chunk_list(lst, 3))
    assert chunks == [[1, 2, 3], [4, 5, 6], [7]]

@patch("src.pipeline.01_summarize.generate_text")
def test_summarize_chunks(mock_generate_text):
    mock_generate_text.return_value = "Mocked Summary"
    result = summarize_chunks(["Text 1", "Text 2"])
    
    assert result == "Mocked Summary"
    mock_generate_text.assert_called_once()
    args, kwargs = mock_generate_text.call_args
    assert "Text 1" in args[0]
    assert "Text 2" in args[0]

@patch("src.pipeline.01_summarize.summarize_chunks")
def test_recursive_summarize(mock_summarize_chunks):
    # Setup mock to return different things based on call count
    mock_summarize_chunks.side_effect = [
        "Summary Group 1",
        "Summary Group 2",
        "Final Summary"
    ]
    
    # 6 texts, group size 3 -> 2 groups -> 2 summaries -> 1 group -> 1 final summary
    texts = [f"Text {i}" for i in range(6)]
    result = recursive_summarize(texts, group_size=3)
    
    assert result == "Final Summary"
    assert mock_summarize_chunks.call_count == 3

@patch("src.pipeline.01_summarize.generate_text")
def test_extract_metadata(mock_generate_text):
    mock_generate_text.return_value = '```json\n{"domain_name": ["AI"], "doc_type": "Paper"}\n```'
    result = extract_metadata("Some summary")
    
    assert result == {"domain_name": ["AI"], "doc_type": "Paper"}
    mock_generate_text.assert_called_once()

@patch("src.pipeline.01_summarize.os.path.exists")
@patch("src.pipeline.01_summarize.recursive_summarize")
@patch("src.pipeline.01_summarize.extract_metadata")
@patch("builtins.open", new_callable=mock_open, read_data='[{"document_id": "doc_123", "text": "Hello"}]')
def test_process_document(mock_open_func, mock_extract, mock_recursive, mock_exists):
    mock_exists.return_value = False # Force it to run
    mock_recursive.return_value = "Final Recursive Summary"
    mock_extract.return_value = {"domain_name": ["Tech"], "doc_type": "Article"}
    
    process_document("dummy_chunks.json", "output_dir")
    
    # Check if read was called
    mock_open_func.assert_any_call("dummy_chunks.json", "r", encoding="utf-8")
    
    # Check if write was called
    expected_out_path = os.path.join("output_dir", "doc_123.json")
    mock_open_func.assert_any_call(expected_out_path, "w", encoding="utf-8")
    
    # Ensure recursive summarize was called with the texts
    mock_recursive.assert_called_once_with(["Hello"], group_size=5)
