# GraphRAG Knowledge Graph System

Hệ thống **GraphRAG (Knowledge Graph + Retrieval-Augmented Generation)** là một giải pháp xây dựng và truy vấn Đồ thị Tri thức tự động. Dự án cho phép nạp tài liệu thô (PDF), trích xuất tự động các thực thể, mối quan hệ để hình thành mạng lưới tri thức (Knowledge Graph - KG), sau đó cung cấp giao diện chatbot hỏi đáp kết hợp khả năng trực quan hóa đồ thị mạnh mẽ.

---

## 🎯 Đáp ứng Yêu cầu Dự án (Mentor Requirements)

Dự án được thiết kế chặt chẽ để bám sát các tiêu chí đánh giá:

- ✅ **Quy mô Knowledge Graph:** Pipeline xử lý dữ liệu hỗ trợ trích xuất tự động linh hoạt. Với một tài liệu PDF thông thường (vài chục trang), hệ thống dư sức bóc tách để hình thành một mạng lưới tri thức có **từ 30 node và 50 edge trở lên**, đảm bảo độ phức tạp và tính liên kết cao của đồ thị.
- ✅ **Trực quan hoá Graph:** Giao diện tích hợp công cụ vẽ đồ thị vật lý (Force-directed graph) ngay trên màn hình Chatbot.
- ✅ **Tương tác Chi tiết:** Nhờ sức mạnh của `Pyvis`, người dùng có thể **hover (di chuột)** hoặc **click** vào từng node/cạnh trên màn hình để xem `description` chi tiết của thực thể hoặc ý nghĩa của mối quan hệ. Đồ thị hỗ trợ kéo thả, zoom-in, zoom-out mượt mà.
- ✅ **Khả năng truy vấn (GraphRAG):** Hệ thống không chỉ lưu trữ mà còn kết hợp Vector Database để tìm kiếm ngữ nghĩa, kết hợp với LLM để suy luận, dạo chơi trên đồ thị (Graph Traversal) và tổng hợp ra câu trả lời cuối cùng chính xác nhất.

---

## 🛠 Tech Stack & Framework

Hệ thống được xây dựng trên các công nghệ và Framework hiện đại nhất:

- **Ngôn ngữ:** Python 3.10+
- **LLM Core Engine:** Tích hợp mô hình ngôn ngữ lớn (LLM) qua NVIDIA API / OpenAI API.
- **Graph Database:** **Neo4j** (Lưu trữ và quản lý cấu trúc mạng lưới Thực thể - Quan hệ, sử dụng câu lệnh Cypher).
- **Vector Database:** **Qdrant** (Lưu trữ Embedding của các Thực thể, phục vụ truy vấn Semantic Search tốc độ cao).
- **Web UI & Visualization:** **Streamlit** (Xây dựng Giao diện Chatbot & Dashboard) và **Pyvis** (Tạo Interactive Network Graph bằng HTML/JS).
- **PDF Parsing:** `pymupdf4llm` để bóc tách text chuẩn xác từ tài liệu.

---

## 🏗 Kiến trúc Hệ thống (3 Phase Chính)

Dự án được chia làm 3 giai đoạn (Phase) chính chạy nối tiếp nhau từ dữ liệu thô đến tương tác người dùng.

### Phase 1: Pipeline End-to-End Xử lý Dữ liệu (Ingestion Pipeline)
*Mục tiêu: Đọc tài liệu PDF và tự động xây dựng Knowledge Graph đưa vào Database.*

1. **Summarize & Metadata (`01_summarize.py`):** Băm nhỏ (chunking) file PDF, dùng LLM tóm tắt từng đoạn và tổng hợp thành bối cảnh chung của tài liệu.
2. **Ontology Generation (`02_generate_ontology.py`):** Dựa trên bản tóm tắt, LLM tự động phác thảo Ontology (Lược đồ miền) bao gồm các loại Node và loại Relationôiship phù hợp nhất với ngữ cảnh của file.
3. **Graph Extraction (`03_extract_graph.py`):** Duyệt qua từng chunk văn bản, ép LLM trích xuất các Thực thể và Mối quan hệ tuân thủ chặt chẽ theo Ontology đã định nghĩa (xuất ra định dạng JSON/Triplets).
4. **Build Knowledge Graph (`04_build_kg.py`):** 
   - Mã hóa (Embed) tên của các Thực thể và lưu vào Vector Database (**Qdrant**).
   - Đẩy toàn bộ Nodes (Thực thể) và Edges (Quan hệ) vào Graph Database (**Neo4j**), áp dụng logic MERGE để không bị trùng lặp.

