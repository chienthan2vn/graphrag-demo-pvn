import pytest
from unittest.mock import MagicMock, patch

@pytest.fixture
def mock_llm(monkeypatch):
    """Mocks the LLM calls (generate_text)"""
    mock_generate_text = MagicMock()
    mock_generate_text.return_value = '{"mock": "response"}'
    monkeypatch.setattr("src.utils.model.generate_text", mock_generate_text)
    return mock_generate_text

@pytest.fixture
def mock_embedding(monkeypatch):
    """Mocks the embedding calls (get_embedding)"""
    mock_get_embedding = MagicMock()
    mock_get_embedding.return_value = [0.1, 0.2, 0.3]
    monkeypatch.setattr("src.utils.model.get_embedding", mock_get_embedding)
    return mock_get_embedding

@pytest.fixture
def mock_qdrant(monkeypatch):
    """Mocks Qdrant client functions"""
    mock_resolve_entity = MagicMock()
    # Returns (resolved_id, is_new)
    mock_resolve_entity.return_value = ("resolved_id_123", False)
    monkeypatch.setattr("src.utils.qdrant_client.resolve_entity", mock_resolve_entity)
    return mock_resolve_entity

@pytest.fixture
def mock_neo4j(monkeypatch):
    """Mocks Neo4j client functions"""
    mock_upsert_node = MagicMock()
    mock_upsert_edge = MagicMock()
    monkeypatch.setattr("src.utils.neo4j_client.upsert_node", mock_upsert_node)
    monkeypatch.setattr("src.utils.neo4j_client.upsert_edge", mock_upsert_edge)
    return {"upsert_node": mock_upsert_node, "upsert_edge": mock_upsert_edge}

@pytest.fixture
def mock_db(mock_qdrant, mock_neo4j):
    return {"qdrant": mock_qdrant, "neo4j": mock_neo4j}
