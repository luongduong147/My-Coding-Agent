#!/usr/bin/env python3
"""
build_test_workbook.py — sinh workbook chiến lược test cho hệ thống AI/agent
theo khung 4-luồng (Tuyến tính / First-turn / Multi-turn / Integration).

Usage:
    python build_test_workbook.py --init-sample data.json   # tạo file mẫu để sửa
    python build_test_workbook.py --data data.json --output out.xlsx

Xem SKILL.md mục "Schema dữ liệu đầu vào" để biết đầy đủ các field hỗ trợ.
Field nào không có trong data.json sẽ được để trống trong workbook (không lỗi).
"""
import argparse
import json
import sys

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

FONT_NAME = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(name=FONT_NAME, bold=True, color="FFFFFF", size=10)
TITLE_FONT = Font(name=FONT_NAME, bold=True, size=14, color="1F4E78")
SUBTITLE_FONT = Font(name=FONT_NAME, italic=True, size=10, color="595959")
EXAMPLE_FILL = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="B7B7B7")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
WRAP_CENTER = Alignment(wrap_text=True, vertical="center", horizontal="center")

FLOW_OPTIONS = '"Tuyến tính,First-turn bất định,Multi-turn bất định,Integration"'
PRIORITY_OPTIONS = '"P0,P1,P2,P3"'
STATUS_OPTIONS = '"Draft,Active,Deprecated"'
ASSERT_TYPE_OPTIONS = '"equality,exception,type,structural"'
EDGE_TECH_OPTIONS = ('"input rỗng,input cực dài,input mơ hồ,input đa ngôn ngữ,'
                      'input chứa injection,input ngoài phạm vi,happy path"')
DEEPEVAL_METRIC_OPTIONS = ('"GEval,AnswerRelevancyMetric,HallucinationMetric,'
                            'TurnRelevancyMetric,ConversationalGEval,Custom BaseMetric"')
PASS_FAIL_OPTIONS = '"Đạt,Không đạt"'


def style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = WRAP_CENTER
        cell.border = BORDER
    ws.row_dimensions[row].height = 34


def set_widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def write_rows(ws, rows, keys, start_row, ncols, example_flag_key=None):
    """Write list-of-dict rows starting at start_row, columns per `keys` order."""
    r = start_row
    for row in rows:
        is_example = bool(row.get(example_flag_key)) if example_flag_key else False
        for c, k in enumerate(keys, start=1):
            val = row.get(k, "")
            cell = ws.cell(row=r, column=c, value=val)
            cell.alignment = WRAP
            cell.border = BORDER
            if is_example:
                cell.fill = EXAMPLE_FILL
                cell.font = Font(name=FONT_NAME, italic=True, size=10, color="808080")
        ws.row_dimensions[r].height = 40
        r += 1
    return r


