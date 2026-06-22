"""마을 질문 시스템 API — 참여자 미응답 질문 조회 + 응답 저장.

설계: docs/village-questions-design.md

강제는 소프트 알림 방식. /pending 으로 미응답 필수 질문을 받아
호비 NPC가 접속자에게 말 걸어 응답을 받는다.

백엔드가 JWT를 검증(get_current_user)한 뒤 admin 클라이언트로 질의하므로,
user_id는 항상 검증된 토큰에서 가져온다(스푸핑 불가).
"""
import logging
from typing import Any
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.deps import get_current_user
from lib.supabase import get_supabase_admin
from lib.timezone import now_kst

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/questions", tags=["questions"])


class AnswerRequest(BaseModel):
    answer: Any                       # 응답 원본 (text 또는 선택지 id 배열)
    answer_text: str | None = None    # 검색·표시·임베딩용 평문


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    # naive면 UTC로 간주
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@router.get("/pending")
async def get_pending_questions(current_user=Depends(get_current_user)):
    """현재 유저가 아직 답하지 않은, 활성·필수·기간 내 질문 목록."""
    supabase = get_supabase_admin()

    questions = (
        supabase.table("questions")
        .select("*")
        .eq("is_active", True)
        .eq("is_required", True)
        .order("sort_order")
        .execute()
    )
    answered = (
        supabase.table("question_responses")
        .select("question_id")
        .eq("user_id", current_user.id)
        .execute()
    )
    answered_ids = {r["question_id"] for r in (answered.data or [])}

    now = datetime.now(timezone.utc)
    pending = []
    for q in questions.data or []:
        if q["id"] in answered_ids:
            continue
        starts_at = _parse_iso(q.get("starts_at"))
        deadline = _parse_iso(q.get("deadline"))
        if starts_at and starts_at > now:
            continue
        if deadline and deadline < now:
            continue
        pending.append(q)

    return {"pending": pending, "count": len(pending)}


@router.post("/{question_id}/answer")
async def answer_question(
    question_id: str,
    body: AnswerRequest,
    current_user=Depends(get_current_user),
):
    """질문에 응답 저장 (1인 1응답, 재호출 시 수정)."""
    supabase = get_supabase_admin()

    question = (
        supabase.table("questions")
        .select("id")
        .eq("id", question_id)
        .eq("is_active", True)
        .execute()
    )
    if not question.data:
        raise HTTPException(status_code=404, detail="Question not found or inactive")

    answer_text = body.answer_text
    if answer_text is None and isinstance(body.answer, str):
        answer_text = body.answer

    row = {
        "question_id": question_id,
        "user_id": current_user.id,
        "answer": body.answer,
        "answer_text": answer_text,
        "updated_at": now_kst().isoformat(),
    }
    supabase.table("question_responses").upsert(
        row, on_conflict="question_id,user_id"
    ).execute()

    return {"message": "Response saved", "question_id": question_id}
