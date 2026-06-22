import os
import sys
import json
import argparse

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.utils.model import generate_text, get_embedding
from src.prompts.query_prompts import QUERY_REWRITE_SYSTEM_PROMPT, ENTITY_EXTRACTION_SYSTEM_PROMPT, PRUNE_SYSTEM_PROMPT
from src.utils.qdrant_client import search_entity
from src.utils.neo4j_client import execute_query

def rewrite_and_check_rag(query: str, chat_history: list = None) -> dict:
    """
    Sử dụng LLM để viết lại câu và đánh giá xem có cần RAG không.
    Returns: {"requires_rag": bool, "rewritten_query": str, "direct_answer": str/None}
    """
    response = generate_text(prompt=query, system_prompt=QUERY_REWRITE_SYSTEM_PROMPT, chat_history=chat_history)
    
    needs_rag = True
    rewritten_query = query
    direct_answer = None
    
    try:
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].strip()
            
        data = json.loads(response)
        needs_rag = data.get("requires_rag", True)
        rewritten_query = data.get("rewritten_query", query)
    except Exception as e:
        print(f"Error parsing rewrite response: {e}\nResponse: {response}")
    
    if not needs_rag:
        direct_answer = generate_text(prompt=query, system_prompt="You are a helpful assistant. Provide a direct and polite response to the user's input.")
        
    return {
        "requires_rag": needs_rag,
        "rewritten_query": rewritten_query,
        "direct_answer": direct_answer
    }

def extract_entities(query: str) -> list[str]:
    """
    Sử dụng LLM trích xuất các thực thể từ câu hỏi.
    Returns: list of entity strings.
    """
    response = generate_text(prompt=f"Query: {query}", system_prompt=ENTITY_EXTRACTION_SYSTEM_PROMPT)
    # print(response)
    try:
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].strip()
            
        data = json.loads(response)
        return data.get("entities", [])
    except Exception as e:
        print(f"Error parsing entity extraction response: {e}\nResponse: {response}")
        return []

def search_qdrant_entities(entities: list[str], threshold: float = 0.50) -> list[str]:
    """
    Nhúng các thực thể trích xuất và tìm kiếm trong Qdrant.
    Lọc các kết quả có độ tương đồng >= threshold (80%).
    Returns: Danh sách các node_id tương ứng.
    """
    matched_node_ids = set()
    for entity in entities:
        print(f"Embedding and searching for entity: {entity}")
        try:
            embedding = get_embedding(entity)
            hits = search_entity(embedding, limit=3)
            for hit in hits:
                if hit.score >= threshold:
                    node_id = hit.payload.get("node_id") if hit.payload else None
                    if node_id:
                        matched_node_ids.add(node_id)
                        print(f" -> Found match: {hit.payload.get('name', 'Unknown')} (Score: {hit.score:.4f}, node_id: {node_id})")
        except Exception as e:
            print(f"Error searching for entity '{entity}': {e}")
            
    return list(matched_node_ids)

def get_neighbors(node_ids: list[str]) -> list[dict]:
    """Lấy các node và edge lân cận từ danh sách node_ids."""
    if not node_ids:
        return []
    
    query = """
    MATCH (n)-[r]-(m)
    WHERE n.id IN $node_ids
    RETURN n.id AS source_id, n.name AS source_name, 
           type(r) AS edge_type, r.description AS edge_desc, coalesce(r.id, randomUUID()) AS edge_id,
           m.id AS target_id, m.name AS target_name, m.description AS target_desc
    """
    return execute_query(query, {"node_ids": node_ids})

def prune_edges_with_llm(query: str, edges: list[dict]) -> list[str]:
    """Sử dụng LLM để lọc các edge_id liên quan."""
    if not edges:
        return []
        
    edges_text = "\n".join([f"ID: {e.get('edge_id', 'Unknown')} | {e.get('source_name')} -[{e.get('edge_type')}]-> {e.get('target_name')}: {e.get('edge_desc')}" for e in edges])
    prompt = f"User Query: {query}\n\nEdges:\n{edges_text}"
    
    response = generate_text(prompt=prompt, system_prompt=PRUNE_SYSTEM_PROMPT)
    try:
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].strip()
            
        data = json.loads(response)
        return data.get("relevant_edge_ids", [])
    except Exception as e:
        print(f"Error parsing prune response: {e}\nResponse: {response}")
        return [e.get("edge_id") for e in edges if e.get("edge_id")] # Fallback to all

