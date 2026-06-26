import os
import json
import pytest
from unittest.mock import patch, MagicMock
import importlib

query_module = importlib.import_module("src.pipeline.05_query_kg")
rewrite_and_check_rag = query_module.rewrite_and_check_rag
extract_entities = query_module.extract_entities
search_qdrant_entities = query_module.search_qdrant_entities
get_neighbors = query_module.get_neighbors
prune_edges_with_llm = query_module.prune_edges_with_llm
expand_and_prune_graph = query_module.expand_and_prune_graph
synthesize_answer = query_module.synthesize_answer
query_graphrag = query_module.query_graphrag

@patch("src.pipeline.05_query_kg.generate_text")
def test_rewrite_and_check_rag(mock_generate_text):
    mock_generate_text.return_value = '{"requires_rag": true, "rewritten_query": "What is AI?"}'
    
    result = rewrite_and_check_rag("what is AI")
    
    assert result["requires_rag"] is True
    assert result["rewritten_query"] == "What is AI?"
    assert result["direct_answer"] is None

@patch("src.pipeline.05_query_kg.generate_text")
def test_extract_entities(mock_generate_text):
    mock_generate_text.return_value = '{"entities": ["AI", "Machine Learning"]}'
    
    result = extract_entities("What is AI and Machine Learning?")
    
    assert result == ["AI", "Machine Learning"]

@patch("src.pipeline.05_query_kg.search_entity")
@patch("src.pipeline.05_query_kg.get_embedding")
def test_search_qdrant_entities(mock_get_embedding, mock_search_entity):
    mock_get_embedding.return_value = [0.1, 0.2]
    
    mock_hit_1 = MagicMock()
    mock_hit_1.score = 0.9
    mock_hit_1.payload = {"node_id": "node_1"}
    
    mock_hit_2 = MagicMock()
    mock_hit_2.score = 0.4 # Below threshold
    mock_hit_2.payload = {"node_id": "node_2"}
    
    mock_search_entity.return_value = [mock_hit_1, mock_hit_2]
    
    result = search_qdrant_entities(["AI"])
    
    assert "node_1" in result
    assert "node_2" not in result

@patch("src.pipeline.05_query_kg.execute_query")
def test_get_neighbors(mock_execute_query):
    mock_execute_query.return_value = [{"source_id": "node_1", "target_id": "node_2"}]
    
    result = get_neighbors(["node_1"])
    
    assert result == [{"source_id": "node_1", "target_id": "node_2"}]
    mock_execute_query.assert_called_once()

@patch("src.pipeline.05_query_kg.generate_text")
def test_prune_edges_with_llm(mock_generate_text):
    mock_generate_text.return_value = '{"relevant_edge_ids": ["edge_1"]}'
    
    edges = [{"edge_id": "edge_1"}, {"edge_id": "edge_2"}]
    result = prune_edges_with_llm("query", edges)
    
    assert result == ["edge_1"]

@patch("src.pipeline.05_query_kg.get_neighbors")
@patch("src.pipeline.05_query_kg.prune_edges_with_llm")
def test_expand_and_prune_graph(mock_prune, mock_neighbors):
    # Setup graph mock
    mock_neighbors.side_effect = [
        [
            {"source_id": "node_1", "target_id": "node_2", "edge_id": "edge_1", "source_name": "A", "target_name": "B", "edge_type": "KNOWS", "edge_desc": "Friends", "target_desc": "B person"}
        ],
        [] # Second iteration finds no new edges
    ]
    
    mock_prune.return_value = ["edge_1"]
    
    context, edges = expand_and_prune_graph("query", ["node_1"])
    
    assert len(edges) == 1
    assert edges[0]["edge_id"] == "edge_1"
    assert "edge_1" in context

@patch("src.pipeline.05_query_kg.generate_text")
def test_synthesize_answer(mock_generate_text):
    mock_generate_text.return_value = '{"answer": "AI is artificial intelligence", "used_edge_ids": ["edge_1"]}'
    
    answer, edges = synthesize_answer("query", "context")
    
    assert answer == "AI is artificial intelligence"
    assert edges == ["edge_1"]

@patch("src.pipeline.05_query_kg.rewrite_and_check_rag")
@patch("src.pipeline.05_query_kg.extract_entities")
@patch("src.pipeline.05_query_kg.search_qdrant_entities")
@patch("src.pipeline.05_query_kg.expand_and_prune_graph")
@patch("src.pipeline.05_query_kg.synthesize_answer")
def test_query_graphrag(mock_synthesize, mock_expand, mock_search, mock_extract, mock_rewrite):
    mock_rewrite.return_value = {"requires_rag": True, "rewritten_query": "Q"}
    mock_extract.return_value = ["Entity"]
    mock_search.return_value = ["node_1"]
    mock_expand.return_value = ("Context", [{"edge_id": "edge_1"}])
    mock_synthesize.return_value = ("Final Answer", ["edge_1"])
    
    result = query_graphrag("Q")
    
    assert result["answer"] == "Final Answer"
    assert result["context"] == "Context"
    assert len(result["edges"]) == 1
    assert result["edges"][0]["edge_id"] == "edge_1"
