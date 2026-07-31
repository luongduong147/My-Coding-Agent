# Phân loại 4 luồng — kim chỉ nam trước khi viết bất kỳ test case nào

Trước khi viết một dòng test case nào, mỗi hành vi của hệ thống phải được gán
đúng 1 trong 4 loại luồng dưới đây. Sai chỗ này thì toàn bộ chiến lược test
phía sau sẽ sai — ví dụ dùng LLM-judge để chấm một hàm tất định sẽ che giấu
bug thật dưới lớp nhiễu thống kê; ngược lại dùng assert chính xác cho nội
dung LLM sinh ra sẽ luôn fail dù hệ thống hoạt động đúng.

## Câu hỏi quyết định (decision heuristic)

Với mỗi hành vi/chức năng, hỏi tuần tự:

1. **Chạy cùng input 2 lần, có luôn ra đúng 1 kết quả không (không gọi LLM,
   không phụ thuộc dữ liệu bên ngoài thay đổi)?**
   → Có: **Tuyến tính (Deterministic)**
   → Không: đi tiếp câu 2

2. **Có cần dữ liệu/tool/DB/MCP thật để verify (ví dụ: phải kiểm tra đúng
   row trong DB, đúng tool được gọi, đúng kết quả từ knowledge graph thật)?**
   → Có: **Integration**
   → Không (mock được toàn bộ): đi tiếp câu 3

3. **Đơn vị đánh giá là một lượt hỏi-đáp hay cả một chuỗi hội thoại đi qua
   nhiều node/graph?**
   → 1 lượt: **First-turn bất định**
   → Nhiều lượt, đi qua graph: **Multi-turn bất định**

## 1. Tuyến tính (Deterministic)

**Đặc điểm:** không gọi LLM, không gọi DB/MCP thật, đầu vào → đầu ra là một
hàm toán học thuần tuý (pure function) hoặc logic rẽ nhánh cố định.

**Ví dụ điển hình:** sinh ID tất định (content-hash), tính toán tier/wave
phụ thuộc dependency, parse front-matter/template, route function dựa theo
số lượng/điều kiện (if len(candidates) > 1 → "clarify"), validate schema,
tính ngân sách context theo công thức.

**Cách test:** software engineering bình thường —
- Equivalence partitioning: chia input thành các nhóm tương đương, test 1
  đại diện/nhóm
- Boundary value analysis: test đúng tại biên (budget, budget-1, budget+1)
- Error guessing: input rỗng, None, trùng lặp, thứ tự đảo ngược
- Assert bằng `==`, `assertRaises`, kiểm tra type — KHÔNG dùng LLM-judge

**Số lượng:** không giới hạn cứng — sinh đủ theo số nhánh/edge case thực tế
của từng hàm, thường 5-10 test/hàm là đủ phủ.

## 2. First-turn bất định

**Đặc điểm:** một lượt hỏi-đáp đơn, output do LLM sinh, có thể mock DB/MCP
(không cần thật), đơn vị đánh giá là 1 cặp input-output.

**Ví dụ điển hình:** orchestrator trả lời 1 câu hỏi, LLM tóm tắt 1 đoạn,
LLM phân loại ý định người dùng, LLM sinh 1 đoạn nội dung ngắn.

**Cách test:** invariant/rubric (GEval hoặc tương đương), KHÔNG so khớp
chuỗi chính xác. Mỗi test case cần nêu rõ:
- Kỹ thuật tạo edge case: input rỗng / cực dài / mơ hồ / đa ngôn ngữ /
  chứa chỉ dẫn injection / ngoài phạm vi hệ thống
- Invariant kỳ vọng (điều kiện phải luôn đúng, không quan tâm câu chữ)
- Threshold chấp nhận

**Số lượng khuyến nghị:** 20-30 test/use case để phủ đều các kỹ thuật edge
case, không chỉ test happy path.

## 3. Multi-turn bất định (theo graph)

**Đặc điểm:** hội thoại nhiều lượt, đi qua nhiều node/subgraph, có thể có
interrupt/resume, quyết định routing phụ thuộc cả LLM lẫn state tích luỹ
qua các turn.

**Cách test:** vì bản chất là graph, KHÔNG chỉ chấm output cuối cùng — phải
test theo **checkpoint từng node**:
- Liệt kê chuỗi node kỳ vọng đi qua (tên node thật từ code, không viết
  chung chung "một số bước")
- Với mỗi checkpoint, định nghĩa invariant riêng (ví dụ: tại node
  `kg.clarify`, phải có đúng 1 phương án được đánh dấu khuyến nghị)
- Chạy N lần (khuyến nghị 10-15 lần/test case) vì tính bất định, đo tỷ lệ
  pass tại từng checkpoint và tỷ lệ pass toàn hội thoại
- Ưu tiên phủ: đường đi chính (happy path đi hết graph), các nhánh rẽ tại
  route function, và trường hợp resume sau interrupt

**Số lượng khuyến nghị:** ~20 test case là đủ — vì mỗi test case đã tốn
N lần chạy (10-15x), tổng chi phí tương đương hàng trăm lần gọi LLM.

## 4. Integration (cần DB/MCP/LLM thật)

**Đặc điểm:** phải verify bằng dữ liệu thật — tool nào thực sự được gọi,
query thực sự gửi đi là gì, DB/knowledge graph thực sự bị tác động ra sao.

**Cách test:** mỗi test case PHẢI định nghĩa đủ 3 phần:
- **Expected tool** — tên chính xác tool được gọi (không phải mô tả chung
  chung)
- **Expected tham số truy vấn** — query/params cụ thể gửi đi
- **Expected effect lên DB** — bảng nào, số row, điều kiện WHERE cụ thể để
  assert bằng SQL thật

**Case bắt buộc phải có trong nhóm này** (áp dụng cho hầu hết hệ thống
agent có memory/cache):
- 0-LLM-on-cache: lặp lại đúng input → không phát sinh thêm LLM call
- Dedup: ingest cùng nội dung 2 lần → chỉ 1 row trong content-store
- Gate/route đúng theo dữ liệu thật (không phải dữ liệu mock)
- Lỗi hạ tầng: MCP/tool ngoài chết giữa chừng → hệ thống degrade đúng cách,
  không cache trạng thái lỗi vĩnh viễn

**Số lượng:** theo đúng số lượng tool/hiệu ứng DB thực tế của hệ thống —
không cần ép số lượng cố định, ưu tiên độ phủ trên các tool/side-effect
quan trọng.

---

## Khi một use case chứa nhiều loại luồng

Rất thường gặp: ví dụ "tìm kiếm trong knowledge graph" có phần **route**
(if len(candidates) > 1 → clarify) là **Tuyến tính**, nhưng **nội dung**
candidate lại do LLM/embedding sinh ra nên là **Integration** hoặc
**First-turn**. Trong trường hợp này, TÁCH use case mẹ thành các use case
con, mỗi cái thuộc đúng 1 loại luồng, thay vì cố nhét chung một test case
đo cả 2 thứ cùng lúc.