def expand_and_prune_graph(query: str, initial_node_ids: list[str], max_iterations: int = 2) -> tuple[str, list]:
    """
    Thực hiện mở rộng đồ thị từ các node_ids ban đầu và dùng LLM cắt tỉa.
    Returns: Tuple[Context string, list of relevant edges].
    """
    current_node_ids = set(initial_node_ids)
    all_relevant_edges = []
    
    for i in range(max_iterations):
        print(f"Iteration {i+1}: Expanding from {len(current_node_ids)} nodes...")
        neighbors = get_neighbors(list(current_node_ids))
        
        # Filter out edges we already have
        existing_edge_ids = {e.get("edge_id") for e in all_relevant_edges}
        new_edges = [e for e in neighbors if e.get("edge_id") not in existing_edge_ids]
        if not new_edges:
            print("No new edges found. Stopping expansion.")
            break
            
        relevant_edge_ids = prune_edges_with_llm(query, new_edges)
        print(f" -> Kept {len(relevant_edge_ids)} / {len(new_edges)} edges")
        
        if not relevant_edge_ids:
            break
            
        # Update our collection
        relevant_edges = [e for e in new_edges if e.get("edge_id") in relevant_edge_ids]
        all_relevant_edges.extend(relevant_edges)
        
        # Add new nodes to expand next round
        for e in relevant_edges:
            current_node_ids.add(e['source_id'])
            current_node_ids.add(e['target_id'])
            
    # Build context string
    context_lines = ["Knowledge Graph Context:"]
    for e in all_relevant_edges:
        context_lines.append(f"[Edge ID: {e.get('edge_id')}] {e.get('source_name')} -[{e.get('edge_type')}]-> {e.get('target_name')}: {e.get('edge_desc')} (Target Info: {e.get('target_desc')})")
        
    return "\n".join(context_lines), all_relevant_edges

def synthesize_answer(query: str, context: str, chat_history: list = None) -> tuple[str, list]:
    """Tổng hợp câu trả lời cuối cùng từ context đồ thị và lịch sử.
    Returns: Tuple[answer text, list of used edge_ids]
    """
    from src.prompts.query_prompts import SYNTHESIS_SYSTEM_PROMPT
    
    prompt = f"[KNOWLEDGE GRAPH CONTEXT]\n{context}\n\n[USER QUERY]\n{query}"
    response = generate_text(prompt=prompt, system_prompt=SYNTHESIS_SYSTEM_PROMPT, chat_history=chat_history)
    
    try:
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].strip()
            
        data = json.loads(response)
        return data.get("answer", "Xin lỗi, đã xảy ra lỗi trong quá trình tổng hợp câu trả lời."), data.get("used_edge_ids", [])
    except Exception as e:
        print(f"Error parsing synthesis response: {e}\nResponse: {response}")
        return response, []

def query_graphrag(query: str, chat_history: list = None) -> dict:
    """
    Pipeline chính để truy vấn GraphRAG.
    Có thể được tái sử dụng bởi Streamlit UI.
    Returns: dict chứa answer, context, rewritten_query, etc.
    """
    # 1. Rewrite & Check RAG
    print(f"[{query}] Bước 1: Viết lại câu & kiểm tra RAG...")
    rewrite_result = rewrite_and_check_rag(query, chat_history)
    
    if not rewrite_result.get("requires_rag", False):
        return {
            "answer": rewrite_result.get("direct_answer") or "Xin lỗi, tôi không thể trả lời câu hỏi này.",
            "context": "",
            "rewritten_query": rewrite_result.get("rewritten_query", query)
        }
        
    rewritten_query = rewrite_result.get("rewritten_query", query)
    
    # 2. Extract Entities
    print(f"[{query}] Bước 2: Trích xuất thực thể...")
    entities = extract_entities(rewritten_query)
    print(f"  -> Các thực thể: {entities}")
    
    # 3. Vector Grounding
    matched_nodes = []
    if entities:
        print(f"[{query}] Bước 3: Tìm kiếm Qdrant...")
        matched_nodes = search_qdrant_entities(entities)
        print(f"  -> Các Node ID tìm được: {matched_nodes}")
        
    # 4. Graph Expansion
    context_str = ""
    raw_edges = []
    if matched_nodes:
        print(f"[{query}] Bước 4: Mở rộng và cắt tỉa đồ thị...")
        context_str, raw_edges = expand_and_prune_graph(rewritten_query, matched_nodes)
    else:
        print(f"[{query}] Bước 4: Bỏ qua do không có Node ID nào khớp.")
        
    # 5. Synthesis
    print(f"[{query}] Bước 5: Tổng hợp câu trả lời cuối cùng...")
    answer, used_edge_ids = synthesize_answer(query, context_str, chat_history)
    
    # Lọc lại raw_edges chỉ lấy những cạnh thực sự được LLM dùng để trả lời
    final_edges = [e for e in raw_edges if e.get("edge_id") in used_edge_ids] if used_edge_ids else raw_edges
    
    return {
        "answer": answer,
        "context": context_str,
        "rewritten_query": rewritten_query,
        "edges": final_edges
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test Query Logic Task 1")
    parser.add_argument("--query", type=str, required=True, help="User query to process")
    args = parser.parse_args()
    
    result = query_graphrag(args.query)
    
    print("=" * 50)
    print("FINAL ANSWER:")
    print("=" * 50)
    print(result["answer"])
    print("\n" + "=" * 50)
    print("GRAPH CONTEXT:")
    print("=" * 50)
    print(result["context"])
