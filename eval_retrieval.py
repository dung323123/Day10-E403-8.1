#!/usr/bin/env python3
"""
Đánh giá retrieval đơn giản — before/after khi pipeline đổi dữ liệu embed.

Không bắt buộc LLM: chỉ kiểm tra top-k chunk có chứa keyword kỳ vọng hay không
(tiếp nối tinh thần Day 08/09 nhưng tập trung data layer).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from transform.embedding_factory import build_embedding_function

load_dotenv()

ROOT = Path(__file__).resolve().parent


def build_judge_prompt(
    *,
    question: str,
    top_docs: List[str],
    must_any: List[str],
    must_not: List[str],
    top1_doc_id: str,
    expect_top1_doc_id: str,
) -> str:
    docs_text = "\n\n".join([f"[doc {i + 1}] {d}" for i, d in enumerate(top_docs)])
    return (
        "Bạn là evaluator retrieval cho RAG tiếng Việt.\n"
        "Hãy đánh giá context trả về có đủ tốt để trả lời đúng câu hỏi hay không.\n"
        "Tiêu chí:\n"
        "- Ưu tiên ngữ nghĩa đúng theo câu hỏi.\n"
        "- Nếu có must_contain_any thì context nên chứa ít nhất một cụm tương đương.\n"
        "- Nếu có must_not_contain thì context không nên chứa cụm đó.\n"
        "- Nếu expect_top1_doc_id được cung cấp thì top1 nên đúng doc đó.\n\n"
        f"question: {question}\n"
        f"must_contain_any: {must_any}\n"
        f"must_not_contain: {must_not}\n"
        f"top1_doc_id: {top1_doc_id}\n"
        f"expect_top1_doc_id: {expect_top1_doc_id or '<none>'}\n"
        f"context_top_k:\n{docs_text}\n\n"
        'Trả về JSON đúng format: {"verdict":"yes|no|uncertain","reason":"<tối đa 20 từ>"}'
    )


def semantic_judge(
    *,
    client: Any,
    model: str,
    question: str,
    top_docs: List[str],
    must_any: List[str],
    must_not: List[str],
    top1_doc_id: str,
    expect_top1_doc_id: str,
) -> Tuple[str, str]:
    prompt = build_judge_prompt(
        question=question,
        top_docs=top_docs,
        must_any=must_any,
        must_not=must_not,
        top1_doc_id=top1_doc_id,
        expect_top1_doc_id=expect_top1_doc_id,
    )
    resp = client.responses.create(
        model=model,
        input=prompt,
        temperature=0,
    )
    raw = (getattr(resp, "output_text", "") or "").strip()
    if not raw:
        return "error", "empty_judge_output"
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return "error", raw[:120]
    verdict = str(payload.get("verdict", "uncertain")).strip().lower()
    reason = str(payload.get("reason", "")).strip()
    if verdict not in {"yes", "no", "uncertain"}:
        verdict = "uncertain"
    return verdict, (reason or "no_reason")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--questions",
        default=str(ROOT / "data" / "test_questions.json"),
        help="JSON danh sách câu hỏi golden (retrieval)",
    )
    parser.add_argument(
        "--out",
        default=str(ROOT / "artifacts" / "eval" / "before_after_eval.csv"),
        help="CSV kết quả",
    )
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument(
        "--semantic-judge",
        action="store_true",
        help="Bật LLM judge semantic (OpenAI) và ghi thêm cột semantic_judge/semantic_reason",
    )
    parser.add_argument(
        "--judge-model",
        default=os.environ.get("OPENAI_JUDGE_MODEL", "gpt-4.1-mini"),
        help="Model dùng cho semantic judge",
    )
    args = parser.parse_args()

    try:
        import chromadb
        from chromadb.utils import embedding_functions
    except ImportError:
        print("Install: pip install -r requirements.txt", file=sys.stderr)
        return 1

    qpath = Path(args.questions)
    if not qpath.is_file():
        print(f"questions not found: {qpath}", file=sys.stderr)
        return 1

    questions = json.loads(qpath.read_text(encoding="utf-8"))
    db_path = os.environ.get("CHROMA_DB_PATH", str(ROOT / "chroma_db"))
    collection_name = os.environ.get("CHROMA_COLLECTION", "day10_kb")
    provider = os.environ.get("EMBEDDING_PROVIDER", "auto")
    model_name = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")

    client = chromadb.PersistentClient(path=db_path)
    try:
        emb, _ = build_embedding_function(
            embedding_functions,
            provider=provider,
            model_name=model_name,
        )
    except ValueError as e:
        print(f"Embedding config error: {e}", file=sys.stderr)
        return 1
    try:
        col = client.get_collection(name=collection_name, embedding_function=emb)
    except Exception as e:
        print(f"Collection error: {e}", file=sys.stderr)
        return 2

    judge_client = None
    if args.semantic_judge:
        try:
            from openai import OpenAI
        except ImportError:
            print("Install: pip install -r requirements.txt", file=sys.stderr)
            return 1
        if not (os.environ.get("OPENAI_API_KEY") or "").strip():
            print("OPENAI_API_KEY is required for --semantic-judge", file=sys.stderr)
            return 1
        judge_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "question_id",
        "question",
        "scoring_mode",
        "top1_doc_id",
        "top1_preview",
        "contains_expected",
        "hits_forbidden",
        "top1_doc_expected",
        "semantic_judge",
        "semantic_reason",
        "top_k_used",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as fcsv:
        w = csv.DictWriter(fcsv, fieldnames=fieldnames)
        w.writeheader()
        for q in questions:
            text = q["question"]
            res = col.query(query_texts=[text], n_results=args.top_k)
            docs = (res.get("documents") or [[]])[0]
            metas = (res.get("metadatas") or [[]])[0]
            top_doc = (metas[0] or {}).get("doc_id", "") if metas else ""
            preview = (docs[0] or "")[:180].replace("\n", " ") if docs else ""
            blob = " ".join(docs).lower()
            top1_blob = (docs[0] or "").lower() if docs else ""
            must_any = [x.lower() for x in q.get("must_contain_any", [])]
            forbidden = [x.lower() for x in q.get("must_not_contain", [])]
            scoring_mode = (q.get("scoring_mode") or "top_k").strip().lower()
            if scoring_mode == "top1_strict":
                ok_any = any(m in top1_blob for m in must_any) if must_any else True
                bad_forb = any(m in top1_blob for m in forbidden) if forbidden else False
            else:
                ok_any = any(m in blob for m in must_any) if must_any else True
                bad_forb = any(m in blob for m in forbidden) if forbidden else False
            want_top1 = (q.get("expect_top1_doc_id") or "").strip()
            top1_expected = ""
            if want_top1:
                top1_expected = "yes" if top_doc == want_top1 else "no"
            sem_verdict = ""
            sem_reason = ""
            if judge_client is not None:
                try:
                    sem_verdict, sem_reason = semantic_judge(
                        client=judge_client,
                        model=args.judge_model,
                        question=text,
                        top_docs=docs,
                        must_any=must_any,
                        must_not=forbidden,
                        top1_doc_id=top_doc,
                        expect_top1_doc_id=want_top1,
                    )
                except Exception as e:
                    sem_verdict = "error"
                    sem_reason = f"judge_error:{str(e)[:80]}"
            w.writerow(
                {
                    "question_id": q.get("id", ""),
                    "question": text,
                    "scoring_mode": scoring_mode,
                    "top1_doc_id": top_doc,
                    "top1_preview": preview,
                    "contains_expected": "yes" if ok_any else "no",
                    "hits_forbidden": "yes" if bad_forb else "no",
                    "top1_doc_expected": top1_expected,
                    "semantic_judge": sem_verdict,
                    "semantic_reason": sem_reason,
                    "top_k_used": args.top_k,
                }
            )

    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
