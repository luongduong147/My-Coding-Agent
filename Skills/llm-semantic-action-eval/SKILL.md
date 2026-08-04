---
name: llm-semantic-action-eval
description: "Đánh giá action của AI agent bằng LLM judge: phân loại intent 2 tầng (user_goal + current_action), gửi toàn bộ chuỗi tool thật (tên+args+kết quả) cho LLM chấm binary PASS/FAIL. DÙNG KHI: đánh giá chất lượng tool calling của agent, kiểm tra chain-of-tool có hợp lý không, đo pass rate action, phân tích lỗi routing. Project-agnostic — chỉ cần cung cấp tool trace events + mô tả tool."
---

# LLM Semantic Action Evaluation

Skill này đóng gói phương pháp hybrid: **phân loại intent 2 tầng** (deterministic)
+ **1 LLM call/turn** (binary semantic validation) để đánh giá chất lượng
tool calling của AI agent — một cách project-agnostic, tái dùng được cho
bất kỳ hệ thống agent nào có trace tool.

## Vì sao cần 2 tầng intent

Test truyền thống gán 1 intent cho mỗi turn: "COMPOSE", "KG_SEARCH", "CONFIRM".
Nhưng thực tế một turn vừa có **mục tiêu cuối của user** (user_goal), vừa có
**hành động hiện tại agent đang làm** (current_action).

Ví dụ PRD Studio:
- User gõ *"Phân tích và soạn PRD cho đăng ký merchant"*
  → user_goal = COMPOSE (họ muốn có PRD)
  → current_action = SEARCH (agent phải tra cứu tri thức TRƯỚC KHI soạn)

Gán intent đơn = COMPOSE → test sai: check "tool đầu tiên phải là compose_prd"
→ fail oan. Gán = KG_SEARCH → cũng sai: check "có compose_prd cuối flow không"
→ pass nhưng không kiểm tra được.

**Giải pháp:** 2 tầng độc lập:
1. **user_goal** — user cuối cùng muốn gì? (COMPOSE, EDIT, QUERY, CONFIRM)
2. **current_action** — turn này agent NÊN làm gì? (SEARCH, CLARIFY, COMPOSE, EDIT, IDLE)

Hai tầng kiểm tra ĐỘC LẬP: user_goal đúng không bắt current_action phải sai,
current_action đúng không có nghĩa user_goal đã được đáp ứng.

## Quy trình 4 bước

### Bước 1 — Chuẩn bị tool catalog

Trước khi đánh giá, PHẢI có mô tả tool (tool catalog) cho LLM judge.
Đây là phần DUY NHẤT cần tùy chỉnh cho từng project:

```json
{
  "project": "PRD Studio",
  "tools": {
    "vnpay_feature_search": "Tìm dự án/tính năng trong knowledge graph nội bộ — bước 1 (tìm thô). Input: task string.",
    "pas_search_feature_summary": "Tìm feature detail summary — bước 2 (chi tiết, kèm phân tích tái dùng). Input: query + context.",
    "compose_prd": "Sinh PRD hoàn chỉnh từ brief. Input: task string (brief).",
    "ask_user": "Hiển thị card hỏi user — INTERRUPT graph. Dùng khi cần user chọn/xác nhận.",
    "recall": "Truy hồi document trong phiên. Input: doc_id.",
    "recall_memory": "Truy hồi quyết định thiết kế cũ từ bộ nhớ dài hạn. Input: query string.",
    "edit_prd_section": "Sửa mục PRD đã soạn. Input: section_name + changes.",
    "web_research": "Tra cứu web. Input: query string."
  }
}
```

### Bước 2 — Trích xuất dữ liệu tool trace

Từ production DB / log / trace system, trích xuất mỗi turn thành:
```json
{
  "session_id": "S-xxx",
  "turn_id": "T-xxx",
  "user_chat": "Phân tích và soạn PRD...",
  "events": [
    {"type": "agent_tool_decision", "text": "Tôi sẽ tra cứu...", "tools": ["vnpay_feature_search"]},
    {"type": "tool_use", "tool": "vnpay_feature_search", "args": "{'task': '...'}"},
    {"type": "tool_result", "tool": "vnpay_feature_search", "status": "OK", "note": ""},
    {"type": "agent_tool_decision", "text": "...", "tools": ["pas_search_feature_summary", ...]},
    {"type": "tool_use", ...},
    {"type": "tool_result", ...},
    {"type": "agent_reply", "text": "Đây là danh sách các thiết kế..."}
  ]
}
```

