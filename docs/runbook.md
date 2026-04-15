# Runbook — Lab Day 10 (incident tối giản)

---

## Symptom

- Agent/retrieval trả lời sai policy refund: top-1 chứa nội dung `14 ngày` thay vì `7 ngày`.
- Top-1 drift sang sai domain (ví dụ câu HR/lockout nhưng top-1 ra `policy_refund_v4`).
- Dashboard/monitor báo freshness `FAIL` do snapshot cũ hơn SLA.

---

## Detection

- Pipeline expectation:
  - `expectation[refund_no_stale_14d_window] FAIL (halt)` là tín hiệu stale refund nghiêm trọng.
  - `expectation[...](halt)` fail => không publish (trừ khi chạy `--skip-validate` cho demo inject).
- Retrieval eval:
  - Theo dõi `contains_expected`, `hits_forbidden`, `top1_doc_expected`.
  - Case điển hình: `q_refund_window` chuyển `yes/no` -> `no/yes`.
- Freshness monitor:
  - `python etl_pipeline.py freshness --manifest <file>`
  - `FAIL {"reason":"freshness_sla_exceeded"}` khi tuổi dữ liệu > SLA.

---

## Diagnosis

| Bước | Việc làm | Kết quả mong đợi |
|------|----------|------------------|
| 1 | Kiểm tra manifest gần nhất trong `artifacts/manifests/*.json` và chạy freshness check | Xác định trạng thái `PASS/WARN/FAIL`, `latest_exported_at`, `age_hours`, nguyên nhân |
| 2 | Mở file quarantine tương ứng run trong `artifacts/quarantine/*.csv` | Thấy `reason` chính: `duplicate_chunk_text`, `missing_effective_date`, `unknown_doc_id`, `stale_hr_policy_effective_date`, ... |
| 3 | Đọc log run trong `artifacts/logs/run_<run_id>.log` | Xác định expectation nào fail/halt, có dùng `--skip-validate` không, số `cleaned_records`/`quarantine_records` |
| 4 | Chạy `python eval_retrieval.py --out artifacts/eval/<scenario>.csv` | Đo chất lượng retrieval và so sánh before/inject/fix |
| 5 | So sánh 3 file eval (`s3_before`, `s3_after_inject_strong`, `s3_after_fix_2`) | Kết luận được mức suy giảm và phục hồi sau fix |

---

## Mitigation

- Trường hợp stale refund/quality fail:
  - Chạy lại pipeline chuẩn (không skip validate):  
    `python etl_pipeline.py run --run-id <new-id>`
  - Mục tiêu: expectation halt pass, embed snapshot sạch.
- Trường hợp index đã bị inject xấu:
  - Rebuild bằng run sạch mới (`s3-after-fix-2` tương đương).
  - Verify lại bằng eval (`contains_expected` phục hồi, `hits_forbidden` giảm).
- Trường hợp freshness FAIL:
  - Yêu cầu nguồn ingest mới hơn (refresh export).
  - Nếu là dataset demo lịch sử, ghi chú runbook/report và cân nhắc điều chỉnh SLA phù hợp bối cảnh.
- Truyền thông vận hành:
  - Tạm gắn nhãn “data stale”/“degraded retrieval” cho agent khi monitor báo FAIL.

---

## Prevention

- Chuẩn hóa ownership:
  - Ingestion Owner chịu trách nhiệm tuổi dữ liệu (`exported_at`).
  - Quality Owner chịu trách nhiệm expectation + quarantine triage.
- Guardrail đề xuất:
  - Thêm expectation chặn `exported_at > now` để tránh PASS giả (age âm).
  - Alert khi `hits_forbidden > 0` cho câu then chốt (`q_refund_window`).
  - Alert khi `contains_expected` giảm dưới ngưỡng baseline.
- Chuẩn hóa quy trình run:
  - Không tái sử dụng cùng `run_id` để tránh log append khó truy vết.
  - Luôn lưu bộ evidence 3 pha: before / inject / after-fix.