def blank_rows(ws, start_row, end_row, ncols):
    for r in range(start_row, end_row + 1):
        for c in range(1, ncols + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = BORDER
            cell.alignment = WRAP


def build(data: dict, output_path: str):
    wb = openpyxl.Workbook()

    # ================= SHEET 0: Huong_dan =================
    ws0 = wb.active
    ws0.title = "Huong_dan"
    ws0.sheet_view.showGridLines = False
    set_widths(ws0, [4, 100])
    project = data.get("project_name", "(chưa đặt tên dự án)")
    ws0["B2"] = f"CHIẾN LƯỢC TEST — {project}"
    ws0["B2"].font = TITLE_FONT
    ws0["B3"] = ("Phân loại theo 4 luồng: Tuyến tính (deterministic) / First-turn bất định / "
                 "Multi-turn bất định (theo graph) / Integration (DB-MCP-LLM thật). "
                 "Mỗi loại có cách viết test case và tiêu chí pass/fail khác nhau — "
                 "xem chi tiết từng sheet.")
    ws0["B3"].font = SUBTITLE_FONT
    ws0["B3"].alignment = WRAP
    guide = [
        ("1. Use_Case_Catalog", "Danh mục use case theo góc nhìn NGƯỜI DÙNG (không phải góc nhìn code). "
         "Mỗi use case gán đúng 1 loại luồng chính; nếu pha trộn, tách thành use case con."),
        ("2. TC_TuyenTinh", "Test case cho phần deterministic — assert giá trị chính xác, không dùng LLM-judge. "
         "Sinh theo equivalence partitioning + boundary value + error guessing."),
        ("3. TC_FirstTurn", "Test case 1-lượt bất định — đánh giá bằng invariant/rubric (GEval), "
         "20-30 test/use case, phủ đều các kỹ thuật edge case."),
        ("4. TC_MultiTurn", "Test case hội thoại nhiều lượt qua graph — test theo CHECKPOINT từng node, "
         "chạy N=10-15 lần/case, đo pass rate theo checkpoint và toàn hội thoại. ~20 test là đủ."),
        ("5. TC_Integration", "Test case cần DB/MCP/LLM thật — mỗi case định nghĩa expected tool, "
         "expected tham số truy vấn, expected effect lên DB (bảng/row/điều kiện WHERE cụ thể)."),
        ("6. Test_Run_Results", "Ghi kết quả mỗi lần chạy: N lần, số Pass, % Pass tự tính, so ngưỡng tự động."),
    ]
    r = 5
    for title, desc in guide:
        ws0.cell(row=r, column=2, value=title).font = Font(name=FONT_NAME, bold=True, size=11)
        r += 1
        c = ws0.cell(row=r, column=2, value=desc)
        c.font = Font(name=FONT_NAME, size=10)
        c.alignment = WRAP
        ws0.row_dimensions[r].height = 34
        r += 2
    ws0.cell(row=r, column=2, value="QUY ƯỚC MÀU").font = Font(name=FONT_NAME, bold=True, size=11)
    r += 1
    c = ws0.cell(row=r, column=2, value="Ô nền vàng = dòng ví dụ mẫu (giữ lại để tham khảo format). "
                 "Ô nền trắng = dữ liệu thật do bạn/agent điền vào.")
    c.font = Font(name=FONT_NAME, size=10)
    c.alignment = WRAP
    ws0.row_dimensions[r].height = 30

    # ================= SHEET 1: Use_Case_Catalog =================
    ws1 = wb.create_sheet("Use_Case_Catalog")
    keys1 = ["id", "name", "description", "main_node", "flow_type", "priority",
              "expected_test_count", "test_file"]
    headers1 = ["Mã use case", "Tên use case (góc nhìn người dùng)", "Mô tả ngắn",
                "Node/tool xử lý chính", "Loại luồng", "Ưu tiên",
                "Số test case dự kiến", "File test tương ứng"]
    ws1.append(headers1)
    style_header(ws1, 1, len(headers1))
    set_widths(ws1, [10, 28, 40, 30, 20, 10, 14, 34])
    ws1.freeze_panes = "A2"
    dv = DataValidation(type="list", formula1=FLOW_OPTIONS, allow_blank=True)
    ws1.add_data_validation(dv); dv.add("E2:E300")
    dvp = DataValidation(type="list", formula1=PRIORITY_OPTIONS, allow_blank=True)
    ws1.add_data_validation(dvp); dvp.add("F2:F300")
    next_row = write_rows(ws1, data.get("use_cases", []), keys1, 2, len(headers1), "is_example")
    blank_rows(ws1, next_row, max(next_row + 30, 40), len(headers1))

    # ================= SHEET 2: TC_TuyenTinh =================
    ws2 = wb.create_sheet("TC_TuyenTinh")
    keys2 = ["id", "use_case", "function", "input", "expected_output",
              "assert_type", "test_file", "priority"]
    headers2 = ["Mã TC", "Use case liên kết", "Hàm/module test (tên thật)",
                "Input cụ thể", "Expected output cụ thể", "Loại assert",
                "File test dự kiến", "Ưu tiên"]
    ws2.append(headers2)
    style_header(ws2, 1, len(headers2))
    set_widths(ws2, [12, 14, 26, 32, 32, 14, 30, 10])
    ws2.freeze_panes = "A2"
    dvu = DataValidation(type="list", formula1="=Use_Case_Catalog!$A$2:$A$300", allow_blank=True)
    ws2.add_data_validation(dvu); dvu.add("B2:B500")
    dva = DataValidation(type="list", formula1=ASSERT_TYPE_OPTIONS, allow_blank=True)
    ws2.add_data_validation(dva); dva.add("F2:F500")
    dvp2 = DataValidation(type="list", formula1=PRIORITY_OPTIONS, allow_blank=True)
    ws2.add_data_validation(dvp2); dvp2.add("H2:H500")
    next_row = write_rows(ws2, data.get("tc_tuyen_tinh", []), keys2, 2, len(headers2), "is_example")
    blank_rows(ws2, next_row, max(next_row + 40, 50), len(headers2))

    # ================= SHEET 3: TC_FirstTurn =================
    ws3 = wb.create_sheet("TC_FirstTurn")
    keys3 = ["id", "use_case", "input", "edge_technique", "invariant",
              "deepeval_metric", "threshold", "priority"]
    headers3 = ["Mã TC", "Use case liên kết", "Input mẫu (1 lượt)",
                "Kỹ thuật edge case", "Invariant/tiêu chí kỳ vọng",
                "Metric DeepEval dự kiến", "Threshold", "Ưu tiên"]
    ws3.append(headers3)
    style_header(ws3, 1, len(headers3))
    set_widths(ws3, [12, 14, 32, 20, 38, 24, 10, 10])
    ws3.freeze_panes = "A2"
    dvu3 = DataValidation(type="list", formula1="=Use_Case_Catalog!$A$2:$A$300", allow_blank=True)
    ws3.add_data_validation(dvu3); dvu3.add("B2:B500")
    dve3 = DataValidation(type="list", formula1=EDGE_TECH_OPTIONS, allow_blank=True)
    ws3.add_data_validation(dve3); dve3.add("D2:D500")
    dvm3 = DataValidation(type="list", formula1=DEEPEVAL_METRIC_OPTIONS, allow_blank=True)
    ws3.add_data_validation(dvm3); dvm3.add("F2:F500")
    dvp3 = DataValidation(type="list", formula1=PRIORITY_OPTIONS, allow_blank=True)
    ws3.add_data_validation(dvp3); dvp3.add("H2:H500")
    next_row = write_rows(ws3, data.get("tc_first_turn", []), keys3, 2, len(headers3), "is_example")
    blank_rows(ws3, next_row, max(next_row + 40, 50), len(headers3))

    # ================= SHEET 4: TC_MultiTurn =================
    ws4 = wb.create_sheet("TC_MultiTurn")
    keys4 = ["id", "use_case", "scenario", "checkpoint_sequence", "invariant_per_checkpoint",
              "n_sample", "pass_rate_threshold", "deepeval_metric", "priority"]
    headers4 = ["Mã TC", "Use case liên kết", "Kịch bản hội thoại (scenario)",
                "Chuỗi checkpoint kỳ vọng (tên node thật)",
                "Invariant tại từng checkpoint", "N_sample",
                "Ngưỡng pass rate", "Metric DeepEval", "Ưu tiên"]
    ws4.append(headers4)
    style_header(ws4, 1, len(headers4))
    set_widths(ws4, [12, 14, 32, 38, 38, 10, 14, 22, 10])
    ws4.freeze_panes = "A2"
    dvu4 = DataValidation(type="list", formula1="=Use_Case_Catalog!$A$2:$A$300", allow_blank=True)
    ws4.add_data_validation(dvu4); dvu4.add("B2:B500")
    dvp4 = DataValidation(type="list", formula1=PRIORITY_OPTIONS, allow_blank=True)
    ws4.add_data_validation(dvp4); dvp4.add("I2:I500")
    next_row = write_rows(ws4, data.get("tc_multi_turn", []), keys4, 2, len(headers4), "is_example")
    blank_rows(ws4, next_row, max(next_row + 30, 40), len(headers4))

    # ================= SHEET 5: TC_Integration =================
    ws5 = wb.create_sheet("TC_Integration")
    keys5 = ["id", "use_case", "scenario", "expected_tool", "expected_query_params",
              "expected_db_effect", "assert_method", "priority"]
    headers5 = ["Mã TC", "Use case liên kết", "Input/kịch bản thật",
                "Expected tool được gọi", "Expected tham số truy vấn",
                "Expected effect lên DB", "Cách assert (SQL/field)", "Ưu tiên"]
    ws5.append(headers5)
    style_header(ws5, 1, len(headers5))
    set_widths(ws5, [12, 14, 32, 24, 30, 32, 34, 10])
    ws5.freeze_panes = "A2"
    dvu5 = DataValidation(type="list", formula1="=Use_Case_Catalog!$A$2:$A$300", allow_blank=True)
    ws5.add_data_validation(dvu5); dvu5.add("B2:B500")
    dvp5 = DataValidation(type="list", formula1=PRIORITY_OPTIONS, allow_blank=True)
    ws5.add_data_validation(dvp5); dvp5.add("H2:H500")
    next_row = write_rows(ws5, data.get("tc_integration", []), keys5, 2, len(headers5), "is_example")
    blank_rows(ws5, next_row, max(next_row + 30, 40), len(headers5))

    # ================= SHEET 6: Test_Run_Results =================
    ws6 = wb.create_sheet("Test_Run_Results")
    headers6 = ["Mã TC", "Sheet nguồn", "Ngày chạy", "Phiên bản model/prompt",
                "Số lần chạy (N)", "Số lần Pass", "Tỷ lệ Pass (%)",
                "Ngưỡng yêu cầu", "Đạt / Không đạt", "Ghi chú lỗi cụ thể"]
    ws6.append(headers6)
    style_header(ws6, 1, len(headers6))
    set_widths(ws6, [12, 16, 12, 20, 12, 12, 12, 14, 14, 34])
    ws6.freeze_panes = "A2"
    dvpf = DataValidation(type="list", formula1=PASS_FAIL_OPTIONS, allow_blank=True)
    ws6.add_data_validation(dvpf); dvpf.add("I2:I400")
    for rr in range(2, 61):
        ws6.cell(row=rr, column=7, value=f'=IFERROR(F{rr}/E{rr},"")').number_format = "0.0%"
        for c in range(1, len(headers6) + 1):
            cell = ws6.cell(row=rr, column=c)
            cell.border = BORDER
            cell.alignment = WRAP
    ws6["I1"].comment = Comment(
        "Đạt/Không đạt: điền tay hoặc so sánh thủ công cột G với cột H "
        "(ngưỡng lấy từ sheet TC tương ứng theo 'Sheet nguồn').", "ai-agent-test-strategy")

    wb.save(output_path)
    return output_path


SAMPLE_DATA = {
    "project_name": "Tên hệ thống của bạn",
    "use_cases": [
        {"id": "UC01", "name": "Ví dụ: Dán tài liệu yêu cầu, hỏi phân tích",
         "description": "User dán BRD/URD dài, hệ thống phân tích và tóm tắt.",
         "main_node": "orchestrator -> doc_analyst", "flow_type": "First-turn bất định",
         "priority": "P0", "expected_test_count": 25, "test_file": "tests/llm_eval/test_doc_analysis.py",
         "is_example": True},
    ],
    "tc_tuyen_tinh": [
        {"id": "TC-L-001", "use_case": "UC01", "function": "mem_id() - memory/store.py:80",
         "input": 'mem_id("prd_section", "PRD-123", "## 1.1")',
         "expected_output": "cùng input -> cùng id, bắt đầu bằng 'prd_section_'",
         "assert_type": "equality", "test_file": "tests/unit/test_mem_id.py",
         "priority": "P0", "is_example": True},
    ],
    "tc_first_turn": [
        {"id": "TC-F-001", "use_case": "UC01", "input": "BRD rỗng, chỉ có tiêu đề",
         "edge_technique": "input rỗng",
         "invariant": "Hệ thống phải hỏi lại thay vì tự bịa nội dung phân tích",
         "deepeval_metric": "GEval", "threshold": 0.7, "priority": "P0", "is_example": True},
    ],
    "tc_multi_turn": [
        {"id": "TC-M-001", "use_case": "UC01",
         "scenario": "User dán BRD có yêu cầu SSO nằm giữa văn bản, sau đó hỏi đối chiếu "
                     "tính năng nội bộ với 5 ứng viên trùng tên.",
         "checkpoint_sequence": "orchestrator -> kg.search -> kg.clarify -> [interrupt] -> "
                                  "kg.detail -> prd.ground -> prd.build_all",
         "invariant_per_checkpoint": "kg.clarify: đúng 5 ứng viên, đúng 1 khuyến nghị; "
                                       "prd.build_all: PRD chứa yêu cầu SSO",
         "n_sample": 12, "pass_rate_threshold": "90%",
         "deepeval_metric": "ConversationalGEval", "priority": "P0", "is_example": True},
    ],
    "tc_integration": [
        {"id": "TC-I-001", "use_case": "UC01",
         "scenario": "Gửi lại đúng prd_id + prompt giống hệt lần trước",
         "expected_tool": "(không tool nào - lấy từ checkpoint)",
         "expected_query_params": "thread_id không đổi",
         "expected_db_effect": "pas_ai_trace: không có thêm row span_type='llm' cho turn mới",
         "assert_method": "SELECT count(*) FROM pas_ai_trace WHERE turn_id=$1 AND span_type='llm'",
         "priority": "P1", "is_example": True},
    ],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", help="Đường dẫn file JSON dữ liệu test case")
    ap.add_argument("--output", default="test_strategy_workbook.xlsx", help="Đường dẫn file xlsx xuất ra")
    ap.add_argument("--init-sample", metavar="PATH", help="Ghi file JSON mẫu ra PATH rồi thoát")
    args = ap.parse_args()

    if args.init_sample:
        with open(args.init_sample, "w", encoding="utf-8") as f:
            json.dump(SAMPLE_DATA, f, ensure_ascii=False, indent=2)
        print(f"Đã ghi file mẫu: {args.init_sample}")
        return

    if not args.data:
        print("Cần --data <file.json> (hoặc dùng --init-sample để tạo file mẫu trước)", file=sys.stderr)
        sys.exit(1)

    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)

    out = build(data, args.output)
    print(f"Đã tạo workbook: {out}")


if __name__ == "__main__":
    main()