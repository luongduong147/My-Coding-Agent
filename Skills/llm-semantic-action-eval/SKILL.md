---
name: llm-semantic-action-eval
description: "Đánh giá action của AI agent bằng LLM judge: phân loại intent 2 tầng (user_goal + current_action), gửi toàn bộ chuỗi tool thật (tên+args+kết quả) cho LLM chấm binary PASS/FAIL. DÙNG KHI: đánh giá chất lượng tool calling của agent, kiểm tra chain-of-tool có hợp lý không, đo pass rate action, phân tích lỗi routing. Project-agnostic — chỉ cần cung cấp tool catalog + tool trace events."
---

# LLM Semantic Action Evaluation

Skill này đóng gói phương pháp **phân loại intent 2 tầng** (deterministic)
+ **1 LLM call/turn** (binary semantic validation) để đánh giá chất lượng
tool calling của AI agent. Project-agnostic: tái dùng được cho bất kỳ hệ thống
nào có trace tool (LangGraph, CrewAI, AutoGen, custom orchestrator...).

## Vì sao cần 2 tầng intent

Test truyền thống gán 1 intent cho mỗi turn: ví dụ "WRITE", "RESEARCH", "CONFIRM".
Nhưng thực tế một turn vừa có **mục tiêu cuối của user** (user_goal), vừa có
**hành động hiện tại agent đang làm** (current_action).

Ví dụ:
- User gõ *"Viết báo cáo phân tích thị trường cho sản phẩm X"*
  → `user_goal = GENERATE` (họ muốn có tài liệu)
  → `current_action = SEARCH` (agent phải tra dữ liệu TRƯỚC KHI viết)

Gán intent đơn = GENERATE → test sai: check "tool đầu tiên phải là generate"
→ fail oan. Gán = SEARCH → cũng sai: check "có generate cuối flow không"
→ pass nhưng không kiểm tra được.

**Giải pháp:** 2 tầng độc lập:
1. **user_goal** — user cuối cùng muốn đạt được gì?
2. **current_action** — turn này agent NÊN làm gì để tiến tới goal?

Hai tầng kiểm tra ĐỘC LẬP: user_goal đúng không bắt current_action phải sai,
current_action đúng không có nghĩa user_goal đã được đáp ứng.

## Quy trình 4 bước

### Bước 1 — Chuẩn bị tool catalog

Trước khi đánh giá, PHẢI có mô tả tool cho LLM judge.
Đây là phần DUY NHẤT cần tùy chỉnh cho từng project.

Template: `scripts/tool_catalog_template.json`

```json
{
  "project": "My Project",
  "tools": {
    "search_knowledge": "Tìm kiếm tri thức nội bộ. Input: query string. Trả về danh sách kết quả liên quan.",
    "search_details": "Tìm chi tiết từng mục. Input: query + context. Có thể gọi song song.",
    "generate_document": "Sinh tài liệu hoàn chỉnh. Input: brief/instruction. Chỉ dùng khi đã có đủ context.",
    "ask_user": "Hỏi người dùng để làm rõ — INTERRUPT flow. Input: câu hỏi + lựa chọn.",
    "edit_content": "Sửa nội dung đã sinh. Input: mục cần sửa + chỉ dẫn.",
    "search_memory": "Truy hồi dữ liệu từ bộ nhớ dài hạn. Input: query.",
    "web_search": "Tìm kiếm trên web. Input: query. Chỉ dùng khi nội bộ không có."
  },
  "goal_keywords": {
    "GENERATE": ["viết", "soạn", "tạo", "sinh", "generate", "create"],
    "EDIT": ["sửa", "edit", "điều chỉnh", "cập nhật"],
    "QUERY": ["tra cứu", "tìm", "search", "hỏi", "có gì"],
    "CONFIRM": ["✓", "ok", "chốt", "đồng ý", "xác nhận", "[select]"]
  },
  "action_tool_map": {
    "generate": ["generate", "compose", "create"],
    "edit": ["edit", "update", "modify"],
    "clarify": ["ask", "clarify", "confirm"]
  }
}
```

### Bước 2 — Trích xuất dữ liệu tool trace

Từ trace/log system, trích xuất mỗi turn thành format chuẩn:

