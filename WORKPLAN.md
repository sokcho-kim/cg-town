# CG Town 작업 계획

> 최종 업데이트: 2026-05-28 — 대대적 개편 PRD(`docs/PRD-overhaul.md`) 기준으로 재구성

## 완료된 작업 (개편 이전)
- [x] 프로젝트 세팅 및 실행 (Next.js + FastAPI + Supabase)
- [x] 백엔드 JWT 인증 미들웨어 (api/deps.py, api/router.py)
- [x] WebSocket 실시간 멀티플레이어 (ws/manager.py, ws/endpoint.py)
- [x] 프론트엔드 멀티플레이어 훅 (useMultiplayer.ts, RemoteCharacter.tsx)
- [x] 타일 기반 그리드 이동 시스템 (64px 타일, 24x12 그리드)
- [x] 랜덤 스폰 + 충돌 감지 (서버사이드)
- [x] 캐릭터 이름 표시
- [x] 대표님 계정 생성 (psc@ihopper.co.kr / CgTown2026@ / 박선춘)
- [x] 마지막 방향 포즈 유지 (키 떼도 방향 유지)
- [x] Space키 → default 포즈 전환
- [x] 위치 저장/복원 (user_metadata 사용, ADR: docs/decisions/001 — *M1에서 profiles.last_position 컬럼으로 이전 예정*)
- [x] 비밀번호 재설정 기능 (/auth/reset-password)
- [x] **Phaser.js 마이그레이션** (ADR: docs/decisions/003)
  - [x] Phaser 설치 및 PhaserGame 브릿지 컴포넌트
  - [x] EventBus 통신 (React ↔ Phaser)
  - [x] 로컬 플레이어 키보드 이동
  - [x] 원격 플레이어 Tween 보간 (부드러운 이동)
  - [x] 연결 상태 UI 오버레이
- [x] `profiles` 테이블 + 부서/직급 + status_message + npc_chat_messages 테이블 (auth만 쓰는 게 아님)
- [x] `app/dogam/` 도감 페이지 + 편집
- [x] `app/admin/members/` 어드민 직원 CRUD (*M1에서 제거 예정*)
- [x] NPC RAG 시스템 (langchain + pgvector + tag/db 쿼리 + chain)
- [x] 메뉴 스크래핑 + NPC 상태메시지 갱신 (GitHub Actions cron)

---

## 개편 마일스톤 (PRD 기반)

> 상세는 `docs/PRD-overhaul.md` 참고. 아래는 실행 단위 체크리스트.

### M0 — 모노레포 재구조화 ✅ (2026-05-29)
- [x] **Turborepo + npm workspaces** 선택 및 셋업 (lock 재생성 없이 최소 마찰 — ADR 004)
- [x] `frontend/` → `apps/town/frontend/` 이전
- [x] `backend/` → `apps/town/backend/` 이전
- [x] `apps/rookies/` placeholder 생성
- [x] `packages/{people,auth,ui,notion}` 디렉토리 골격 (`@cg-town/*`)
- [x] `.github/workflows/` 점검 — `frontend/`·`backend/` 경로 미참조라 **수정 불필요**
- [x] M0 ADR 작성 (`docs/decisions/004-monorepo-structure.md`)
- [ ] **(수동·레포 밖)** Vercel Root Directory `frontend` → `apps/town/frontend`
- [ ] **(수동·레포 밖)** 백엔드 호스트 시작 경로 `apps/town/backend` 확인

