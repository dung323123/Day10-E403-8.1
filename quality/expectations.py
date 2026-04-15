"""
Expectation suite đơn giản (không bắt buộc Great Expectations).

Sinh viên có thể thay bằng GE / pydantic / custom — miễn là có halt có kiểm soát.
"""

from __future__ import annotations

import re
from datetime import datetime
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


@dataclass
class ExpectationResult:
    name: str
    passed: bool
    severity: str  # "warn" | "halt"
    detail: str


def run_expectations(cleaned_rows: List[Dict[str, Any]]) -> Tuple[List[ExpectationResult], bool]:
    """
    Trả về (results, should_halt).

    should_halt = True nếu có bất kỳ expectation severity halt nào fail.
    """
    results: List[ExpectationResult] = []

    # E1: có ít nhất 1 dòng sau clean
    ok = len(cleaned_rows) >= 1
    results.append(
        ExpectationResult(
            "min_one_row",
            ok,
            "halt",
            f"cleaned_rows={len(cleaned_rows)}",
        )
    )

    # E2: không doc_id rỗng
    bad_doc = [r for r in cleaned_rows if not (r.get("doc_id") or "").strip()]
    ok2 = len(bad_doc) == 0
    results.append(
        ExpectationResult(
            "no_empty_doc_id",
            ok2,
            "halt",
            f"empty_doc_id_count={len(bad_doc)}",
        )
    )

    # E3: policy refund không được chứa cửa sổ sai 14 ngày (sau khi đã fix)
    bad_refund = [
        r
        for r in cleaned_rows
        if r.get("doc_id") == "policy_refund_v4"
        and "14 ngày làm việc" in (r.get("chunk_text") or "")
    ]
    ok3 = len(bad_refund) == 0
    results.append(
        ExpectationResult(
            "refund_no_stale_14d_window",
            ok3,
            "halt",
            f"violations={len(bad_refund)}",
        )
    )

    # E4: chunk_text đủ dài
    short = [r for r in cleaned_rows if len((r.get("chunk_text") or "")) < 8]
    ok4 = len(short) == 0
    results.append(
        ExpectationResult(
            "chunk_min_length_8",
            ok4,
            "warn",
            f"short_chunks={len(short)}",
        )
    )

    # E5: effective_date đúng định dạng ISO sau clean (phát hiện parser lỏng)
    iso_bad = [
        r
        for r in cleaned_rows
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", (r.get("effective_date") or "").strip())
    ]
    ok5 = len(iso_bad) == 0
    results.append(
        ExpectationResult(
            "effective_date_iso_yyyy_mm_dd",
            ok5,
            "halt",
            f"non_iso_rows={len(iso_bad)}",
        )
    )

    # E6: không còn marker phép năm cũ 10 ngày trên doc HR (conflict version sau clean)
    bad_hr_annual = [
        r
        for r in cleaned_rows
        if r.get("doc_id") == "hr_leave_policy"
        and "10 ngày phép năm" in (r.get("chunk_text") or "")
    ]
    ok6 = len(bad_hr_annual) == 0
    results.append(
        ExpectationResult(
            "hr_leave_no_stale_10d_annual",
            ok6,
            "halt",
            f"violations={len(bad_hr_annual)}",
        )
    )

    # E7: exported_at phải parse được theo ISO datetime
    bad_exported_at = []
    for r in cleaned_rows:
        s = (r.get("exported_at") or "").strip()
        if not s:
            bad_exported_at.append(r)
            continue
        try:
            datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            bad_exported_at.append(r)
    ok7 = len(bad_exported_at) == 0
    results.append(
        ExpectationResult(
            "exported_at_iso_datetime",
            ok7,
            "halt",
            f"invalid_rows={len(bad_exported_at)}",
        )
    )

    # E8: không còn alias severity/đơn vị thời gian chưa chuẩn hoá trong cleaned text
    alias_pat = re.compile(r"\bsev[\s\-]?1\b|\bp[\s\-]?1\s*[-–]?\s*critical\b|\bcritical\s*\(p1\)\b", re.IGNORECASE)
    unit_pat = re.compile(r"\b\d+\s*(?:p|min(?:ute)?s?|h|hr|hour|hours|d|day|days)\b", re.IGNORECASE)
    bad_norm = [
        r
        for r in cleaned_rows
        if alias_pat.search((r.get("chunk_text") or "")) or unit_pat.search((r.get("chunk_text") or ""))
    ]
    ok8 = len(bad_norm) == 0
    results.append(
        ExpectationResult(
            "no_unnormalized_sla_tokens",
            ok8,
            "warn",
            f"violations={len(bad_norm)}",
        )
    )

    halt = any(not r.passed and r.severity == "halt" for r in results)
    return results, halt
