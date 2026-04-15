# Báo Cáo Cá Nhân — Lab Day 10: Data Pipeline & Observability

**Họ và tên:** Nguyễn Mạnh Dũng  
**Vai trò:** Ingestion Owner + Cleaning / Quality Owner  
**Ngày nộp:** 15/04/2026
**Độ dài yêu cầu:** **400–650 từ** (ngắn hơn Day 09 vì rubric slide cá nhân ~10% — vẫn phải đủ bằng chứng)

---

> Viết **"tôi"**, đính kèm **run_id**, **tên file**, **đoạn log** hoặc **dòng CSV** thật.  
> Nếu làm phần clean/expectation: nêu **một số liệu thay đổi** (vd `quarantine_records`, `hits_forbidden`, `top1_doc_expected`) khớp bảng `metric_impact` của nhóm.  
> Lưu: `reports/individual/[ten_ban].md`

---

## 1. Tôi phụ trách phần nào? (80–120 từ)

**File / module:**

- `etl_pipeline.py` (ingest path, logging, manifest, run-id handling)
- `transform/cleaning_rules.py` (quarantine + normalize rules)
- `quality/expectations.py` (bổ sung expectation halt/warn)
- `artifacts/logs/*`, `artifacts/quarantine/*` (truy vết evidence theo từng run)

**Kết nối với thành viên khác:**

Tôi phụ trách đầu vào dữ liệu và lớp quality gate nên làm việc sát với Embed Owner ở ranh giới publish (`cleaned_<run_id>.csv` -> Chroma upsert) và với Monitoring/Docs Owner ở phần manifest/freshness. Cách tôi phối hợp là luôn gắn `run_id` rõ trong log, giữ định dạng quarantine ổn định để các bạn khác đọc metric nhanh khi viết report.

**Bằng chứng (commit / comment trong code):**

- Run chuẩn: `artifacts/logs/run_s3-before.log`
- Run inject mạnh: `artifacts/logs/run_s3-inject-strong.log`
- Run phục hồi: `artifacts/logs/run_s3-after-fix-2.log`

---

## 2. Một quyết định kỹ thuật (100–150 từ)

Quyết định kỹ thuật quan trọng nhất của tôi là tách rõ `halt` và `warn` trong expectation, đồng thời cho phép `--skip-validate` chỉ để demo Sprint 3. Với dữ liệu production-like, tôi coi các lỗi làm sai chính sách (ví dụ stale refund `14 ngày`) là `halt` để chặn publish. Với tín hiệu chất lượng mềm hơn (token chưa normalize), tôi để `warn` để không làm nghẽn pipeline. Tôi cũng bổ sung rule kiểm tra `exported_at` hợp lệ ISO ở clean và expectation tương ứng (`exported_at_iso_datetime`) để dữ liệu có thể truy vết freshness tốt hơn. Ngoài ra, tôi quyết định thực hiện dedupe chỉ sau khi các trường đã được normalize đồng nhất (SLA severity, time units). Quyết định này giúp thuật toán dedupe phát hiện nhiều bản ghi trùng lặp nội dung thực tế hơn, mang lại tập dữ liệu sạch nhất.

---

## 3. Một lỗi hoặc anomaly đã xử lý (100–150 từ)

Anomaly rõ nhất tôi xử lý là lỗi path khi chạy inject với `--raw data/raw/policy_export_dirty_v2.csv`: pipeline crash ở bước ghi manifest với `ValueError` do `raw_path.relative_to(ROOT)` không tương thích giữa relative và absolute path. Triệu chứng xuất hiện ngay sau khi embed xong, khiến run không kết thúc dù phần clean/validate đã pass. Tôi fix bằng cách chuẩn hóa `raw_path = Path(args.raw).resolve()` và thêm helper hiển thị path an toàn khi path không nằm dưới `ROOT`. Sau fix, lệnh inject chạy hết, có `manifest_written` và `PIPELINE_OK`. Bên cạnh đó, tôi gặp anomaly khi xử lý các chuỗi thời gian viết tắt không theo chuẩn (ví dụ '1d' hoặc '4hrs'). Anomaly này làm nhiễu kết quả đánh giá, nên tôi đã tối ưu logic normalization để bao phủ toàn bộ biến thể.

---

## 4. Bằng chứng trước / sau (80–120 từ)

Tôi dùng bộ bằng chứng Sprint 3:

- Before (`run_id=s3-before`, file `artifacts/eval/s3_before.csv`):  
`q_refund_window,...,contains_expected=yes,hits_forbidden=no`

- After inject mạnh (`run_id=s3-inject-strong`, file `artifacts/eval/s3_after_inject_strong.csv`):  
`q_refund_window,...,contains_expected=no,hits_forbidden=yes`

Tổng hợp 4 câu hỏi:
- Before: `contains_expected=4/4`, `top1_doc_expected=1/4`
- Inject mạnh: `contains_expected=2/4`, `top1_doc_expected=0/4`
- After fix (`s3-after-fix-2`): quay lại `contains_expected=4/4`, `top1_doc_expected=1/4`

Bộ số liệu này cho thấy rõ dữ liệu xấu làm retrieval tệ đi và phục hồi sau khi chạy pipeline chuẩn.

---

## 5. Cải tiến tiếp theo (40–80 từ)

Nếu có thêm 2 giờ, tôi sẽ thêm một command `eval_compare.py` để tự động đọc 3 file before/inject/fix và xuất bảng delta (`contains_expected`, `hits_forbidden`, `top1_doc_expected`) theo từng `question_id`. Việc này giảm lỗi thao tác thủ công khi viết báo cáo và giúp nhóm phát hiện sớm câu nào chưa “degrade đủ mạnh” trong kịch bản inject.