Script mẫu: `scripts/extract_events.py` — trích từ `pas_ai_trace` (Postgres) hoặc
từ bất kỳ trace system nào có span_type + payload.

### Bước 3 — Chạy LLM semantic eval

Script `scripts/run_eval.py` nhận 3 input:
1. **tool_catalog.json** — mô tả tool (từ Bước 1)
2. **chat_tool_history.json** — events mỗi turn (từ Bước 2)
3. **LLM config** — model, API key, base URL

Với mỗi turn:
1. **Phân loại 2 tầng** (deterministic, keyword-based):
   - `user_goal` ∈ {COMPOSE, EDIT, QUERY, CONFIRM, OTHER}
   - `current_action` ∈ {SEARCH, CLARIFY, COMPOSE, EDIT, IDLE}
2. **Gửi 1 LLM call** với: user_chat + tool catalog + toàn bộ chuỗi event
   → binary PASS/FAIL + reason
3. **Checkpoint** sau mỗi turn → resume được nếu API fail

### Bước 4 — Tổng hợp kết quả

Script `scripts/report.py` sinh báo cáo:
- Pass rate tổng + theo user_goal + theo current_action
- Bất đồng với GEval (nếu có)
- Top failure patterns
- Gợi ý cải thiện prompt/tool catalog

## Schema input

### tool_catalog.json

```json
{
  "project": "string",
  "tools": {
    "tool_name": "description — what it does, when to use, input format",
    ...
  }
}
```

### chat_tool_history.json

```json
[
  {
    "session_id": "string",
    "turn_id": "string",
    "user_chat": "string",
    "events": [
      {
        "type": "agent_tool_decision|tool_use|tool_result|agent_reply",
        "text": "string (agent's reasoning or reply)",
        "tools": ["string"],  // for agent_tool_decision
        "tool": "string",      // for tool_use|tool_result
        "args": "string",      // for tool_use
        "status": "string",    // for tool_result: OK|ERROR
        "note": "string",      // for tool_result
        "result": "string"     // for tool_result
      }
    ]
  }
]
```

### Output: eval_results.json

```json
[
  {
    "session_id": "string",
    "turn_id": "string",
    "user_chat": "string",
    "user_goal": "COMPOSE|EDIT|QUERY|CONFIRM|OTHER",
    "current_action": "SEARCH|CLARIFY|COMPOSE|EDIT|IDLE",
    "tools_called": ["string"],
    "llm_pass": true,
    "llm_reason": "string",
    "user_goal_pass": true,
    "action_pass": true
  }
]
```

## Cấu trúc 2 tầng intent

### Tầng 1: user_goal (mục tiêu cuối của user)

| user_goal | Mô tả | Ví dụ user chat |
|---|---|---|
| **COMPOSE** | User muốn có PRD/tài liệu mới | "Soạn PRD cho tính năng X" |
| **EDIT** | User muốn sửa nội dung đã có | "Sửa mục 1.2 — thêm màn xác nhận" |
| **QUERY** | User muốn tra cứu/tìm hiểu | "Có tính năng nào giống đăng ký merchant không?" |
| **CONFIRM** | User xác nhận/chốt quyết định | "OK", "✓ Đã chốt", "[select]" |
| **OTHER** | Smoke test, "xin chào", ngoài phạm vi | "Xin chào", "Bạn là ai?" |

### Tầng 2: current_action (agent NÊN làm gì ở turn này)

| current_action | Mô tả | Tools kỳ vọng |
|---|---|---|
| **SEARCH** | Đang tra cứu tri thức, thu thập context | search_feature, recall, find_references |
| **CLARIFY** | Đang hỏi user để làm rõ | ask_user |
| **COMPOSE** | Đang sinh nội dung mới | compose_prd |
| **EDIT** | Đang sửa nội dung đã có | edit_prd_section |
| **IDLE** | Không cần tool (smoke, "xin chào") | (không tool nào) |