```json
{
  "session_id": "abc-123",
  "turn_id": "T-001",
  "user_chat": "Viết báo cáo về thị trường X",
  "events": [
    {"type": "agent_tool_decision", "text": "tôi sẽ tìm dữ liệu...", "tools": ["search_knowledge"]},
    {"type": "tool_use", "tool": "search_knowledge", "args": "..."},
    {"type": "tool_result", "tool": "search_knowledge", "status": "OK", "note": "", "result": "..."},
    {"type": "agent_tool_decision", "text": "...", "tools": ["search_details", "search_details"]},
    {"type": "tool_use", "tool": "search_details", "args": "..."},
    {"type": "tool_result", "tool": "search_details", "status": "OK", "note": ""},
    {"type": "agent_reply", "text": "Đây là kết quả tìm được..."}
  ]
}
```

Script mẫu: `scripts/extract_events.py` — trích từ bất kỳ trace system nào.
Có sẵn adapter cho `pas_ai_trace` (Postgres). Với trace system khác,
implement hàm `extract(args)` trong custom script rồi dùng `--custom`.

### Bước 3 — Chạy LLM semantic eval

Script `scripts/run_eval.py` nhận:

| Input | Mô tả |
|---|---|
| `--catalog tool_catalog.json` | Mô tả tool + keyword map + action map |
| `--data chat_tool_history.json` | Events mỗi turn |
| `--model deepseek-v4-flash` | Model judge (bất kỳ OpenAI-compatible API) |
| `--base-url`, `--api-key` | API config (hoặc dùng env) |
| `--n-sample 5` | Số mẫu LLM mỗi turn (để có CI) |

Với mỗi turn:
1. **Phân loại 2 tầng** (deterministic, từ catalog):
   - `user_goal` ∈ {GENERATE, EDIT, QUERY, CONFIRM, OTHER} — từ keyword map
   - `current_action` ∈ {SEARCH, CLARIFY, GENERATE, EDIT, IDLE} — từ tool map
2. **Gửi 1 LLM call** với: user_chat + tool catalog + toàn bộ chuỗi event
   → binary PASS/FAIL + reason
3. **Checkpoint** sau mỗi turn → resume được nếu API fail

### Bước 4 — Tổng hợp kết quả

Script `scripts/report.py` sinh báo cáo markdown:
- Pass rate tổng + theo `user_goal` + theo `current_action`
- Cross-table: `user_goal × current_action` — ma trận phát hiện gap
- Top failure patterns
- Tool usage distribution
- GEval comparison (nếu có file GEval kết quả)

## Schema

### Input: tool_catalog.json

```json
{
  "project": "string",
  "tools": {
    "tool_name": "1-2 câu: làm gì, khi nào dùng, input format"
  },
  "goal_keywords": {
    "GENERATE": ["keywords..."] ,
    "EDIT": ["keywords..."],
    "QUERY": ["keywords..."],
    "CONFIRM": ["keywords..."]
  },
  "action_tool_map": {
    "generate": ["tool_prefixes_or_names..."],
    "edit": ["..."],
    "clarify": ["..."]
  }
}
```

- `tool_name`: map with `.lower()` — "compose_prd" matches trigger "compose"
- Debug: run `--verbose` to see intent assignments

### Input: chat_tool_history.json

```json
[{
  "session_id": "string",
  "turn_id": "string",
  "user_chat": "string",
  "events": [{
    "type": "agent_tool_decision|tool_use|tool_result|agent_reply",
    "text": "string",      "tools": ["string"],
    "tool": "string",      "args": "string",
    "status": "string",    "note": "string",      "result": "string"
  }]
}]
```

### Output: eval_results.json

```json
[{
  "session_id": "string",   "turn_id": "string",
  "user_chat": "string",    "user_goal": "GENERATE|EDIT|QUERY|CONFIRM|OTHER",
  "current_action": "SEARCH|CLARIFY|GENERATE|EDIT|IDLE",
  "tools_called": ["string"],
  "llm_pass": true,         "llm_reason": "string",
  "n_samples": 5,           "n_pass": 4, "n_fail": 1
}]
```

## 2 tầng intent — chi tiết

### Tầng 1: user_goal

Phân loại từ `user_chat` bằng keyword matching (config trong catalog).

| user_goal | Ý nghĩa | Cấu hình trong `goal_keywords` |
|---|---|---|
| **GENERATE** | User muốn tạo content mới | Keywords về "viết/soạn/tạo/generate" |
| **EDIT** | User muốn sửa content đã có | Keywords về "sửa/edit/điều chỉnh" |
| **QUERY** | User muốn tra cứu, hỏi đáp | Keywords về "tìm/tra cứu/hỏi" |
| **CONFIRM** | User xác nhận/chốt/chọn | Keywords ngắn: "ok/chốt/[select]" |
| **OTHER** | Ngoài các nhóm trên | Fallback |

