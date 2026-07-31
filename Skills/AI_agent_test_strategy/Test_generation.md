---
name: ai-agent-test-strategy
description: "Xây chiến lược test và sinh file workbook (.xlsx) test case cho hệ thống AI/LLM/agent — chatbot, RAG, multi-agent orchestrator (LangGraph, v.v.), hoặc bất kỳ hệ thống nào có phần sinh nội dung bằng LLM. Dùng skill này bất cứ khi nào người dùng nhắc đến: viết test case cho AI/chatbot/agent, EDA hội thoại, test hội thoại đa turn, đo pass rate hoặc tính bất định của LLM, phân loại lỗi hệ thống AI, chuẩn bị golden dataset hoặc eval set, tích hợp DeepEval/RAGAS/promptfoo, hoặc yêu cầu một bộ test case dạng bảng/excel cho hệ thống có LLM — kể cả khi họ không dùng đúng từ 'test case' hay 'QA'. Không dùng skill này cho việc test phần mềm thông thường không có LLM."
---

# AI Agent Test Strategy

Skill này đóng gói một phương pháp: **trước khi viết bất kỳ test case nào
cho hệ thống có LLM, phải phân loại hành vi đó vào đúng 1 trong 4 loại
luồng** — vì mỗi loại luồng cần một kỹ thuật test và một tiêu chí pass/fail
hoàn toàn khác nhau. Trộn lẫn chúng là nguyên nhân phổ biến nhất khiến bộ
test cho hệ thống AI vừa tốn kém vừa không đáng tin.

## Vì sao cần phân loại trước khi viết test

Test phần mềm truyền thống giả định: cùng input → luôn cùng output → assert
bằng `==`. Hệ thống có LLM phá vỡ giả định này ở nhiều **nhưng không phải
tất cả** các điểm. Một hệ thống agent thật (orchestrator + graph + memory +
LLM) thường có phần lớn "bộ xương" — routing theo điều kiện đếm được, sinh
ID tất định, tính toán ngân sách, parse template — vẫn hoàn toàn tất định.
Chỉ phần **nội dung** thực sự do LLM sinh mới bất định.

Test tất định bằng LLM-judge sẽ che giấu bug thật dưới lớp nhiễu thống kê.
Test nội dung LLM bằng so khớp chuỗi chính xác sẽ luôn fail dù hệ thống
đúng. Vì vậy bước đầu tiên luôn là phân loại — đọc kỹ
`references/test_flow_taxonomy.md` trước khi làm bất cứ điều gì khác.

## Quy trình 5 bước

### Bước 1 — Xác định kiến trúc thật, không đoán

Test case chỉ có giá trị khi dùng đúng tên hàm/node/bảng thật trong code.
Nếu người dùng đã cung cấp tài liệu kiến trúc/code, đọc trực tiếp. Nếu
không có quyền đọc code (ví dụ đang ở giao diện chat không có công cụ đọc
file), dùng `references/architecture_extraction_prompt.md` — một prompt
mẫu để nhờ một coding agent khác (Claude Code, DeepSeek, v.v., có quyền đọc
codebase) trích xuất thông tin cần thiết rồi dán kết quả lại.

Đừng bịa tên hàm/node/bảng dù chỉ để "làm ví dụ minh hoạ" — nó sẽ bị hiểu
nhầm là thật và lẫn vào workbook cuối cùng.

### Bước 2 — Liệt kê use case theo góc nhìn NGƯỜI DÙNG

Trước khi nhìn vào code, tự hỏi: "Nếu tôi là người dùng thật của sản phẩm
này, tôi sẽ làm những việc gì?" Danh sách use case phải xuất phát từ hành
vi người dùng (đặt câu hỏi, dán tài liệu, yêu cầu sửa, hỏi tiếp turn sau,
huỷ giữa chừng...), không phải từ danh sách hàm trong code — góc nhìn code
dễ bỏ sót các use case liên turn hoặc use case lỗi/biên mà người dùng thật
sự gặp phải.

Luôn bao gồm các nhóm use case biên: input rỗng/cực dài/mơ hồ/mâu thuẫn,
mất kết nối tool/MCP giữa chừng, huỷ giữa luồng streaming, hỏi tiếp ở turn
sau (kỳ vọng hệ thống nhớ ngữ cảnh, không hỏi lại).

### Bước 3 — Phân loại mỗi use case theo 1 trong 4 loại luồng

Dùng heuristic quyết định trong `references/test_flow_taxonomy.md`. Nếu
một use case pha trộn nhiều loại luồng (rất thường gặp — ví dụ "search
knowledge graph" có phần route tất định nhưng nội dung candidate là LLM
sinh), **tách thành các use case con**, mỗi cái thuộc đúng 1 loại luồng.
Đừng cố nhét một test case đo cả 2 thứ khác bản chất cùng lúc.

### Bước 4 — Sinh test case theo đúng kỹ thuật của từng loại luồng

Chi tiết kỹ thuật và số lượng khuyến nghị cho từng loại nằm trong
`references/test_flow_taxonomy.md`. Tóm tắt nhanh:

| Loại luồng | Kỹ thuật sinh test | Số lượng khuyến nghị |
|---|---|---|
| Tuyến tính | equivalence partitioning + boundary value + error guessing | theo số nhánh thực tế của hàm (~5-10/hàm) |
| First-turn bất định | edge-case theo input (rỗng/dài/mơ hồ/đa ngôn ngữ/injection/ngoài phạm vi) + invariant | 20-30/use case |
| Multi-turn bất định | checkpoint theo từng node trong graph + N_sample 10-15 lần + pass rate | ~20/use case |
| Integration | expected tool + expected tham số + expected effect DB (SQL thật) | theo số tool/side-effect thực tế |

### Bước 5 — Đóng gói ra workbook

Điền dữ liệu vào file JSON theo schema bên dưới, rồi chạy:

```bash
python scripts/build_test_workbook.py --init-sample data.json   # tạo khung mẫu nếu chưa có
# sửa data.json với dữ liệu thật vừa thu thập ở Bước 1-4
python scripts/build_test_workbook.py --data data.json --output test_strategy.xlsx
```

Script tự sinh đủ 7 sheet với header, dropdown, freeze pane, và công thức
Excel (`Test_Run_Results`). Không cần viết lại code openpyxl mỗi lần — chỉ
cần đổ dữ liệu đúng schema.

## Schema dữ liệu đầu vào cho script

File JSON gồm các khoá sau (tất cả optional, thiếu khoá nào thì sheet đó
để trống, không lỗi):

```json
{
  "project_name": "string",
  "use_cases": [
    {"id": "UC01", "name": "...", "description": "...", "main_node": "...",
     "flow_type": "Tuyến tính|First-turn bất định|Multi-turn bất định|Integration",
     "priority": "P0-P3", "expected_test_count": 25, "test_file": "..."}
  ],
  "tc_tuyen_tinh": [
    {"id": "TC-L-001", "use_case": "UC01", "function": "tên_hàm() - file:line",
     "input": "...", "expected_output": "...",
     "assert_type": "equality|exception|type|structural",
     "test_file": "...", "priority": "P0-P3"}
  ],
  "tc_first_turn": [
    {"id": "TC-F-001", "use_case": "UC01", "input": "...",
     "edge_technique": "input rỗng|input cực dài|input mơ hồ|input đa ngôn ngữ|input chứa injection|input ngoài phạm vi|happy path",
     "invariant": "...", "deepeval_metric": "GEval|AnswerRelevancyMetric|...",
     "threshold": 0.7, "priority": "P0-P3"}
  ],
  "tc_multi_turn": [
    {"id": "TC-M-001", "use_case": "UC01", "scenario": "...",
     "checkpoint_sequence": "node_a -> node_b -> [interrupt] -> node_c",
     "invariant_per_checkpoint": "node_b: ...; node_c: ...",
     "n_sample": 12, "pass_rate_threshold": "90%",
     "deepeval_metric": "ConversationalGEval", "priority": "P0-P3"}
  ],
  "tc_integration": [
    {"id": "TC-I-001", "use_case": "UC01", "scenario": "...",
     "expected_tool": "tên_tool_thật", "expected_query_params": "...",
     "expected_db_effect": "bảng/row/điều kiện cụ thể",
     "assert_method": "câu SQL hoặc đường dẫn field", "priority": "P0-P3"}
  ]
}
```

Thêm `"is_example": true` vào bất kỳ dòng nào để nó được tô nền vàng trong
workbook (đánh dấu là ví dụ mẫu, không phải dữ liệu thật).

## Nguồn dữ liệu thật — đừng tự bịa kịch bản

Golden dataset (đặc biệt cho `tc_first_turn` và `tc_multi_turn`) nên bắt
nguồn từ lỗi thật quan sát được qua EDA hội thoại (đọc trace/log production
thật, gắn nhãn lỗi, rồi mới viết thành test case), không phải tự nghĩ ra
kịch bản. Nếu hệ thống có bảng trace (kiểu `ai_llm_traces`/`pas_ai_trace`),
đó là nguồn dữ liệu tốt nhất để xây use case và test case sát thực tế. Khi
dùng hội thoại thật, chỉ trích **scenario** (bối cảnh/ý định), không copy
nguyên văn cả hội thoại cũ — vì hội thoại cũ bị định hình bởi phản hồi của
hệ thống cũ, không còn đại diện khi test hệ thống/prompt mới.

## Sau khi có workbook

Gợi ý các bước tiếp theo cho người dùng nếu phù hợp:
- Tích hợp thẳng vào DeepEval: mỗi dòng ở `TC_FirstTurn`/`TC_MultiTurn` map
  1-1 sang một `LLMTestCase`/`ConversationalTestCase` với metric tương ứng
  ở cột `deepeval_metric`.
- Với `TC_MultiTurn`, checkpoint theo node chỉ verify được nếu hệ thống có
  cách trace/log lại node đã đi qua trong một lần chạy — nếu chưa có, đây
  là việc cần làm trước (thêm logging/tracing) trước khi chạy được test.