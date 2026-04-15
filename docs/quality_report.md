# Quality report — Lab Day 10 (nhóm)

**run_id:** `s3-before`, `s3-inject-strong`, `s3-after-fix-2`  
**Ngày:** `2026-04-15`

---

## 1. Tóm tắt số liệu

| Chỉ số | Trước | Sau | Ghi chú |
|--------|-------|-----|---------|
| raw_records | 10 | 10 | Inject ở giữa vẫn 10 |
| cleaned_records | 6 | 6 | Inject giảm còn 4 rồi phục hồi về 6 |
| quarantine_records | 4 | 4 | Inject mạnh giảm còn 2 (do nhiều record stale được giữ để gây nhiễu) |
| Expectation halt? | Không | Không | `s3-before` / `s3-after-fix-2` đều không halt |

---

## 2. Before / after retrieval (bắt buộc)

> Đính kèm hoặc dẫn link tới `artifacts/eval/before_after_eval.csv` (hoặc 2 file before/after).

**Câu hỏi then chốt:** refund window (`q_refund_window`)  
**Trước:** (copy dòng CSV hoặc paste top-k)  
`s3_before.csv`: top1=`policy_refund_v4`; preview: "Yêu cầu được gửi trong vòng 7 ngày làm việc..."; `contains_expected=yes`, `hits_forbidden=no`.
**Sau:**  
`s3_after_inject_strong.csv`: top1=`policy_refund_v4`, preview lệch sang "14 ngày làm việc"; `contains_expected=no`, `hits_forbidden=yes`.  
`s3_after_fix_2.csv`: quay lại preview đúng "7 ngày làm việc", `contains_expected=yes`, `hits_forbidden=no`.

**Merit (khuyến nghị):** versioning HR — `q_leave_version` (`contains_expected`, `hits_forbidden`, cột `top1_doc_expected`)

**Trước:**  
`s3_before.csv`: `contains_expected=yes`, `hits_forbidden=no`, `top1_doc_expected=yes` (top1=`hr_leave_policy`).
**Sau:**  
`s3_after_inject_strong.csv`: `contains_expected=no`, `hits_forbidden=no`, `top1_doc_expected=no` (top1 lệch sang `policy_refund_v4`).  
`s3_after_fix_2.csv`: phục hồi `contains_expected=yes`, `top1_doc_expected=yes`.

**Tổng hợp định lượng (4 câu hỏi):**
- `s3_before.csv`: `contains_expected = 4/4`, `top1_doc_expected = 1/4`.
- `s3_after_inject_strong.csv`: `contains_expected = 2/4`, `top1_doc_expected = 0/4`.
- `s3_after_fix_2.csv`: `contains_expected = 4/4`, `top1_doc_expected = 1/4`.
- Nhận xét: đã chứng minh rõ retrieval tệ hơn sau inject và phục hồi sau fix.

---

## 3. Freshness & monitor

> Kết quả `freshness_check` (PASS/WARN/FAIL) và giải thích SLA bạn chọn.

- SLA cấu hình: `FRESHNESS_SLA_HOURS=24`.
- `s3-before`: `FAIL` (`latest_exported_at=2026-04-10T08:00:00`, age ~115h > 24h).
- `s3-inject-strong`: `PASS` nhưng `age_hours` âm do dữ liệu inject có `exported_at=2026-04-15T09:00:00` (lệch so với thời điểm run UTC).
- `s3-after-fix-2`: `FAIL` trở lại vì quay về bộ dữ liệu cũ (`2026-04-10T08:00:00`).

---

## 4. Corruption inject (Sprint 3)

> Mô tả cố ý làm hỏng dữ liệu kiểu gì (duplicate / stale / sai format) và cách phát hiện.

- Kịch bản inject: chạy `etl_pipeline.py run --run-id s3-inject-strong --raw data/raw/policy_export_dirty_s3_strong.csv --no-refund-fix --skip-validate`.
- Dữ liệu inject mạnh tập trung vào refund stale (`14 ngày`), đồng thời giữ thêm một số lỗi `unknown_doc_id` và HR stale để tăng nhiễu index.
- Dấu hiệu phát hiện:
  - Log pipeline: `cleaned_records=4`, `quarantine_records=2`, `expectation[refund_no_stale_14d_window] FAIL (halt) :: violations=2`, nhưng vẫn embed do `--skip-validate`.
  - Eval retrieval: `contains_expected` giảm `4/4 -> 2/4`, `hits_forbidden` tăng `0/4 -> 1/4`, riêng `q_refund_window` đổi từ `yes/no` thành `no/yes`.

---

## 5. Hạn chế & việc chưa làm
- Chưa có dashboard hóa metric before/inject/fix; hiện theo dõi qua log + CSV thủ công.