### M1 — 데이터 토대
> 진행(2026-06-22): 백엔드 토대 완료. sync는 Python 백엔드(`lib/notion.py`, `api/people_router.py`)에서 실행 — `packages/notion`(TS)은 향후 프론트 공유타입용으로 유보(ADR 005).
> **Notion DB 생성 완료(2026-06-22)** — "CG Town 운영" 대시보드(page `3871847f058f818eb173d7ae0886c2c0`) 하위:
>   - 직원 DB id `a9d7d8578e9c4d6c897bf8e9f42979ab` → `NOTION_EMPLOYEE_DB_ID`
>   - 질문 DB id `fb6a64e14330479694b2a9fce7b96feb` → `NOTION_QUESTION_DB_ID`
>   - 샘플 행 입력됨(직원 박선춘·지민 / 질문 2개). 속성명 = 코드 `EMP_PROP`/`QUESTION_PROP`.
>
> **▶ 내일 할 일 (순서대로)**
>   1. Notion 내부 통합 생성(notion.so/profile/integrations) → `NOTION_TOKEN`, "CG Town 운영" 페이지를 통합에 공유 *(MCP OAuth와 별개, 손수 해야 함)*
>   2. 시크릿 3개 등록: `NOTION_TOKEN`·`NOTION_EMPLOYEE_DB_ID`·`NOTION_QUESTION_DB_ID` (백엔드 호스트 + GitHub Actions secrets)
>   3. Supabase에 `docs/sql/005`·`006` 적용
>   4. sync 검증: `POST /api/people/sync` → 박선춘·지민 profile 업데이트 + 질문 2개 동기화 확인
>   5. (검증 후·파괴적) admin/members 데이터 Notion export → `app/admin/members/` 제거 → `app/dogam/edit/` 축소
- [x] Notion 직원 DB 스키마 합의 (ADR 005 + 설계 문서) — `avatar_meta`는 M2 트랙B로 이연
- [x] Notion API 클라이언트 (백엔드 `lib/notion.py` — 직원 + 질문 DB 조회)
- [x] 직원 sync worker (`api/people_router.py` `POST /api/people/sync` + Actions cron + `workflow_dispatch` 수동 트리거)
- [x] Supabase 마이그레이션: `profiles`에 `employment_type`, `seat`, `birthday`, `notion_page_id`, `last_position`, `is_active` 추가 (`docs/sql/005`)
- [ ] 기존 admin/members 데이터를 Notion으로 1회 export *(Notion DB 생성 후)*
- [ ] `app/admin/members/` 제거 *(파괴적 — sync 검증 후)*
- [ ] `app/dogam/edit/` 축소 — 소프트 필드(status_message, tmi, project)만 편집 *(파괴적 — 이후)*
- [x] ADR: "Notion 직원 마스터 + Supabase 캐시" (`docs/decisions/005`)
- [x] **(신규 기능 토대)** sync worker 일반화 — 직원 DB + Notion "질문" DB 동시 처리
- [x] **(신규 기능 토대)** `questions` / `question_responses` 테이블(`docs/sql/006`) + `pending`/`answer` API (`api/questions_router.py`)

### 마을 질문 시스템 (동물의 숲 무드 — M1 토대 → M3/M4 확장)
> 상세: `docs/village-questions-design.md`. 관리자가 Notion에 질문 등록 → 호비가 접속자에게 말 걸어 응답 수집 → 도감/피드/NPC 학습으로 환류. 소프트 알림(강제 아님).
- [ ] **M1**: Notion "질문" DB sync, `questions`/`question_responses` 테이블, `GET /api/questions/pending` + `POST /api/questions/{id}/answer`
- [ ] **M3**: 호비 말 걸기 전달 UX(프론트), 마을 피드, `feed_to_npc` 응답 임베딩 환류
- [ ] **M4**: 신규 입사자 첫 질문 세트 → 온보딩 체크리스트 연결

