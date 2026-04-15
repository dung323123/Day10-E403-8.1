# Báo Cáo Cá Nhân — Lab Day 10: Data Pipeline & Observability

**Họ và tên:** Nguyễn Văn Quang  
**Vai trò:** Embed Owner + Monitoring / Docs Owner  
**Ngày nộp:** 15/04/2026
**Độ dài yêu cầu:** **400–650 từ** (ngắn hơn Day 09 vì rubric slide cá nhân ~10% — vẫn phải đủ bằng chứng)

---

> Viết **"tôi"**, đính kèm **run_id**, **tên file**, **đoạn log** hoặc **dòng CSV** thật.  
> Nếu làm phần clean/expectation: nêu **một số liệu thay đổi** (vd `quarantine_records`, `hits_forbidden`, `top1_doc_expected`) khớp bảng `metric_impact` của nhóm.  
> Lưu: `reports/individual/[ten_ban].md`

---

## 1. Tôi phụ trách phần nào? (80–120 từ)

**File / module:**

- `etl_pipeline.py` (khối embed, cấu hình provider/model, upsert/prune)
- `transform/embedding_factory.py` (chọn OpenAI vs sentence-transformers)
- `eval_retrieval.py`, `grading_run.py` (đồng bộ embedding config và đánh giá retrieval)
- `monitoring/freshness_check.py` + tài liệu `docs/runbook.md`, `docs/pipeline_architecture.md`, `docs/data_contract.md`

**Kết nối với thành viên khác:**

Tôi nhận cleaned output từ Ingestion/Cleaning Owner và chịu trách nhiệm publish snapshot vào Chroma ổn định theo từng `run_id`. Sau đó tôi phối hợp Monitoring/Docs để diễn giải `manifest` và freshness trong runbook/report, bảo đảm số liệu kỹ thuật đi thẳng vào tài liệu nộp mà không bị lệch ngữ cảnh.

**Bằng chứng (commit / comment trong code):**

- `artifacts/logs/run_s3-before.log` (embed_upsert count=6)
- `artifacts/logs/run_s3-inject-strong.log` (embed_upsert count=4, expectation fail nhưng skip-validate)
- `artifacts/logs/run_s3-after-fix-2.log` (phục hồi index sạch)

---

## 2. Một quyết định kỹ thuật (100–150 từ)

Quyết định kỹ thuật quan trọng của tôi là chuẩn hóa lớp embedding thành cấu hình theo provider thay vì hard-code local sentence-transformers. Cụ thể, tôi dùng `EMBEDDING_PROVIDER` + `EMBEDDING_MODEL` để pipeline có thể chạy với OpenAI embedding ổn định trong môi trường lab. Đồng thời, tôi giữ cơ chế idempotency ở bước publish index: `upsert` theo `chunk_id` và `prune` id cũ không còn trong cleaned snapshot. Nhờ vậy, rerun không tạo duplicate vector và ngăn “mồi cũ” làm sai top-k retrieval. Ở layer monitor, tôi bổ sung guardrail freshness cho timestamp tương lai (`age_hours < 0`) để tránh PASS giả. Điều này giúp kết quả monitor phản ánh rủi ro thật thay vì chỉ dựa vào so sánh `age <= SLA`.

---

## 3. Một lỗi hoặc anomaly đã xử lý (100–150 từ)

Lỗi lớn tôi xử lý là pipeline ban đầu đòi `sentence_transformers` dù nhóm muốn dùng OpenAI model. Triệu chứng: run fail ngay khi tạo embedding function. Tôi xử lý theo hai bước: (1) tách factory tạo embedding function theo provider để bỏ dependency cứng; (2) đồng bộ cùng cơ chế ở `eval_retrieval.py` và `grading_run.py` để tránh “pipeline chạy được nhưng eval fail”. Sau khi fix, log có `embedding_provider=openai embedding_model=text-embedding-3-small` và `embed_upsert` chạy bình thường. Anomaly thứ hai nằm ở monitor: manifest inject có `exported_at` tương lai làm freshness PASS giả. Tôi sửa `freshness_check.py` để trả `FAIL` với reason `freshness_timestamp_in_future`, nhờ đó dashboard/runbook không còn đọc sai tình trạng dữ liệu.

---

## 4. Bằng chứng trước / sau (80–120 từ)

Tôi dùng bộ bằng chứng retrieval 3 pha:

- `artifacts/eval/s3_before.csv`: `contains_expected=4/4`, `hits_forbidden=0/4`
- `artifacts/eval/s3_after_inject_strong.csv`: `contains_expected=2/4`, `hits_forbidden=1/4`
- `artifacts/eval/s3_after_fix_2.csv`: `contains_expected=4/4`, `hits_forbidden=0/4`

Riêng câu `q_refund_window`:
- before: `contains_expected=yes`, `hits_forbidden=no`
- inject mạnh: `contains_expected=no`, `hits_forbidden=yes` (top1 chứa `14 ngày`)
- after-fix: quay lại `contains_expected=yes`, `hits_forbidden=no`

Ngoài retrieval, ở monitor tôi có thêm bằng chứng freshness:
- `manifest_s3-inject-strong.json` sau patch -> `FAIL` vì timestamp tương lai
- `manifest_s3-after-fix-2.json` -> `FAIL` do quá SLA 24h.

---

## 5. Cải tiến tiếp theo (40–80 từ)

Nếu có thêm 2 giờ, tôi sẽ tách monitor thành một script tổng hợp `status board` theo run (quality + embed + freshness + eval) và xuất 1 file JSON/Markdown duy nhất cho báo cáo. Việc này giúp giảm công đoạn copy số liệu thủ công từ nhiều artifact, đồng thời tránh sai lệch khi cập nhật report nhóm/cá nhân.