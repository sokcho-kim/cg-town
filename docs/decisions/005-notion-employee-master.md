# 005. Notion 직원 마스터 + Supabase 캐시

## 상태
**채택** (M1 — 데이터 토대 착수)

## 날짜
2026-06-22

## 맥락
- 기존: 어드민이 `app/admin/members/`에서 직원을 수동 등록·수정·삭제 (`api/admin_router.py`). 입·퇴사 빈도 대비 운영 부담이 큼
- 직원 데이터(이름·이메일·부서·직급·입사일·생일·좌석·고용형태)는 본질적으로 **HR 마스터 데이터**인데, 앱 DB가 원천이 되어 이중 관리·정합성 문제 발생
- 개편 PRD(`docs/PRD-overhaul.md` §2.2)는 직원 데이터를 **Notion 단일 원천**으로 통합하기로 결정
- 동시에 신규 "마을 질문 시스템"(`docs/village-questions-design.md`)도 관리자가 Notion에서 질문을 등록하는 구조라, **같은 sync 인프라**를 공유한다

## 결정

### 1. 원천 분리
- **Notion = 마스터** (정적 HR 데이터 + 관리자 콘텐츠): 직원 DB, 질문 DB
- **Supabase = 캐시 + 운영 DB** (동적 데이터): auth, 위치, 응답, 채팅, 매칭 등
- **단방향 sync**: Notion → Supabase. 역방향 없음 (어드민은 Notion에서만 편집)

### 2. sync 실행 모델 — Python 백엔드 + GitHub Actions
- 기존 메뉴 스크래핑 cron(`scrape-menu.yml` → `POST /api/menu/*`, `X-Scraper-Key` 인증)과 **동일 패턴 재사용**
- `POST /api/people/sync` 엔드포인트 (시크릿 키 인증) + GitHub Actions cron(30분) + 수동 트리거
- Notion API 클라이언트는 백엔드(`lib/notion.py`)에 둔다 — sync가 Python에서 실행되므로 일관성·인프라 재사용 우선
  - `packages/notion`·`packages/people`(TS)는 향후 **프론트 소비용 공유 타입** 용도로 유보 (M1 sync 자체는 Python)

### 3. 권한 모델 (하이브리드)
- `profiles.employment_type` enum(`full_time`|`contract`|`intern`) — 기능 게이팅용 (루키즈는 `intern`만 등)
- `profiles.is_admin` boolean — 직교적 HR 운영 권한
- 클라이언트 게이팅만으로는 우회 가능 → 백엔드 라우터 + RLS 양쪽 (PRD §6 위험요소)

### 4. sync 키 정책
- 매칭 키: `notion_page_id` (Notion 행 ID). 보조로 `email`
- 퇴사 처리: Notion `is_active=false` → sync 시 해당 profile 비활성화(삭제 아님, auth 보존)

## 결과 / 영향

### Supabase 스키마
- `005-add-notion-sync-columns.sql`: `profiles`에 `employment_type`, `seat`, `birthday`, `notion_page_id`, `last_position` 추가
- `006-add-question-tables.sql`: `questions`, `question_responses` 신설 (마을 질문 시스템)

### 코드
- `lib/notion.py` (신규), `api/people_router.py` (신규: 직원+질문 sync), `api/questions_router.py` (신규: pending/answer)
- `.github/workflows/sync-employees-from-notion.yml` (신규 cron)
- requirements.txt에 `notion-client` 추가

### 제거 예정 (이 ADR 이후 단계)
- `app/admin/members/` UI 및 `api/admin_router.py`의 직원 CRUD — Notion 편집으로 대체
- `app/dogam/edit/`는 소프트 필드(status_message, tmi, project)만 편집하도록 축소
- 기존 admin/members 데이터 → Notion 1회 export 후 sync 시작

### Superseded
- **ADR 001** (user_metadata 위치 저장) → `profiles.last_position` 컬럼으로 이전. 본 ADR로 superseded

## 대안
- **양방향 sync (앱에서도 직원 편집)**: 충돌 해소·복잡도 증가. 마스터를 하나로 두는 목적에 역행하여 기각
- **sync worker를 TS(`packages/people`)로**: PRD 문구엔 부합하나, cron 인프라가 이미 Python(GitHub Actions)이고 메뉴 패턴 재사용이 마찰 최소 → Python 채택
- **Notion 대신 자체 어드민 UI 유지·개선**: 운영 부담 해소라는 핵심 목적 미달로 기각

## 참고
- `docs/PRD-overhaul.md` §2.2, §4, §3 M1
- `docs/village-questions-design.md` — 같은 sync 인프라를 공유하는 신규 기능
- `docs/decisions/001-user-metadata-for-position.md` — 본 ADR로 superseded
- `WORKPLAN.md` — M1 체크리스트
