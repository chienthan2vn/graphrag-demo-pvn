# HARNESS_ENGINEERING.md

## 1. Mục tiêu

Harness Engineering là việc xây dựng môi trường vận hành cho Agent thay vì chỉ tối ưu prompt.

Mục tiêu:

* Tăng độ tin cậy của Agent.
* Giảm hallucination.
* Giảm context loss giữa các session.
* Ngăn scope creep.
* Tạo khả năng audit, replay và debugging.
* Biến việc phát triển phần mềm thành quy trình có thể đo lường và xác minh.

Công thức:

```text
Agent Reliability
=
Model
+
Harness
```

Không sửa model trước khi sửa Harness.

---

# 2. 5 Harness Subsystems

Mọi hệ thống Agent phải có đủ 5 subsystem.

## 2.1 Instructions

Trả lời câu hỏi:

```text
Agent cần làm gì?
```

Ví dụ:

```text
AGENTS.md
ARCHITECTURE.md
CODING_STANDARDS.md
```

Không nhồi toàn bộ hướng dẫn vào một file duy nhất.

---

## 2.2 Scope

Trả lời câu hỏi:

```text
Agent được phép thay đổi gì?
```

Ví dụ:

```text
FEATURES.json
TASKS.yaml
SPRINT_CONTRACT.md
```

---

## 2.3 State

Trả lời câu hỏi:

```text
Hệ thống đang ở trạng thái nào?
```

Ví dụ:

```text
PROGRESS.md
FEATURES.json
CHANGELOG.md
```

---

## 2.4 Verification

Trả lời câu hỏi:

```text
Làm sao biết công việc hoàn thành?
```

Ví dụ:

```text
pytest
ruff
mypy
build
smoke test
```

---

## 2.5 Lifecycle

Trả lời câu hỏi:

```text
Session bắt đầu như thế nào?
Session kết thúc như thế nào?
```

Ví dụ:

```text
init.sh
verify.sh
cleanup.sh
```

---
# 3. 12 Principle

## 3.1. Principle 1

### Strong Models ≠ Reliable Execution

Model mạnh không đồng nghĩa với kết quả ổn định.

Mọi lỗi phải được phân loại vào:

```text
Task Specification
Context
Environment
Verification
State
```

Không đổ lỗi cho model trước.

---

## 3.2. Principle 2

### Harness > Prompt

Không cố gắng giải quyết mọi vấn đề bằng prompt.

Ưu tiên:

```text
Instructions
State
Verification
Observability
Lifecycle
```

trước khi sửa prompt.

---

## 3.3. Principle 3

### Repository = Single Source Of Truth

Nếu Agent không nhìn thấy trong repo:

```text
=> Không tồn tại
```

Không phụ thuộc:

```text
Slack
Discord
Jira
Notion
Confluence
Email
```

Thông tin quan trọng phải được đưa vào repo.

---

## 3.4. Principle 4

### Split Instructions

Không sử dụng:

```text
AGENTS.md
(5000+ dòng)
```

Nên chia:

```text
AGENTS.md
ARCHITECTURE.md
API_GUIDE.md
CODING_STANDARDS.md
DEPLOYMENT.md
```

Mỗi file phục vụ một mục đích.

---

## 3.5. Principle 5

### Persist Context Across Sessions

Agent phải có khả năng tiếp tục công việc sau khi session kết thúc.

Lưu:

```text
Current Feature
Current Status
Known Issues
Pending Tasks
```

Ví dụ:

```text
PROGRESS.md
```

Không được phụ thuộc vào memory của model.

---

## 3.6. Principle 6

### Initialize Before Every Session

Mỗi session phải bắt đầu bằng:

```text
Environment Validation
Dependency Validation
Repository Validation
```

Ví dụ:

```bash
./scripts/init.sh
```

Kiểm tra:

* Python version
* Node version
* Dependencies
* Database
* Docker

Nếu init fail:

```text
STOP
```

Không tiếp tục implementation.

---

## 3.7. Principle 7

### WIP = 1

Agent chỉ được làm:

```text
1 feature
```

tại một thời điểm.

Không:

```text
Feature A
Feature B
Feature C
```

song song.

Mọi feature khác:

```text
not_started
```

---

## 3.8. Principle 8

### Feature List = Primitive