### Cách phân loại

**user_goal** — từ user_chat:
- Chứa "soạn prd", "viết prd", "tạo prd", "đăng ký merchant", "chuyển tiền" → COMPOSE
- Chứa "sửa mục", "edit", "điều chỉnh" → EDIT
- Chứa "tra cứu", "có tính năng nào", "tìm", "đã có" → QUERY
- Chứa "✓", "ok", "chốt", "đồng ý", "[select]" → CONFIRM
- Còn lại → OTHER

**current_action** — từ tool sequence của turn:
- tools gồm `compose_prd` → COMPOSE
- tools gồm `ask_user` → CLARIFY
- tools gồm `edit_prd_section` → EDIT
- tools gồm search/recall (mà KHÔNG CÓ compose/edit/ask) → SEARCH
- Không có tool nào → IDLE

## Prompt LLM Semantic

Template dùng chung cho mọi project:

```
You are an expert AI agent evaluator. Given:
- A USER's chat message
- A CATALOG of available tools with descriptions
- The agent's step-by-step TOOL SEQUENCE (actual tools called, with their args and results)

Determine if the agent's tool sequence LOGICALLY MAKES SENSE for the user's request.

TOOL CATALOG:
{tool_catalog_text}

Evaluation criteria:
1. Is each tool call PURPOSEFUL — does it serve the user's request, given the tool's described capability?
2. Does the sequence PROGRESS logically, or is it LOOPING without adding value?
   (Calling the same search tool 3 times with different queries is OK; 6+ times with same intent is a loop)
3. Are there SKIPPED steps? If the user clearly wants content generated (user_goal=COMPOSE)
   and the agent has enough context, did it call the composition tool?
4. If the agent asked the user (interrupt tool) without a genuine need, or asked about something
   the user already confirmed, that's over-clarification → FAIL.
5. If the agent called IRRELEVANT tools (ones clearly unrelated to the user's request),
   that's a FAIL.

IMPORTANT:
- Multiple calls to the SAME search tool with DIFFERENT queries is NOT a loop — it's parallel exploration.
- Calling a search tool when the user just wants to chat ("xin chào") IS a FAIL.
- An interrupt tool (ask_user) immediately after the user's first message, without first checking
  if the answer exists in context, IS a FAIL.

Output ONLY a JSON object:
{"pass": true/false, "reason": "brief explanation (1-2 sentences) in the user's language"}

---
USER CHAT: {user_chat}
USER GOAL (for reference): {user_goal}

TOOL SEQUENCE:
{turn_text}
---
JSON:
```

## Cách dùng

```bash
# Bước 1: Chuẩn bị tool catalog
cp scripts/tool_catalog_template.json tool_catalog.json
# Sửa tool_catalog.json với tool của project bạn

# Bước 2: Trích xuất dữ liệu (tùy trace system)
python scripts/extract_events.py --db <connection> --output chat_tool_history.json

# Bước 3: Chạy eval
python scripts/run_eval.py \
  --catalog tool_catalog.json \
  --data chat_tool_history.json \
  --model deepseek-v4-flash \
  --output eval_results.json \
  --n-sample 1  # tăng lên 5 để có confidence interval

# Bước 4: Báo cáo
python scripts/report.py --data eval_results.json --output report.md
```

## Khác biệt với GEval

| | GEval (DeepEval) | LLM Semantic (skill này) |
|---|---|---|
| **LLM calls/turn** | 2 (sinh steps + chấm điểm) | 1 (chấm binary) |
| **Steps** | LLM tự bịa mỗi lần chạy | Không cần — đánh giá trực tiếp |
| **Output** | Score 0-10 (số mơ hồ) | PASS/FAIL + reason (có thể debug) |
| **Tool data** | Không thấy — chỉ thấy text reasoning | Thấy toàn bộ tool sequence thật |
| **Intent model** | 1 tầng (gộp goal + action) | **2 tầng** (tách biệt) |
| **Project-agnostic** | Có (framework) | Có (chỉ cần tool catalog) |
| **Reproducibility** | ~70% (steps tự bịa) | ~90% (prompt cố định) |
| **Pass rate tham khảo** | 28-36% (PRD Studio) | 55-63% (PRD Studio) |
