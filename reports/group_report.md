# Báo Cáo Nhóm — Lab Day 10: Data Pipeline & Data Observability

**Tên nhóm:** 8.1  
**Thành viên:**
| Tên | Vai trò (Day 10) | Email |
|-----|------------------|-------|
| Nguyễn Mạnh Dũng | Ingestion / Raw Owner | 26ai.nmd2@vinuni.edu.vn |
| Nguyễn Mạnh Dũng | Cleaning & Quality Owner | 26ai.nmd2@vinuni.edu.vn |
| Nguyễn Văn Quang | Embed & Idempotency Owner | 26ai.quangnv@vinuni.edu.vn |
| Nguyễn Văn Quang | Monitoring / Docs Owner | 26ai.quangnv@vinuni.edu.vn |

**Ngày nộp:** 15/04/2026 
**Repo:** https://github.com/dung323123/Day10-E403-8.1 
**Độ dài khuyến nghị:** 600–1000 từ

---

> **Nộp tại:** `reports/group_report.md`  
> **Deadline commit:** xem `SCORING.md` (code/trace sớm; report có thể muộn hơn nếu được phép).  
> Phải có **run_id**, **đường dẫn artifact**, và **bằng chứng before/after** (CSV eval hoặc screenshot).

---

## 1. Pipeline tổng quan (150–200 từ)

> Nguồn raw là gì (CSV mẫu / export thật)? Chuỗi lệnh chạy end-to-end? `run_id` lấy ở đâu trong log?

**Tóm tắt luồng:**

Nhóm dùng pipeline 1 entrypoint `etl_pipeline.py run` để xử lý dữ liệu từ raw CSV (`data/raw/policy_export_dirty.csv` hoặc file inject) theo chuỗi ingest -> clean -> validate -> embed -> manifest/freshness. Ở bước clean, dữ liệu được chuẩn hóa ngày hiệu lực, loại doc_id ngoài allowlist, quarantine bản HR stale, dedupe, và fix stale refund window `14 -> 7` trong run chuẩn. Kết quả được ghi thành `artifacts/cleaned/cleaned_<run_id>.csv` và `artifacts/quarantine/quarantine_<run_id>.csv`, kèm log định lượng (`raw_records`, `cleaned_records`, `quarantine_records`, expectation pass/fail). Sau quality gate, pipeline embed vào Chroma collection `day10_kb` bằng upsert theo `chunk_id` và prune id thừa để đảm bảo idempotent snapshot publish. Mỗi run xuất thêm manifest (`artifacts/manifests/manifest_<run_id>.json`) để theo dõi freshness SLA. `run_id` lấy trực tiếp từ dòng đầu log `artifacts/logs/run_<run_id>.log` (ví dụ: `s3-before`, `s3-inject-strong`, `s3-after-fix-2`).

**Lệnh chạy một dòng (copy từ README thực tế của nhóm):**

`python etl_pipeline.py run`

---

## 2. Cleaning & expectation (150–200 từ)

> Baseline đã có nhiều rule (allowlist, ngày ISO, HR stale, refund, dedupe…). Nhóm thêm **≥3 rule mới** + **≥2 expectation mới**. Khai báo expectation nào **halt**.

### 2a. Bảng metric_impact (bắt buộc — chống trivial)

| Rule / Expectation mới (tên ngắn) | Trước (số liệu) | Sau / khi inject (số liệu) | Chứng cứ (log / CSV / commit) |
|-----------------------------------|------------------|-----------------------------|-------------------------------|
| Rule: validate `exported_at` ISO datetime (quarantine `invalid_exported_at`) | Chưa có rule (không kiểm tra `exported_at`) | Run chuẩn: `invalid_rows=0`; run inject `sprint2-impact`: không phát sinh `invalid_exported_at` do timestamp hợp lệ | `artifacts/logs/run_2026-04-15T03-14Z.log` (E7), `artifacts/logs/run_sprint2-impact.log`, `transform/cleaning_rules.py` |
| Rule: normalize SLA alias (`sev1`, `p1-critical`, `critical(p1)` -> `P1`) + normalize time units (`15p/4h/1d` -> `15 phút/4 giờ/1 ngày`) | Chưa có normalize (token dễ phân mảnh) | Run chuẩn: `expectation[no_unnormalized_sla_tokens] violations=0` | `artifacts/logs/run_2026-04-15T03-14Z.log` dòng expectation mới, `quality/expectations.py`, `transform/cleaning_rules.py` |
| Rule: dedupe sau normalize (thay vì trước normalize) | Dedupe trước normalize | Run inject `sprint2-impact`: `quarantine_records=6`, trong đó `duplicate_chunk_text=2` sau chuẩn hoá nội dung | `artifacts/logs/run_sprint2-impact.log`, `artifacts/quarantine/quarantine_sprint2-impact.csv` |
| Expectation mới (halt): `exported_at_iso_datetime` | Không có expectation này | Run chuẩn: `invalid_rows=0` (PASS) | `artifacts/logs/run_2026-04-15T03-14Z.log` |
| Expectation mới (warn): `no_unnormalized_sla_tokens` | Không có expectation này | Run chuẩn: `violations=0` (PASS/warn) | `artifacts/logs/run_2026-04-15T03-14Z.log` |

