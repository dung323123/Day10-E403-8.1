# Kiến trúc pipeline — Lab Day 10

**Nhóm:** _______________  
**Cập nhật:** 2026-04-15

---

## 1. Sơ đồ luồng (bắt buộc có 1 diagram: Mermaid / ASCII)

```mermaid
flowchart LR
    A[data/raw/*.csv] --> B[Ingest: load_raw_csv]
    B --> C[Transform: clean_rows]
    C --> D[artifacts/cleaned/cleaned_<run_id>.csv]
    C --> E[artifacts/quarantine/quarantine_<run_id>.csv]
    D --> F[Quality: run_expectations]
    F -->|halt fail & no --skip-validate| X[PIPELINE_HALT]
    F -->|pass or skip-validate| G[Embed: Chroma upsert/prune]
    G --> H[chroma_db / collection day10_kb]
    G --> I[manifest_<run_id>.json]
    I --> J[freshness_check (SLA hours)]
    H --> K[Serving retrieval: eval_retrieval.py / Day 09 agent]
```

> Vẽ thêm: điểm đo **freshness**, chỗ ghi **run_id**, và file **quarantine**.

---

## 2. Ranh giới trách nhiệm

| Thành phần | Input | Output | Owner nhóm |
|------------|-------|--------|--------------|
| Ingest | `data/raw/policy_export_dirty.csv` hoặc `--raw <path>` | `rows` trong bộ nhớ + log `raw_records`, `run_id` | Ingestion / Raw Owner |
| Transform | Raw rows | `artifacts/cleaned/cleaned_<run_id>.csv`, `artifacts/quarantine/quarantine_<run_id>.csv` | Cleaning & Quality Owner |
| Quality | Cleaned rows | Expectation results (`OK/FAIL`, `warn/halt`) và quyết định dừng/chạy tiếp | Cleaning & Quality Owner |
| Embed | Cleaned CSV + embedding provider/model từ `.env` | Chroma collection (`day10_kb`), log `embed_upsert`, `embed_prune_removed` | Embed & Idempotency Owner |
| Monitor | `manifest_<run_id>.json` | `freshness_check=PASS/WARN/FAIL`, thông tin SLA trong log/runbook | Monitoring / Docs Owner |

---

## 3. Idempotency & rerun

> Mô tả: upsert theo `chunk_id` hay strategy khác? Rerun 2 lần có duplicate vector không?

- Pipeline tạo `chunk_id` ổn định từ `(doc_id, chunk_text, seq)` sau clean.
- Embed dùng `col.upsert(ids=ids, documents=..., metadatas=...)`, nên rerun cùng dữ liệu sẽ ghi đè theo `chunk_id`, không nhân bản vector.
- Trước khi upsert, pipeline lấy danh sách `prev_ids` từ collection và `delete` các id không còn trong cleaned snapshot hiện tại (`embed_prune_removed`), tránh stale chunks lưu lại.
- Kết luận: rerun nhiều lần với cùng input là idempotent ở mức index snapshot.

---

## 4. Liên hệ Day 09

> Pipeline này cung cấp / làm mới corpus cho retrieval trong `day09/lab` như thế nào? (cùng `data/docs/` hay export riêng?)

- Day 10 không embed trực tiếp từ `data/docs/*.txt`; pipeline đi qua lớp export CSV (`data/raw/...`) để mô phỏng ingest từ DB/API thực tế.
- Sau khi clean/validate, dữ liệu được publish vào Chroma (`CHROMA_DB_PATH`, `CHROMA_COLLECTION=day10_kb`).
- Các script retrieval (`eval_retrieval.py`, `grading_run.py`) và agent Day 09 có thể đọc cùng collection này để trả lời câu hỏi, nên Day 10 là lớp “data reliability gate” trước serving.
- Nhóm tách collection `day10_kb` để không làm bẩn index thử nghiệm khác.

---

## 5. Rủi ro đã biết

- Freshness có thể PASS giả nếu `exported_at` nằm trong tương lai (age âm); hiện mới ghi nhận trong report, chưa có expectation chặn.
- Nếu chạy OpenAI embedding trong môi trường mất mạng, pipeline sẽ fail ở bước embed dù clean/validate đã pass.
- Kịch bản inject mạnh có thể làm retrieval lệch domain (top-1 drift) nhưng vẫn qua một số expectation warn; cần theo dõi thêm metric retrieval ngoài expectation.