### 🧠 Đi Sâu Vào Cấu Trúc Knowledge Graph & Ontology

Để đảm bảo Knowledge Graph phản ánh chính xác tri thức từ tài liệu, hệ thống áp dụng phương pháp trích xuất dựa trên **Ontology (Ontology-driven Extraction)**. Quá trình tạo Graph được kiểm soát chặt chẽ qua các thành phần và bước sau:

#### 1. Các Cấu Phần Của Một Ontology (Lược đồ Miền)
Ontology đóng vai trò như một "bản thiết kế" (blueprint) quy định cấu trúc của đồ thị. Việc định nghĩa trước Ontology giúp LLM không trích xuất ngẫu nhiên, mà phải tuân thủ các quy tắc nhất quán. Một Ontology trong hệ thống gồm 2 cấu phần cốt lõi:

*   **Node Labels (Định nghĩa các loại Thực thể):**
    *   **Tên loại (Name):** Tên định danh của loại thực thể (Ví dụ: `Person`, `Organization`, `Technology`, `Concept`).
    *   **Mô tả (Description):** Giải thích chi tiết loại thực thể này đại diện cho đối tượng nào, giúp LLM hiểu rõ ngữ cảnh để phân loại chính xác khi đọc tài liệu thô.
    *   **Thuộc tính (Properties):** Các trường dữ liệu đi kèm làm rõ thực thể (ví dụ: tuổi, chức vụ).
*   **Relationship Types (Định nghĩa các loại Quan hệ):**
    *   **Tên quan hệ (Name):** Tên định nghĩa sự liên kết (Ví dụ: `FOUNDED_BY`, `USES_TECHNOLOGY`, `HAS_IMPACT_ON`). Thường viết hoa và nối bằng dấu gạch dưới.
    *   **Mô tả (Description):** Giải thích ý nghĩa của mối quan hệ và hoàn cảnh áp dụng.
    *   **Ràng buộc Node (Domain & Range):** Xác định quy tắc nối bắt buộc. Ví dụ: Quan hệ `FOUNDED_BY` chỉ hợp lệ khi nối từ Node `Organization` (Domain/Source) sang Node `Person` (Range/Target).

#### 2. Chi Tiết Cách Thức Tạo Ra Graph (Graph Extraction & Construction)
Sau khi có Ontology, hệ thống tiến hành duyệt từng đoạn văn bản để tự động "đúc" thành mạng lưới đồ thị. Quá trình này bao gồm các khía cạnh chi tiết đối với Node và Relationship:

**Bước 2.1: Nhận diện và Khởi tạo Node (Thực thể)**
*   **Trích xuất (Extraction):** LLM duyệt qua văn bản, tìm các đối tượng/khái niệm và đối chiếu với **Node Labels** trong Ontology để phân loại.
*   **Chuẩn hóa định danh (Entity Resolution):** Đảm bảo tính duy nhất. Các tên gọi khác nhau (VD: "Apple Inc.", "Apple", "Công ty Apple") được LLM đánh giá và quy về chung một Node gốc duy nhất.
*   **Sinh mô tả (Node Description):** Thay vì chỉ trích xuất tên, LLM tự động tổng hợp một đoạn văn ngắn mô tả ngữ cảnh, bản chất của thực thể đó trong tài liệu.
*   **Gắn nguồn vết (Provenance):** Mỗi Node mang theo danh sách `source_chunk_ids` – lưu vết chính xác đoạn văn bản nào sinh ra nó để phục vụ Explainability.