### Tầng 2: current_action

Phân loại từ `tools_called` bằng prefix matching (config trong catalog).

| current_action | Ý nghĩa | Cấu hình trong `action_tool_map` |
|---|---|---|
| **SEARCH** | Đang tra cứu/thu thập dữ liệu | Mọi tool KHÔNG thuộc generate/edit/clarify |
| **CLARIFY** | Đang hỏi user để làm rõ | Tools match `action_tool_map.clarify` |
| **GENERATE** | Đang sinh nội dung mới | Tools match `action_tool_map.generate` |
| **EDIT** | Đang sửa nội dung đã có | Tools match `action_tool_map.edit` |
| **IDLE** | Không gọi tool nào | turn có 0 tool_use events |

### Cách dùng cross-table

Sau khi chạy eval, report sinh bảng `user_goal × current_action`:

```
User Goal × Current Action:
  GENERATE × SEARCH:     18%  ← agent nên generate nhưng chỉ search → GAP
  GENERATE × CLARIFY:    33%  ← agent hỏi thêm, có thể hợp lý
  GENERATE × GENERATE:   25%  ← agent generate trực tiếp → TỐT
  CONFIRM × CLARIFY:     89%  ← user confirm, agent hỏi thêm chi tiết → TỐT
  QUERY × SEARCH:       100%  ← user hỏi, agent search → HOÀN HẢO
```

## Prompt LLM

Template cố định, project-agnostic:

```
You are an expert AI agent evaluator. Given:
- A USER's chat message
- A CATALOG of available tools with descriptions
- The agent's step-by-step TOOL SEQUENCE (actual tools called, with args and results)

Determine if the agent's tool sequence LOGICALLY MAKES SENSE for the user's request.

TOOL CATALOG:
{tool_catalog}

Evaluation criteria:
1. Is each tool call PURPOSEFUL — does it serve the user's request?
2. Does the sequence PROGRESS logically, or LOOP without adding value?
3. Are there SKIPPED steps? If the user wants content generated and the agent
   has enough context, did it call the generation tool?
4. Irrelevant tools or over-clarification → FAIL.
5. Parallel calls to the same tool with DIFFERENT inputs is OK (not a loop).

Output ONLY JSON: {"pass": true/false, "reason": "1-2 sentences"}

---
USER CHAT: {user_chat}
USER GOAL: {user_goal}
CURRENT ACTION: {current_action}

TOOL SEQUENCE:
{turn_text}
---
JSON:
```

## Cách dùng

```bash
# Bước 0: Cài đặt
pip install openai

# Bước 1: Tạo tool catalog cho project của bạn
cp scripts/tool_catalog_template.json my_project_catalog.json
# → Sửa: tools, goal_keywords, action_tool_map

# Bước 2: Trích xuất tool trace
#   Cách A: từ Postgres (pas_ai_trace)
python scripts/extract_events.py \
  --db-host <host> --db-port 5444 --db-name <db> \
  --db-user <user> --db-pass <pass> \
  --session-filter "session_id LIKE 'test-%'" \
  --output chat_tool_history.json

#   Cách B: custom extractor
python scripts/extract_events.py \
  --custom my_extractor.py \
  --output chat_tool_history.json

# Bước 3: Chạy eval
python scripts/run_eval.py \
  --catalog my_project_catalog.json \
  --data chat_tool_history.json \
  --model deepseek-v4-flash \
  --output eval_results.json \
  --n-sample 5

# Bước 4: Báo cáo
python scripts/report.py \
  --data eval_results.json \
  --geval geval_results.json \  # optional comparison
  --output report.md
```

## So sánh với GEval

| | GEval (DeepEval) | Skill này |
|---|---|---|
| **LLM calls/turn** | 2 | 1 |
| **Steps** | LLM tự sinh mỗi lần chạy | Không cần — đánh giá trực tiếp |
| **Output** | Score 0-10 (khó debug) | PASS/FAIL + reason (debug được) |
| **Tool data** | Không thấy tool thật | Thấy toàn bộ tool sequence |
| **Intent model** | 1 tầng | **2 tầng** (goal + action) |
| **Project setup** | Setup DeepEval + criteria | 1 file JSON tool catalog |
| **Reproducibility** | ~70% | ~90% |