**Rule chính (baseline + mở rộng):**

- Baseline: allowlist `doc_id`, normalize `effective_date`, quarantine HR stale `< 2026-01-01`, remove duplicate, fix refund `14 -> 7`.
- Mở rộng 1: quarantine nếu `exported_at` không phải ISO datetime (`invalid_exported_at`).
- Mở rộng 2: normalize alias severity SLA về `P1` để đồng nhất retrieval.
- Mở rộng 3: normalize đơn vị thời gian rút gọn (`p/min/h/hr/d/day`) về dạng đầy đủ tiếng Việt.
- Mở rộng 4: thực hiện dedupe sau normalize để phát hiện trùng robust hơn.

**Ví dụ 1 lần expectation fail (nếu có) và cách xử lý:**

Trong run chuẩn `2026-04-15T03-14Z`, chưa ghi nhận expectation fail (mọi expectation đều PASS; các expectation mới cũng PASS).  
Nhóm dùng run inject `sprint2-impact` để chứng minh tác động clean (quarantine tăng từ 4 lên 6), sau đó quay lại run chuẩn để xác nhận pipeline `PIPELINE_OK`.

---

## 3. Before / after ảnh hưởng retrieval hoặc agent (200–250 từ)

> Bắt buộc: inject corruption (Sprint 3) — mô tả + dẫn `artifacts/eval/…` hoặc log.

**Kịch bản inject:**
Nhóm dùng inject mạnh để tạo bằng chứng Sprint 3: chạy `python etl_pipeline.py run --run-id s3-inject-strong --raw data/raw/policy_export_dirty_s3_strong.csv --no-refund-fix --skip-validate`. Bộ raw inject được thiết kế để đẩy stale refund vào index (nhiều chunk `14 ngày`) đồng thời giữ một phần chunk nhiễu domain. Trong log `artifacts/logs/run_s3-inject-strong.log`, expectation then chốt `refund_no_stale_14d_window` fail halt (`violations=2`) nhưng pipeline vẫn embed do có `--skip-validate` (đúng mục đích demo corruption). Sau đó nhóm chạy run chuẩn `s3-after-fix-2` để phục hồi snapshot sạch và đo lại retrieval.

**Kết quả định lượng (từ CSV / bảng):**

- Before: `artifacts/eval/s3_before.csv` -> `contains_expected=4/4`, `hits_forbidden=0/4`, `top1_doc_expected=1/4`.
- After inject: `artifacts/eval/s3_after_inject_strong.csv` -> `contains_expected=2/4`, `hits_forbidden=1/4`, `top1_doc_expected=0/4`.
- After fix: `artifacts/eval/s3_after_fix_2.csv` -> `contains_expected=4/4`, `hits_forbidden=0/4`, `top1_doc_expected=1/4`.
- Câu bắt buộc `q_refund_window`: before `yes/no` -> inject `no/yes` (top1 preview chứa `14 ngày`) -> after-fix `yes/no`.
- Merit `q_leave_version`: before `top1_doc_expected=yes` -> inject `no` -> after-fix `yes`.

---

## 4. Freshness & monitoring (100–150 từ)

> SLA bạn chọn, ý nghĩa PASS/WARN/FAIL trên manifest mẫu.

Nhóm dùng SLA freshness 24 giờ (`FRESHNESS_SLA_HOURS=24`, measured tại publish). Kết quả minh họa có cả FAIL và PASS:
- `manifest_s3-after-fix-2.json` -> `FAIL` vì `latest_exported_at=2026-04-10T08:00:00`, tuổi dữ liệu ~116 giờ > SLA 24 giờ (`reason=freshness_sla_exceeded`).
- `manifest_s3-inject-strong.json` -> `PASS`, nhưng `age_hours` âm do dữ liệu inject dùng timestamp tương lai so với thời điểm check UTC.
Diễn giải vận hành: PASS/WARN/FAIL cần đọc cùng ngữ cảnh dữ liệu nguồn. Nhóm coi PASS với age âm là “kỹ thuật pass” và ghi rủi ro cần guardrail thêm để chặn `exported_at > now`.

---

## 5. Liên hệ Day 09 (50–100 từ)

> Dữ liệu sau embed có phục vụ lại multi-agent Day 09 không? Nếu có, mô tả tích hợp; nếu không, giải thích vì sao tách collection.

Pipeline Day 10 phục vụ trực tiếp cho retrieval Day 09 qua cùng Chroma backend (`chroma_db`, collection `day10_kb`). Điểm khác biệt là Day 10 thêm lớp data quality gate trước khi publish index: quarantine, expectation halt, idempotent upsert + prune, và freshness theo manifest. Nhờ vậy, agent/retrieval Day 09 dùng lại cùng index nhưng có boundary rõ giữa dữ liệu “clean publish” và dữ liệu inject lỗi. Nhóm chủ động tách collection `day10_kb` để không ảnh hưởng các thử nghiệm retrieval khác.

---

## 6. Rủi ro còn lại & việc chưa làm
- Chưa có dashboard realtime (Prometheus/Grafana); quan sát chủ yếu qua file log/manifest/CSV.
- Incident response vẫn bán thủ công (chạy lệnh + đọc artifact), chưa có auto-remediation.