**Bước 2.2: Thiết lập Relationship (Cạnh/Mối quan hệ)**
*   **Định hình liên kết:** Khi 2 thực thể tương tác với nhau, LLM chọn một **Relationship Type** phù hợp từ Ontology.
*   **Tính định hướng (Directed Edge):** Quan hệ bắt buộc phải có hướng rõ ràng: Node Nguồn (Source) → Cạnh → Node Đích (Target).
*   **Mô tả cạnh (Edge Description):** Đây là điểm mạnh của hệ thống. LLM phải giải thích *tại sao* 2 thực thể lại liên kết với nhau. (VD: "Ông A là người sáng lập Công ty B vào năm 2024 theo tài liệu trang 5").

**Bước 2.3: Hợp nhất (Merge) vào Cơ sở Dữ liệu Đồ thị**
*   **Logic Tích lũy (Upsert/Merge):** Thay vì ghi đè, khi đẩy vào Neo4j, nếu Node/Relationship đã tồn tại (xuất hiện ở đoạn văn bản trước), hệ thống sẽ **cộng dồn mô tả** để có một bức tranh toàn cảnh (Multi-perspective) thay vì chỉ nhìn từ một đoạn ngắn.
*   **Vector hóa:** Tên và Mô tả tổng hợp của Node được nhúng thành Vector và đẩy sang **Qdrant** phục vụ tìm kiếm ngữ nghĩa siêu tốc.

### Phase 2: Pipeline End-to-End Truy vấn Dữ liệu (Query Pipeline)
*Mục tiêu: Nhận câu hỏi từ người dùng, quét đồ thị và tổng hợp câu trả lời dựa trên Graph Context.*

1. **Query Router & Entity Extraction:** Phân tích câu hỏi, viết lại câu hỏi (nếu cần) và trích xuất các từ khóa/thực thể trọng tâm.
2. **Vector Search (Qdrant):** Tìm kiếm vector các thực thể trên Qdrant để lấy ra các `Node ID` có độ trùng khớp cao nhất.
3. **Graph Expansion & LLM Pruning:**
   - Dùng Cypher Query lấy toàn bộ các node lân cận (Neighbors) của `Node ID` vừa tìm được trong Neo4j.
   - Sử dụng LLM để **cắt tỉa (Prune)**: Loại bỏ các cạnh nhiễu, chỉ giữ lại các mối quan hệ thực sự liên quan đến câu hỏi.
4. **Synthesis (Tổng hợp):** Truyền ngữ cảnh đồ thị đã lọc (Sub-graph Context) cùng lịch sử chat vào LLM để viết câu trả lời cuối cùng mạch lạc. Lọc lại chính xác những cạnh mà LLM đã tham chiếu để hiển thị.

### Phase 3: Giao diện Visualize & Chatbot App
*Mục tiêu: Tương tác với người dùng.*

- **Upload & Run:** Thanh Sidebar bên trái cho phép người dùng kéo thả file PDF. Khi bấm nút, hệ thống tự động chạy toàn bộ **Phase 1** ngầm bên dưới.
- **Chatbot Interface:** Khung chat chính giữa màn hình hoạt động như ChatGPT, có nhớ Context lịch sử.
- **Interactive Visualization (`visualize.py`):** Khi Chatbot trả lời, nó sẽ sinh ra một đồ thị **Pyvis** thu nhỏ nhúng trực tiếp bằng `streamlit.components.v1`. Đồ thị này **chỉ hiển thị đúng các node và cạnh được LLM sử dụng** để trả lời câu hỏi hiện tại, giúp người dùng dễ dàng kiểm chứng thông tin (Explainable AI).

---

## 🚀 Hướng dẫn Cài đặt & Chạy App

**1. Cài đặt thư viện**
```bash
pip install -r requirements.txt
```

**2. Cấu hình biến môi trường**
Tạo file `.env` tại thư mục gốc và điền các thông tin:
```env
# Database Credentials
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password

QDRANT_URL=http://localhost:6333
# API Keys (LLM)
NVIDIA_API_KEY=your_nvidia_api_key
```

**3. Khởi chạy Ứng dụng**
```bash
streamlit run app.py
```
- Mở trình duyệt tại `http://localhost:8501`.
- Cột trái: Upload file PDF và nhấn "Xử lý và tạo Knowledge Graph".
- Cột phải: Chat và xem đồ thị trực quan nảy sinh tương ứng với mỗi câu trả lời.
