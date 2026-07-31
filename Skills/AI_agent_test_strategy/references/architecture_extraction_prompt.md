# Prompt trích xuất kiến trúc thật — dùng trước khi sinh test case

Test case cho hệ thống AI chỉ có giá trị khi dùng ĐÚNG tên hàm/node/bảng
thật trong code. Đoán tên sẽ tạo ra test case "trông hợp lý" nhưng vô dụng
khi đem chạy thật. Nếu Claude (hoặc người dùng) không có quyền đọc code trực
tiếp, dùng prompt dưới đây để nhờ một coding agent khác (có quyền đọc
codebase) trích xuất thông tin trước.

Điền các chỗ `{{...}}` trước khi gửi.

```
Bạn đang có quyền truy cập vào codebase của hệ thống "{{TÊN_HỆ_THỐNG}}" —
{{MÔ_TẢ_NGẮN_KIẾN_TRÚC, ví dụ: "một hệ điều phối đa tác tử dùng LangGraph,
có RAG/knowledge graph, memory nhiều tầng"}}.

Tôi cần viết test case cho hệ thống này theo 4 loại luồng: Tuyến tính
(deterministic), First-turn bất định, Multi-turn bất định (theo graph),
Integration (cần DB/MCP/LLM thật). Để viết được chính xác, hãy đọc codebase
và trả lời đầy đủ các mục sau, kèm đường dẫn file + số dòng + trích đoạn
code liên quan. Không suy đoán — nếu không tìm thấy, ghi rõ "không có".

1. ĐIỂM VÀO HỆ THỐNG
- Hàm/entrypoint chính để gọi hệ thống (file, tên hàm, sync/async)
- Schema input đầy đủ (dict keys, kiểu dữ liệu)
- Cách truyền định danh phiên/hội thoại (thread_id/session_id...)

2. SCHEMA OUTPUT
- Đường dẫn field lấy được câu trả lời cuối cùng
- Có phân biệt được các loại sự kiện trong output không (token trả lời,
  thông báo bước, sự kiện UI...)? Cấu trúc từng loại là gì?

3. TÊN NODE/TOOL/GRAPH CHÍNH XÁC
- Liệt kê tất cả StateGraph trong hệ thống (parent graph + subgraph),
  file định nghĩa, danh sách node của từng graph
- Liệt kê tất cả tool mà orchestrator/agent có thể gọi (tên hàm/tool
  decorator thật)
- Với mỗi node có route function (rẽ nhánh có điều kiện), liệt kê điều
  kiện rẽ nhánh chính xác (ví dụ: "route trả 'clarify' khi
  len(candidates) > 1")

4. MEMORY / CONTENT-STORE / CACHE
- Bảng/collection nào lưu dữ liệu tái sử dụng được (content-store,
  cache)? Schema cột chính là gì?
- Hàm sinh ID tất định (nếu có) — file, tên hàm, công thức
- Cách truy vấn để đếm số row theo session/loại dữ liệu (câu SQL/query
  mẫu dùng được trong test)

5. ĐẾM SỐ LẦN GỌI LLM / TRACE
- Có bảng/cơ chế trace lưu lại mỗi lần gọi LLM không? Schema là gì?
- Cách truy vấn để đếm số lần gọi LLM theo phiên/lượt (dùng cho test
  "0-LLM-on-cache")
- Có cách mock/patch LLM call trong test để đếm mà không tốn phí thật
  không?

6. TEMPLATE/CẤU HÌNH SINH NỘI DUNG (nếu có)
- File định nghĩa cấu trúc output mong muốn (ví dụ template PRD, template
  report), format thật của metadata phụ thuộc/thứ tự (dependency, wave,
  priority...)

7. CONFIG LLM / PROVIDER
- Provider LLM đang dùng (để chọn judge model tương thích khi test)
- Biến môi trường cần set để gọi được LLM trong môi trường test
- Giới hạn rate/cost cần lưu ý khi chạy nhiều lần (N lần/test case)

8. DỮ LIỆU TEST CÓ SẴN
- File input mẫu đã có sẵn trước đây (đường dẫn, định dạng)
- Fixture/mock nào đã có cho nguồn dữ liệu ngoài (MCP, API bên thứ 3)

9. MÔI TRƯỜNG TEST HIỆN CÓ
- Project đã có pytest/test framework nào chưa? Cấu hình hiện tại
  (pytest.ini, pyproject.toml phần liên quan)
- Có CI đang chạy test không? File cấu hình ở đâu?

Trả lời từng mục theo đúng số thứ tự, kèm code/đường dẫn thật. Nếu mục nào
không áp dụng, ghi rõ "không có" thay vì suy đoán.
```

## Sau khi có câu trả lời

Dùng thông tin trả về để điền vào file dữ liệu JSON theo schema ở
`SKILL.md` (mục "Schema dữ liệu đầu vào cho script"), rồi chạy
`scripts/build_test_workbook.py` để sinh workbook thật.