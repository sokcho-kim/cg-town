"""Notion API 클라이언트 — 직원 마스터 DB + 마을 질문 DB 조회.

ADR: docs/decisions/005-notion-employee-master.md
설계: docs/village-questions-design.md

Notion = 마스터, Supabase = 캐시. 단방향(Notion → Supabase) 조회만 담당한다.
실제 upsert는 api/people_router.py 가 수행한다.

환경변수:
  NOTION_TOKEN            - Notion 내부 통합(integration) 토큰
  NOTION_EMPLOYEE_DB_ID   - 직원 DB ID
  NOTION_QUESTION_DB_ID   - 질문 DB ID
"""
import os
import json
import logging

from notion_client import Client

logger = logging.getLogger(__name__)


# ── Notion DB property 이름 (설계 문서와 1:1) ────────────────────────
# Notion DB의 컬럼 표시명과 정확히 일치해야 한다. DB 생성 시 이 이름을 사용할 것.
EMP_PROP = {
    "name": "name",
    "email": "email",
    "department": "department",
    "position": "position",
    "joined_at": "joined_at",
    "birthday": "birthday",
    "employment_type": "employment_type",
    "seat": "seat",
    "is_active": "is_active",
}

QUESTION_PROP = {
    "title": "title",
    "type": "type",
    "options": "options",
    "is_required": "is_required",
    "answer_visibility": "answer_visibility",
    "feed_to_npc": "feed_to_npc",
    "starts_at": "starts_at",
    "deadline": "deadline",
    "sort_order": "sort_order",
    "is_active": "is_active",
}

# Notion Select 값(한글) → DB enum 값 매핑. 영어 값도 그대로 허용.
EMPLOYMENT_TYPE_MAP = {
    "정규직": "full_time",
    "계약직": "contract",
    "인턴": "intern",
    "full_time": "full_time",
    "contract": "contract",
    "intern": "intern",
}


def get_notion_client() -> Client:
    """Notion 통합 클라이언트."""
    token = os.environ.get("NOTION_TOKEN")
    if not token:
        raise RuntimeError("NOTION_TOKEN environment variable must be set")
    return Client(auth=token)


# ── property 값 추출 헬퍼 ────────────────────────────────────────────
def _prop(props: dict, name: str) -> dict | None:
    return props.get(name)


def _text(props: dict, name: str) -> str | None:
    """title / rich_text 공통 추출."""
    p = _prop(props, name)
    if not p:
        return None
    items = p.get("title") or p.get("rich_text") or []
    text = "".join(part.get("plain_text", "") for part in items).strip()
    return text or None


def _select(props: dict, name: str) -> str | None:
    p = _prop(props, name)
    if not p or not p.get("select"):
        return None
    return p["select"].get("name")


def _checkbox(props: dict, name: str, default: bool = False) -> bool:
    p = _prop(props, name)
    if not p or "checkbox" not in p:
        return default
    return bool(p["checkbox"])


def _date(props: dict, name: str) -> str | None:
    p = _prop(props, name)
    if not p or not p.get("date"):
        return None
    return p["date"].get("start")


def _number(props: dict, name: str) -> int | float | None:
    p = _prop(props, name)
    if not p:
        return None
    return p.get("number")


def _email(props: dict, name: str) -> str | None:
    p = _prop(props, name)
    if not p:
        return None
    # email 타입이면 email 키, 아니면 rich_text 폴백
    return p.get("email") or _text(props, name)


def _query_all(database_id: str) -> list[dict]:
    """페이지네이션을 모두 순회해 DB 전체 행을 반환."""
    notion = get_notion_client()
    rows: list[dict] = []
    cursor = None
    while True:
        kwargs = {"database_id": database_id, "page_size": 100}
        if cursor:
            kwargs["start_cursor"] = cursor
        resp = notion.databases.query(**kwargs)
        rows.extend(resp.get("results", []))
        if not resp.get("has_more"):
            break
        cursor = resp.get("next_cursor")
    return rows


# ── 직원 DB ─────────────────────────────────────────────────────────
def fetch_employees() -> list[dict]:
    """직원 DB 전체 행을 정규화된 dict 리스트로 반환."""
    db_id = os.environ.get("NOTION_EMPLOYEE_DB_ID")
    if not db_id:
        raise RuntimeError("NOTION_EMPLOYEE_DB_ID environment variable must be set")

    employees = []
    for page in _query_all(db_id):
        props = page.get("properties", {})
        raw_type = _select(props, EMP_PROP["employment_type"])
        employees.append({
            "notion_page_id": page["id"],
            "name": _text(props, EMP_PROP["name"]),
            "email": _email(props, EMP_PROP["email"]),
            "department": _text(props, EMP_PROP["department"]) or _select(props, EMP_PROP["department"]),
            "position": _text(props, EMP_PROP["position"]) or _select(props, EMP_PROP["position"]),
            "joined_at": _date(props, EMP_PROP["joined_at"]),
            "birthday": _date(props, EMP_PROP["birthday"]),
            "employment_type": EMPLOYMENT_TYPE_MAP.get(raw_type, "full_time"),
            "seat": _text(props, EMP_PROP["seat"]) or (
                str(_number(props, EMP_PROP["seat"])) if _number(props, EMP_PROP["seat"]) is not None else None
            ),
            "is_active": _checkbox(props, EMP_PROP["is_active"], default=True),
        })
    logger.info(f"Notion 직원 {len(employees)}명 조회")
    return employees


# ── 질문 DB ─────────────────────────────────────────────────────────
def fetch_questions() -> list[dict]:
    """질문 DB 전체 행을 정규화된 dict 리스트로 반환."""
    db_id = os.environ.get("NOTION_QUESTION_DB_ID")
    if not db_id:
        raise RuntimeError("NOTION_QUESTION_DB_ID environment variable must be set")

    questions = []
    for page in _query_all(db_id):
        props = page.get("properties", {})

        # options: rich_text에 담긴 JSON 문자열을 파싱
        options = None
        options_raw = _text(props, QUESTION_PROP["options"])
        if options_raw:
            try:
                options = json.loads(options_raw)
            except json.JSONDecodeError:
                logger.warning(f"질문 options JSON 파싱 실패 (page={page['id']}): {options_raw!r}")

        sort_order = _number(props, QUESTION_PROP["sort_order"])
        questions.append({
            "notion_page_id": page["id"],
            "title": _text(props, QUESTION_PROP["title"]),
            "type": _select(props, QUESTION_PROP["type"]) or "text",
            "options": options,
            "is_required": _checkbox(props, QUESTION_PROP["is_required"], default=True),
            "answer_visibility": _select(props, QUESTION_PROP["answer_visibility"]) or "feed",
            "feed_to_npc": _checkbox(props, QUESTION_PROP["feed_to_npc"], default=False),
            "starts_at": _date(props, QUESTION_PROP["starts_at"]),
            "deadline": _date(props, QUESTION_PROP["deadline"]),
            "sort_order": int(sort_order) if sort_order is not None else 0,
            "is_active": _checkbox(props, QUESTION_PROP["is_active"], default=True),
        })
    logger.info(f"Notion 질문 {len(questions)}개 조회")
    return questions
