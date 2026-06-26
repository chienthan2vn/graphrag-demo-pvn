import os
import json
import pytest
from unittest.mock import patch, mock_open

from src.pipeline.run_pipeline import run_pipeline

@patch("src.pipeline.run_pipeline.os.path.exists")
@patch("src.pipeline.run_pipeline.os.makedirs")
@patch("src.pipeline.run_pipeline.process_pdf")
@patch("src.pipeline.run_pipeline.process_document")
@patch("src.pipeline.run_pipeline.generate_ontology")
@patch("src.pipeline.run_pipeline.extract_graph_for_chunk")
@patch("src.pipeline.run_pipeline.build_kg_for_chunk")
@patch("builtins.open", new_callable=mock_open)
def test_run_pipeline(mock_open_func, mock_build, mock_extract, mock_generate, mock_doc, mock_pdf, mock_makedirs, mock_exists):
    # Setup
    def exists_side_effect(path):
        if path == "dummy.pdf": return True
        if "chunks.json" in path: return True
        if ".json" in path: return True
        return False
        
    mock_exists.side_effect = exists_side_effect
    
    # Read chunks JSON
    mock_open_func.return_value.read.return_value = '[{"document_id": "doc123", "chunk_id": "chunk1"}]'
    
    # Mock extract returns triplets
    mock_extract.return_value = [{"subject": "A"}]
    
    run_pipeline("dummy.pdf")
    
    mock_pdf.assert_called_once()
    mock_doc.assert_called_once()
    mock_generate.assert_called_once()
    mock_extract.assert_called_once()
    mock_build.assert_called_once_with([{"subject": "A"}])

@patch("src.pipeline.run_pipeline.os.path.exists")
def test_run_pipeline_no_pdf(mock_exists):
    mock_exists.return_value = False
    
    run_pipeline("dummy.pdf")
    
    # Just checking it doesn't crash if file not found
    mock_exists.assert_called_once_with("dummy.pdf")
