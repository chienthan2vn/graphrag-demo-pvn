import os
import json
import pytest
from unittest.mock import patch, mock_open, MagicMock

import importlib

generate_ontology_module = importlib.import_module("src.pipeline.02_generate_ontology")
generate_ontology = generate_ontology_module.generate_ontology

@patch("src.pipeline.02_generate_ontology.os.path.exists")
@patch("src.pipeline.02_generate_ontology.generate_text")
@patch("builtins.open", new_callable=mock_open, read_data='{"summary": "Test Summary", "domain_name": ["Tech"], "doc_type": "Article"}')
def test_generate_ontology(mock_open_func, mock_generate_text, mock_exists):
    mock_exists.return_value = False
    mock_generate_text.return_value = '```json\n{"entity_types": ["Person"], "relationships": ["KNOWS"]}\n```'
    
    generate_ontology("dummy_summary.json", "output_dir")
    
    # Assert read file
    mock_open_func.assert_any_call("dummy_summary.json", "r", encoding="utf-8")
    
    # Assert LLM call
    mock_generate_text.assert_called_once()
    args, kwargs = mock_generate_text.call_args
    assert "Test Summary" in args[0]
    assert "Tech" in args[0]
    assert "Article" in args[0]
    
    # Assert write file
    expected_out_path = os.path.join("output_dir", "dummy_summary_ontology.json")
    mock_open_func.assert_any_call(expected_out_path, "w", encoding="utf-8")

@patch("src.pipeline.02_generate_ontology.os.path.exists")
@patch("src.pipeline.02_generate_ontology.generate_text")
def test_generate_ontology_cached(mock_generate_text, mock_exists):
    mock_exists.return_value = True
    
    generate_ontology("dummy_summary.json", "output_dir")
    
    # Assert LLM not called because of cache
    mock_generate_text.assert_not_called()
