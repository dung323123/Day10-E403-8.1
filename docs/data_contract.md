# Data contract — Lab Day 10

> Bắt đầu từ `contracts/data_contract.yaml` — mở rộng và đồng bộ file này.

---

## 1. Nguồn dữ liệu (source map)

| Nguồn | Phương thức ingest | Failure mode chính | Metric / alert |
|-------|-------------------|-------------------|----------------|
| `data/docs/policy_refund_v4.txt` (`doc_id=policy_refund_v4`) | Export định kỳ ra `data/raw/policy_export_dirty.csv` rồi `etl_pipeline.py run` đọc bằng CSV loader | Bị lẫn bản cũ ghi cửa sổ hoàn tiền `14 ngày` (stale policy) | `expectation[refund_no_stale_14d_window]` (halt), `violations`; theo dõi thêm `quarantine_records` và log `PIPELINE_HALT` |
| `data/docs/hr_leave_policy.txt` (`doc_id=hr_leave_policy`) | Export CSV từ HR knowledge base, clean + normalize `effective_date` | Bản HR cũ (`effective_date < 2026-01-01`) hoặc còn nội dung “10 ngày phép năm” | `expectation[hr_leave_no_stale_10d_annual]` (halt), `violations`; quarantine reason `stale_hr_policy_effective_date` |
| `data/docs/sla_p1_2026.txt` (`doc_id=sla_p1_2026`) | Export CSV từ IT docs, parse ngày + dedupe text trước khi publish | `effective_date` sai format (`dd/mm/yyyy`) hoặc duplicate chunk làm nhiễu retrieval | `expectation[effective_date_iso_yyyy_mm_dd]` (halt), `non_iso_rows`; quarantine reason `invalid_effective_date_format`/`duplicate_chunk_text` |
| `data/docs/it_helpdesk_faq.txt` (`doc_id=it_helpdesk_faq`) | Export CSV từ Helpdesk FAQ, clean trường bắt buộc và upsert vào Chroma | `chunk_text` rỗng, `effective_date` thiếu hoặc `doc_id` ngoài allowlist | `expectation[min_one_row]`, `expectation[no_empty_doc_id]`; metric vận hành `raw_records`, `cleaned_records`, `quarantine_records` trong `artifacts/logs/run_*.log` |

---

## 2. Schema cleaned

| Cột | Kiểu | Bắt buộc | Ghi chú |
|-----|------|----------|---------|
| chunk_id | string | Có | ID ổn định sau clean; dùng làm khóa upsert vào Chroma để đảm bảo idempotent rerun |
| doc_id | string | Có | Khóa logic tài liệu; phải thuộc allowlist: `policy_refund_v4`, `sla_p1_2026`, `it_helpdesk_faq`, `hr_leave_policy` |
| chunk_text | string | Có | Nội dung chunk sau normalize; `min_length >= 8`, không rỗng; duplicate theo normalized text sẽ vào quarantine |
| effective_date | date (YYYY-MM-DD) | Có | Chuẩn hóa từ raw (`dd/mm/yyyy` -> ISO) trước khi publish; không parse được thì quarantine |
| exported_at | datetime (ISO8601) | Có | Bắt buộc hợp lệ ISO datetime để phục vụ freshness check và trace snapshot |

---

## 3. Quy tắc quarantine vs drop

Record lỗi **không drop thẳng** mà đi vào `artifacts/quarantine/quarantine_<run_id>.csv` kèm cột `reason`.

Các nhóm reason chính hiện tại:
- `unknown_doc_id`
- `missing_effective_date`
- `invalid_effective_date_format`
- `stale_hr_policy_effective_date`
- `missing_chunk_text`
- `duplicate_chunk_text`
- `invalid_exported_at`

Luồng xử lý:
- Quality Owner review file quarantine theo từng `run_id`.
- Nếu lỗi do mapping/sync tạm thời (ví dụ source gửi sai format ngày), record được sửa ở nguồn/raw rồi rerun pipeline.
- Nếu cần mở rộng danh mục tài liệu mới, phải update đồng bộ:
  1. `contracts/data_contract.yaml` (`canonical_sources`, `allowed_doc_ids`)
  2. `transform/cleaning_rules.py` (allowlist/rule liên quan)
  3. `docs/data_contract.md` (source map + schema/rule)
- Người approve merge lại dữ liệu vào luồng chính: **Cleaning & Quality Owner** (phối hợp Ingestion Owner).

---

## 4. Phiên bản & canonical

Canonical sources (source of truth):
- `data/docs/policy_refund_v4.txt` -> `doc_id=policy_refund_v4`
- `data/docs/sla_p1_2026.txt` -> `doc_id=sla_p1_2026`
- `data/docs/it_helpdesk_faq.txt` -> `doc_id=it_helpdesk_faq`
- `data/docs/hr_leave_policy.txt` -> `doc_id=hr_leave_policy`

Versioning rule đang áp dụng:
- Refund policy chuẩn là **v4**: không chấp nhận cửa sổ `14 ngày`; expectation `refund_no_stale_14d_window` sẽ halt nếu còn stale text.
- HR policy cutoff: `hr_leave_min_effective_date = 2026-01-01`; bản cũ trước mốc này đi vào quarantine.

Freshness contract:
- `measured_at = publish`
- `sla_hours = 24`
- Trạng thái freshness đọc từ manifest: `PASS/WARN/FAIL` (giải thích trong runbook).
