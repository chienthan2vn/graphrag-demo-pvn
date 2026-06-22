import os
import sys
import importlib

# Add the project root to the Python path so we can import src
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import using importlib because the file starts with a number
query_mod = importlib.import_module("src.pipeline.05_query_kg")
query_graphrag = query_mod.query_graphrag

from src.utils.visualize import generate_graph_html
from src.pipeline.run_pipeline import run_pipeline
import streamlit.components.v1 as components

import streamlit as st

# Page config
st.set_page_config(page_title="GraphRAG Chatbot", page_icon="🕸️", layout="wide")

# Sidebar for PDF Upload
with st.sidebar:
    st.header("📂 Quản lý Dữ liệu")
    st.markdown("Tải lên tài liệu PDF để xây dựng Knowledge Graph.")
    
    uploaded_file = st.file_uploader("Chọn file PDF", type="pdf")
    
    if uploaded_file is not None:
        if st.button("🚀 Xử lý và Tạo Knowledge Graph"):
            # Ensure data dir exists
            os.makedirs("data", exist_ok=True)
            temp_pdf_path = os.path.join("data", uploaded_file.name)
            
            # Save uploaded file
            with open(temp_pdf_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
                
            st.info(f"Đã lưu file: {uploaded_file.name}. Đang xử lý pipeline (quá trình này có thể mất vài phút)...")
            
            with st.spinner("Đang chạy GraphRAG Pipeline (Trích xuất, Tóm tắt, Ontology, Graph)..."):
                try:
                    # Run the pipeline
                    run_pipeline(temp_pdf_path)
                    st.success(f"Đã tạo Knowledge Graph thành công từ tài liệu {uploaded_file.name}!")
                except Exception as e:
                    st.error(f"Lỗi trong quá trình tạo Graph: {e}")

st.title("🕸️ GraphRAG Chatbot")
st.markdown("Hỏi bất kỳ điều gì về kho tri thức của bạn (Knowledge Graph).")

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat messages from history on app rerun
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Accept user input
if prompt := st.chat_input("Nhập câu hỏi của bạn..."):
    # Display user message in chat message container
    with st.chat_message("user"):
        st.markdown(prompt)
        
    # Add user message to chat history
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Generate assistant response
    with st.chat_message("assistant"):
        with st.spinner("Đang truy vấn Knowledge Graph..."):
            try:
                # We pass the chat history EXCEPT the current user message, 
                # but wait, query_graphrag expects the full history or prior history.
                # Since we already appended the user message, we can pass all EXCEPT the last one, 
                # OR we pass the history up to now and let the LLM use the user's current query as the main prompt.
                # It's better to pass the history WITHOUT the current message since query_graphrag 
                # takes the current query as its first arg.
                chat_history_to_pass = st.session_state.messages[:-1]
                
                result = query_graphrag(query=prompt, chat_history=chat_history_to_pass)
                
                answer = result.get("answer", "Xin lỗi, đã có lỗi xảy ra trong quá trình tổng hợp câu trả lời.")
                context = result.get("context", "")
                edges = result.get("edges", [])
                
                st.markdown(answer)
                
                # Visualize graph if edges are available
                if edges:
                    st.markdown("### 🕸️ Subgraph Context")
                    html_content = generate_graph_html(edges)
                    components.html(html_content, height=520)
                
                # Optionally, display raw context in an expander
                if context:
                    with st.expander("Hiển thị Text Context"):
                        st.text(context)
                        
            except Exception as e:
                answer = f"Lỗi trong quá trình xử lý: {str(e)}"
                st.error(answer)
                
    # Add assistant message to chat history. We don't save edges to history to avoid large state,
    # but we could if we wanted the graph to persist in the history view.
    # For a clean chat interface, we usually only persist text.
    st.session_state.messages.append({"role": "assistant", "content": answer, "edges": edges if 'edges' in locals() else []})

# Display graph for past messages if available
for msg in st.session_state.messages:
    if msg["role"] == "assistant" and msg.get("edges") and msg != st.session_state.messages[-1]:
        # If we wanted to re-render past graphs, we could do it here. 
        # But rendering many pyvis iframes might be heavy. 
        pass
