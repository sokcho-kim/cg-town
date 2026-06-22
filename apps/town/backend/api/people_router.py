"""직원·질문 sync API — Notion 마스터 → Supabase 캐시 (단방향).

ADR: docs/decisions/005-notion-employee-master.md

GitHub Actions cron(30분) + 수동 트리거가 POST /api/people/sync 를 호출한다.
인증은 메뉴 스크래퍼와 동일한 X-Scraper-Key 패턴을 재사용한다.
"""
import os
import logging

from fastapi import APIRouter, HTTPException, Header

from lib.supabase import get_supabase_admin
from lib.notion import fetch_employees, fetch_questions

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/people", tags=["people"])


def _verify_scraper_key(x_scraper_key: str | None):
    """sync 시크릿 키 검증 (메뉴 스크래퍼와 동일 키)."""
    expected = os.environ.get("SCRAPER_SECRET_KEY", "")
    if not expected or x_scraper_key != expected:
        raise HTTPException(status_code=403, detail="Invalid scraper key")


@router.post("/sync")
async def sync_from_notion(x_scraper_key: str | None = Header(None)):
    """Notion 직원 DB + 질문 DB를 Supabase로 단방향 sync."""
    _verify_scraper_key(x_scraper_key)
    supabase = get_supabase_admin()

    employees = _sync_employees(supabase)
    questions = _sync_questions(supabase)

    logger.info(f"sync 완료 — employees={employees}, questions={questions}")
    return {"employees": employees, "questions": questions}


def _sync_employees(supabase) -> dict:
    """직원 HR 마스터 필드를 profiles에 반영.

    - 매칭: email (auth 계정 기준). 신규 직원이 아직 가입 전이면 skip.
    - 소프트 필드(status_message, tmi, project, tech_stack, field)는 유저 소유이므로 덮지 않는다.
    - is_active=false → 비활성화(삭제 아님).
    """
    rows = fetch_employees()
    updated, deactivated, skipped = 0, 0, []

    for emp in rows:
        email = emp.get("email")
        if not email:
            skipped.append({"reason": "no_email", "notion_page_id": emp["notion_page_id"]})
            continue

        existing = (
            supabase.table("profiles").select("id").eq("email", email).execute()
        )
        if not existing.data:
            # auth 계정 미생성 직원 — 가입 후 sync에서 반영됨
            skipped.append({"reason": "no_account", "email": email})
            continue

        profile_id = existing.data[0]["id"]
        is_active = emp.get("is_active", True)
        update = {
            "notion_page_id": emp["notion_page_id"],
            "department": emp.get("department") or "",
            "position": emp.get("position") or "",
            "employment_type": emp.get("employment_type") or "full_time",
            "seat": emp.get("seat") or "",
            "is_active": is_active,
        }
        if emp.get("name"):
            update["username"] = emp["name"]
        if emp.get("birthday"):
            update["birthday"] = emp["birthday"]

        supabase.table("profiles").update(update).eq("id", profile_id).execute()
        if is_active:
            updated += 1
        else:
            deactivated += 1

    return {"updated": updated, "deactivated": deactivated, "skipped": skipped}


def _sync_questions(supabase) -> dict:
    """마을 질문 DB를 questions 테이블에 upsert (notion_page_id 기준)."""
    rows = fetch_questions()
    upserted = 0

    for q in rows:
        if not q.get("title"):
            continue
        row = {
            "notion_page_id": q["notion_page_id"],
            "title": q["title"],
            "type": q.get("type") or "text",
            "options": q.get("options"),
            "is_required": q.get("is_required", True),
            "answer_visibility": q.get("answer_visibility") or "feed",
            "feed_to_npc": q.get("feed_to_npc", False),
            "starts_at": q.get("starts_at"),
            "deadline": q.get("deadline"),
            "sort_order": q.get("sort_order") or 0,
            "is_active": q.get("is_active", True),
        }
        supabase.table("questions").upsert(row, on_conflict="notion_page_id").execute()
        upserted += 1

    return {"upserted": upserted}
