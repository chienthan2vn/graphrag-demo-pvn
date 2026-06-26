import os
import json
import pytest
from unittest.mock import patch

import importlib

build_kg_module = importlib.import_module("src.pipeline.04_build_kg")
build_kg_for_chunk = build_kg_module.build_kg_for_chunk

@patch("src.pipeline.04_build_kg.get_embedding")
@patch("src.pipeline.04_build_kg.resolve_entity")
@patch("src.pipeline.04_build_kg.upsert_node")
@patch("src.pipeline.04_build_kg.upsert_edge")
def test_build_kg_for_chunk(mock_upsert_edge, mock_upsert_node, mock_resolve_entity, mock_get_embedding):
    # Setup mocks
    mock_get_embedding.return_value = [0.1, 0.2, 0.3]
    # We have two nodes, we will resolve them to resolved_id_subject and resolved_id_object
    mock_resolve_entity.side_effect = [
        ("resolved_id_subject", False),
        ("resolved_id_object", False)
    ]
    
    triplets = [
        {
            "subject": {
                "node_id": "orig_subject_1",
                "name": "Alice",
                "type": "Person",
                "metadata": {"chunk_id": ["chunk_1"]}
            },
            "object": {
                "node_id": "orig_object_1",
                "name": "Bob",
                "type": "Person"
            },
            "relationship": {
                "source_node": "orig_subject_1",
                "target_node": "orig_object_1",
                "type": "KNOWS",
                "description": "Friends",
                "edge_id": "edge_1"
            }
        }
    ]
    
    # Run
    build_kg_for_chunk(triplets)
    
    # Asserts
    assert mock_get_embedding.call_count == 2
    assert mock_resolve_entity.call_count == 2
    
    # Assert upsert_node calls
    assert mock_upsert_node.call_count == 2
    calls = mock_upsert_node.call_args_list
    assert calls[0][1]["node_id"] == "resolved_id_subject"
    assert calls[0][1]["label"] == "Person"
    assert calls[0][1]["properties"]["name"] == "Alice"
    assert calls[0][1]["properties"]["chunk_id"] == '["chunk_1"]'
    
    assert calls[1][1]["node_id"] == "resolved_id_object"
    assert calls[1][1]["label"] == "Person"
    
    # Assert upsert_edge call
    mock_upsert_edge.assert_called_once()
    edge_call_kwargs = mock_upsert_edge.call_args[1]
    assert edge_call_kwargs["source_id"] == "resolved_id_subject"
    assert edge_call_kwargs["target_id"] == "resolved_id_object"
    assert edge_call_kwargs["edge_type"] == "KNOWS"
    assert edge_call_kwargs["edge_id"] == "edge_1"
    assert edge_call_kwargs["properties"]["description"] == "Friends"
    assert edge_call_kwargs["properties"]["chunk_id"] == "chunk_1"