Mỗi feature phải có cấu trúc:

```json
{
  "id": "F01",
  "behavior": "...",
  "verification": "...",
  "state": "..."
}
```

Không sử dụng:

```text
Shopping cart 90% complete
```

Mô tả phải đo lường được.

---

### Feature State Machine

```text
not_started
    ↓
active
    ↓
passing
```

hoặc

```text
not_started
    ↓
active
    ↓
blocked
```

Passing là trạng thái cuối.

Không rollback.

---

## 3.9. Principle 9

### Never Declare Victory Early

Agent không được phép sử dụng:

```text
Should work
Probably fixed
Looks good
Almost done
```

Mọi kết luận phải dựa trên:

```text
Verification Evidence
```

Không có bằng chứng:

```text
Feature != Complete
```

---

## 3.10. Principle 10

### Only Full Pipeline Verification Counts

Không chấp nhận:

```bash
pytest tests/test_x.py
```

rồi đánh dấu completed.

Pipeline tối thiểu:

```text
Tests
Lint
Type Check
Build
Smoke Test
```

Ví dụ:

```bash
pytest
ruff check .
mypy .
docker build .
curl localhost:8000/health
```

Tất cả phải pass.

---

## 3.11. Principle 11

### Observability First

Không debug mù.

---

### Runtime Observability

Ghi nhận:

```text
Lifecycle Events
Feature Events
Errors
Warnings
Performance Metrics
```

Ví dụ:

```text
UPLOAD_STARTED
FILE_VALIDATED
FILE_STORED
UPLOAD_SUCCESS
```

---

### Error Context

Không ghi:

```text
Error
```

Phải ghi:

```json
{
  "feature": "upload",
  "step": "store_file",
  "filename": "a.pdf",
  "error": "disk_full"
}
```

---

### Process Observability

Mọi task phải có Sprint Contract.

Ví dụ:

```yaml
TASK: F01

IN_SCOPE:
  - upload endpoint

OUT_OF_SCOPE:
  - graph extraction

DONE_WHEN:
  - api returns 201
  - verification pass
```

---

## Acceptance Scorecard

| Dimension     | A              | B               | C        | D    |
| ------------- | -------------- | --------------- | -------- | ---- |
| Correctness   | All tests pass | Main flow works | Partial  | Fail |
| Testing       | Main + Edge    | Main only       | Skeleton | None |
| Type Safety   | Full           | Mostly          | Partial  | None |
| Observability | Complete       | Good            | Limited  | None |

---

## 3.12. Principle 12

### Leave A Clean State

Mỗi session phải kết thúc với trạng thái rõ ràng.

Bắt buộc:

```text
Update Progress
Update Feature State
Commit Changes
Cleanup Environment
```

Ví dụ:

```bash
./scripts/cleanup.sh
```

---

# 4. Required Files

## 4.1. Mandatory

```text
AGENTS.md
ARCHITECTURE.md
FEATURES.json
PROGRESS.md
```

---

## 4.2. Recommended

```text
CODING_STANDARDS.md
API_GUIDE.md
TESTING_GUIDE.md
DEPLOYMENT.md
```

---

# 5. Agent Session Lifecycle

```text
User Request
    ↓
init.sh
    ↓
Read Instructions
    ↓
Read Features
    ↓
Read Progress
    ↓
Create Sprint Contract
    ↓
Implement Feature
    ↓
Observe Runtime
    ↓
Run Verification
    ↓
Pass?
    ├── No → Continue
    └── Yes
    ↓
Update State
    ↓
Commit
    ↓
Cleanup
    ↓
Session End
```

---

# 6. Definition Of Done

## 6.1. Feature Level

Một feature chỉ được đánh dấu:

```text
passing
```

khi:

* Scope được tuân thủ.
* Sprint contract được thỏa mãn.
* Full verification pass.
* Observability logs đầy đủ.
* Progress được cập nhật.
* Không còn trạng thái mơ hồ.

Nếu thiếu bất kỳ điều nào:

```text
Feature != Complete
```

---

## 6.2. Golden Rule

Khi Agent mắc lỗi:

KHÔNG sửa prompt trước.

Thực hiện:

```text
Observe
↓
Find Harness Layer
↓
Fix Harness
↓
Re-run
```

Mục tiêu:

```text
Same mistake
Never happens twice
```
