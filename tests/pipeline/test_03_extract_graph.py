import os
import json
import pytest
from unittest.mock import patch, mock_open, MagicMock
import importlib

extract_graph_module = importlib.import_module("src.pipeline.03_extract_graph")
generate_id = extract_graph_module.generate_id
assemble_system_prompt = extract_graph_module.assemble_system_prompt
extract_graph_for_chunk = extract_graph_module.extract_graph_for_chunk

def test_generate_id():
    result = generate_id("node_Person", "Alice")
    assert result.startswith("node_Person_")
    # Base64 for "Alice" is "QWxpY2U="
    # urlsafe_b64encode("Alice") -> QWxpY2U= -> rstrip('=') -> QWxpY2U
    assert "QWxpY2U" in result

@patch("src.pipeline.03_extract_graph.os.path.exists")
@patch("builtins.open", new_callable=mock_open)
def test_assemble_system_prompt(mock_open_func, mock_exists):
    # Setup for missing cache
    mock_exists.return_value = False
    
    # Mock json.load sequence
    mock_summary_data = {"domain_name": ["Tech"], "doc_type": "Article"}
    mock_ontology_data = {
        "node_types": [{"type": "Person", "description": "A human"}],
        "edge_types": [{"type": "KNOWS", "source_node": "Person", "target_node": "Person", "description": "Knows someone"}],
        "extraction_rules": {"general": ["Extract accurately"]}
    }
    
    # mock_open will return a mock file object. We want json.load to return data.
    # We can patch json.load instead of dealing with string matching for multiple files.
    with patch("src.pipeline.03_extract_graph.json.load") as mock_json_load:
        mock_json_load.side_effect = [mock_summary_data, mock_ontology_data]
        
        prompt = assemble_system_prompt("summary.json", "ontology.json", "out_dir")
        
        assert "Tech" in prompt
        assert "Article" in prompt
        assert "Person" in prompt
        assert "KNOWS" in prompt
        assert "Extract accurately" in prompt

@patch("src.pipeline.03_extract_graph.assemble_system_prompt")
@patch("src.pipeline.03_extract_graph.os.path.exists")
@patch("src.pipeline.03_extract_graph.generate_text")
@patch("builtins.open", new_callable=mock_open)
def test_extract_graph_for_chunk(mock_open_func, mock_generate_text, mock_exists, mock_assemble):
    # Setup mocks
    mock_exists.return_value = True
    mock_assemble.return_value = "System prompt"
    
    # Return a mocked summary data
    with patch("src.pipeline.03_extract_graph.json.load") as mock_json_load:
        mock_json_load.return_value = {"date": "2023-01-01"}
        
        # LLM returns triplets
        mock_generate_text.return_value = '''```json
        [
            {
                "subject": {"name": "Alice", "type": "Person"},
                "object": {"name": "Bob", "type": "Person"},
                "relationship": {"type": "KNOWS", "description": "Friends"}
            }
        ]
        ```'''
        
        chunk_data = {"chunk_id": "chunk_1", "text": "Alice knows Bob", "source_filename": "test.pdf"}
        
        triplets = extract_graph_for_chunk(chunk_data, "ontology.json", "summary.json")
        
        assert len(triplets) == 1
        triplet = triplets[0]
        
        assert "node_id" in triplet["subject"]
        assert "metadata" in triplet["subject"]
        assert triplet["subject"]["metadata"]["chunk_id"] == ["chunk_1"]
        
        assert "node_id" in triplet["object"]
        
        assert "source_node" in triplet["relationship"]
        assert "target_node" in triplet["relationship"]
        assert "edge_id" in triplet["relationship"]