### M2 — 공간/정체성 (트랙 A·B 병렬)
**트랙 A — 자리 배치도 (#1)**
- [ ] 실제 사무실 좌석 매핑 합의 (Notion `seat` 좌표 규약)
- [ ] Phaser 맵 재설계 (타일 그리드 확장 또는 재구성)
- [ ] Notion `seat` → 캐릭터 스폰 위치 적용
- [ ] 빈 좌석/공용 공간 시각 구분

**트랙 B — 캐릭터 커스텀 (#4)**
- [ ] 파츠 라이브러리 리소스 확보 (사내/외주/오픈셋 결정)
- [ ] 64x64 그리드 + 통일 포즈셋으로 파츠 제작
- [ ] `profiles.avatar_parts JSONB` 컬럼 + 마이그레이션
- [ ] 도감 편집 페이지에 프리셋 조합 UI 추가
- [ ] 합성 로직 (클라이언트 캔버스 또는 서버 사이드)
- [ ] 기존 React/Phaser 개별 이미지 캐릭터 → 파츠 합성으로 전환

### M3 — 소셜
**채팅 (#2)** — `docs/chat-feature-design.md` 따름
- [ ] 1단계: 상태메시지 채팅 (글자 100자 + 게임 내 입력 + WS broadcast)
- [ ] 2단계: 인접 채팅 (4타일 거리 필터)
- [ ] 3단계: 1:1 DM (도감/캐릭터 클릭 → DM 패널)
- [ ] `chat_messages` 테이블 신설 + 보존 기간 정책

**커피챗 (#6)**
- [ ] `coffee_chats` 테이블
- [ ] DM 위 "커피챗 신청" 액션
- [ ] 일정 협의 UI

**랜덤런치 (#7)**
- [ ] `lunch_matches` 테이블
- [ ] opt-in 큐 UI
- [ ] 매주 cron 매칭 로직 (부서 섞기 등 규칙 합의)
- [ ] DM 알림

**생일 (#10)**
- [ ] 매일 cron으로 당일 생일자 확인
- [ ] 호피 NPC가 *본인 외* 접속자에게 알림
- [ ] `birthday_messages` 테이블 + 축하 메시지 수집 UI

**NPC RAG 확장 (#9-b)**
- [ ] `wiki_embeddings` 테이블 (pgvector)
- [ ] Notion 페이지 임베딩 파이프라인
- [ ] RAG 검색 통합 (페이지 범위 합의)

### M4 — 온보딩 + PWA
- [ ] 신규 입사자 체크리스트 (캐릭터 만들기 → 자리 찾기 → 도감 → 커피챗 1건)
- [ ] 호피 NPC 온보딩 가이드 대화
- [ ] PWA manifest + service worker
- [ ] 오프라인 fallback 페이지
- [ ] (옵션) `@notion 페이지명` 채팅 멘션

### 식단 시스템 개편 (B-soft 트랙 — M3와 함께 또는 그 전 어느 때나)
> 배경: 현재 VLM 프롬프트에 식당 이름·가격이 박혀 있어 식당 정책이 바뀔 때마다 코드 수정 필요. 또한 같은 메뉴판 이미지에 있는 *다른 3개 식당* 메뉴를 활용 못 함.
> 응급 패치(2026-05-29): "고고런치" + "7,000원"으로 임시 교체 완료. 근본 개편은 아래로.
- [ ] `tests/cafeteria-menu-scraper/config.py` 식당 메타데이터를 JSON으로 분리 (`cafeterias.json`)
  - 이름·가격·이미지 내 위치(top-left 등)·`is_primary` 플래그
- [ ] VLM 프롬프트를 *4개 식당 모두 추출* 모드로 전환 + `_crop_top_left` 제거 (또는 옵션화)
- [ ] `cafeteria_menus` 스키마 확장: `restaurant_name` 컬럼 추가, 식당별 row 저장
- [ ] `backend/api/menu_router.py` upsert 키를 (post_title, restaurant_name)으로
- [ ] `_update_npc_status`는 `is_primary=true`인 식당 기준으로 유지
- [ ] `_update_knowledge_base`는 전 식당 메뉴를 합성해 RAG 지식문서에 저장 → NPC가 "오늘 OO식당 뭐야?"에 답변 가능
- [ ] 식당 이름·가격 변경 시 `cafeterias.json`만 수정 (PR 없이 가능하도록 환경변수 또는 Notion 연동도 고려)
- [ ] (옵션, 후속) M3 도감/메인 UI에 식당 탭 노출 — B-hard 전환

### M5 — 루키즈 합류 (별도 산정)
- [ ] 루키즈 레포 코드 → `apps/rookies/`
- [ ] `packages/{auth,people}` 공유 활용
- [ ] `employment_type === 'intern'` 게이팅
- [ ] 출퇴근·월차·주간업무 테이블 (Supabase)
- [ ] PWA 통합 (origin 동일 시)

---

## 미해결 / TBD (PRD §5 참조)
- 모노레포 도구 — M0 착수
- Teams Webhook — M3/M4 검토
- NPC RAG 페이지 범위 — M3
- 랜덤런치 매칭 규칙 — M3
- 채팅 메시지 보존 기간 — M3
- 파츠 라이브러리 리소스 — M2 착수 전
- AI 디렉터 도입 — M2 이후 별도 ADR

---

## 기술 메모
- 포트: 백엔드 8000, 프론트엔드 3000
- WS 인증 실패(4001) 시 재연결 안 하도록 수정 완료
- Supabase: anon key + (sync worker용) service role key 필요 — M1 시점에 확보

### Phaser 관련
- **임포트**: `import * as Phaser from 'phaser'` (default export 없음)
- **SSR 비활성화**: `dynamic(() => import(...), { ssr: false })`
- **게임 설정**: 1536x768 (24x12 그리드, 64px 타일) — M2 트랙 A에서 재검토
- **보간**: Phaser.Tweens 사용 (150ms duration)

### 주요 파일 구조 (현행, M0에서 이동 예정)
```
frontend/
├── components/PhaserGame.tsx    # Phaser 게임 + MainScene
├── lib/EventBus.ts              # React ↔ Phaser 통신
├── lib/gameConfig.ts            # 타일/그리드 설정
├── hooks/useMultiplayer.ts      # WebSocket 멀티플레이어
└── app/page.tsx                 # 메인 (dynamic import)
```

### ADR 문서
- `docs/decisions/001-user-metadata-for-position.md` — 위치 저장 방식 (M1에서 superseded 예정)
- `docs/decisions/002-responsive-game-scale.md` — 반응형 스케일 (deprecated)
- `docs/decisions/003-phaser-migration-plan.md` — Phaser 마이그레이션
- `docs/decisions/004-monorepo-structure.md` — *M0에서 작성 예정*

### 보류 (낮은 우선순위)
- 45도 포즈
- 기존 React 캐릭터 컴포넌트 잔재 정리 (M0 또는 M2 정리 시 함께)
