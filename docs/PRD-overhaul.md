# CG Town 대대적 개편 PRD

> 최종 업데이트: 2026-05-28
> 상태: 초안 (사용자 1차 승인 — M0 착수 전 재리뷰 권장)
> 작성 컨벤션: `docs/convention.md` 준수 (한국어 문서, 영어 변수명)

---

## 컨텍스트

CG Town은 현재 Phaser.js 기반 2D 가상 오피스 + AI NPC 채팅 MVP가 동작 중인 상태이다 (Supabase auth, `profiles`/`npc_chat_messages`/`cafeteria_menus` 테이블, WebSocket 멀티플레이어, RAG NPC). 그러나 다음 문제가 누적되어 대대적 개편이 필요해졌다:

1. **직원 데이터 운영 부담** — 어드민이 `app/admin/members/`에서 수동 등록·삭제. 입·퇴사 빈도 대비 비효율적
2. **사회적 상호작용 부재** — NPC 대화만 있고 *직원 간* 상호작용 수단이 없음 (채팅·커피챗·랜덤런치 등)
3. **캐릭터 정체성 부족** — 관리자가 부여하는 고정 이미지. 유저 자율성 없음
4. **온보딩 공백** — 신규 입사자에게 회사·동료 정보를 자연스럽게 전달할 통로가 없음
5. **인턴 관리 별도 레포 분산** — 루키즈(인턴 출퇴근·월차·주간업무) 레포가 분리되어 직원이 두 앱을 오감

**기대 결과**: 직원 데이터를 Notion 단일 원천으로 통합하고, 가상 오피스 위에 사회적 기능(채팅·매칭·생일·온보딩)을 얹어 *실제로 매일 들어오는* 사내 허브로 진화시킨다. 루키즈도 같은 앱 안에 흡수해 PWA로 설치 가능하게 한다.

---

## 1. 개편 범위

원본 사용자 요구 10개 항목 + 추가 2개 (PWA, 루키즈 통합).

| # | 항목 | 마일스톤 | 핵심 메커니즘 |
|---|---|---|---|
| 1 | 자리 배치도 반영 UI | M2 | Notion `seat` 컬럼 + Phaser 맵 좌표 매핑 |
| 2 | 간단한 채팅 | M3 | `docs/chat-feature-design.md` 기반: 상태메시지→근접→1:1 DM |
| 3 | 연락처 연동 | M1 (Notion sync로 흡수) | Notion 직원 DB가 곧 연락처. Hiworks 별도 연동 없음 |
| 4 | 캐릭터 커스텀 | M2 | 파츠 라이브러리 → 프리셋 조합 MVP → AI 디렉터(향후) |
| 5 | 온보딩 도움 | M4 | 위 기능들의 통합 레이어 (체크리스트·자리 안내·도감 투어) |
| 6 | 커피챗 신청 | M3 | 도감/캐릭터 클릭 → DM 라우팅 → 신청 폼 |
| 7 | 랜덤런치 | M3 | 매칭 큐 + cron + DM 알림. 매칭 풀은 자발적 참여 (opt-in) |
| 8 | 입·퇴사자 어드민 | M1 (Notion 편집으로 흡수) | **`app/admin/members/` 제거**. Notion 페이지 편집 + sync worker가 그 역할 |
| 9 | Notion MCP | M1/M3 | 세 메커니즘 분리: 직원 sync(M1) / NPC RAG(M3) / 채팅 페이지 참조(M3 후반) |
| 10 | 생일자 축하 | M3 | **본인 외** 구성원에게 알림. NPC가 진입 시 안내 + 축하 메시지 모아 보기 |
| + | 루키즈 통합 | M5 | `apps/rookies` 합류 (출퇴근/월차/주간업무) |
| + | PWA | M4 | manifest + service worker, 같은 origin 기준 |

---

## 2. 핵심 아키텍처 결정

### 2.1 모노레포 구조
- `apps/town` (cg-town), `apps/rookies` (M5 합류), `packages/*` 공유 라이브러리
- **도구 선택은 M0 착수 시 확정** (Turborepo vs pnpm workspace) — PRD 권장: **Turborepo** (Vercel 친화, 캐싱)
- 공유 패키지 후보: `packages/people` (Notion sync + 직원 타입), `packages/auth` (Supabase wrapper), `packages/ui` (디자인 시스템), `packages/notion` (MCP/API 래퍼)

### 2.2 데이터 원천 (Notion ↔ Supabase)
- **Notion = 직원 마스터** (정적 HR 데이터): 이름, 이메일, 부서, 직급, 입사일, 생일, `seat`, `employment_type`, 캐릭터 메타
- **Supabase = 운영 DB** (동적 데이터): auth, 위치, 채팅, 커피챗 매칭, 캐릭터 파츠 선택, 출퇴근(M5) 등
- **단방향 sync**: Notion → Supabase `profiles` (주기적 cron + 변경 시 webhook 트리거 검토)
- 어드민은 Notion에서 직접 편집. 우리 어드민 UI 없음

### 2.3 권한 모델
- `profiles.employment_type` (enum: `full_time` | `contract` | `intern`) + `profiles.is_admin` (boolean) **하이브리드**
- `employment_type`은 기능 게이팅용 (예: 루키즈는 `intern`만 접근)
- `is_admin`은 직교적 권한 (HR 운영자 등)

### 2.4 알림 채널
- **M3 MVP**: cg-town 내 NPC 알림 (호피가 진입 시 "오늘은 OO님 생일! 🎂" 등)
- **장기**: Teams 연동은 옵션. Webhook 방식 검토하되 *구현 부담* 인지함 (PRD에서는 TBD)
- 생일 핵심 UX: **본인 외 구성원에게** 알림 → 친목 도모. 본인에게는 NPC가 살짝 축하 정도

---

## 3. 마일스톤 (M0~M5)

> 인프라 계획서(`docs/infrastructure-plan.md`)에 이미 "Phase 0~3"이 *비용 단계*로 쓰이고 있어 **M(Milestone) 접두어**로 명명한다.

### M0 — 모노레포 재구조화 (≈1주)
- Turborepo (or pnpm workspace) 셋업
- 현 `frontend/`, `backend/` → `apps/town/{frontend,backend}` 이전
- `apps/rookies/` 빈 placeholder 생성
- `packages/` 디렉토리 골격
- CI 워크플로우 재배선 (`.github/workflows/`)

### M1 — 데이터 토대 (≈2-3주)
- **Notion DB 스키마 설계** (직원 컬럼 합의: 이름·이메일·부서·직급·입사일·생일·seat·employment_type·avatar_meta)
- `packages/people`: Notion API 클라이언트 + sync worker
- Supabase `profiles` 테이블 확장: `employment_type`, `seat`, `birthday`, `notion_page_id`
- sync 정책: 주기 cron (예: 30분) + 수동 트리거 엔드포인트
- `app/admin/members/` **제거**, `app/dogam/edit/`는 *소프트 필드*(status_message, tmi, project)만 편집 가능하게 축소
- ADR 새로 작성: "Notion 직원 마스터 + Supabase 캐시"

### M2 — 공간/정체성 (≈3-4주, 두 트랙 병렬)
- **트랙 A — 자리 배치도 (#1)**
  - 실제 사무실 좌석을 Phaser 맵에 반영 (타일 24x12 재설계 또는 확장)
  - Notion `seat` 좌표 → 캐릭터 스폰 위치
  - 빈 좌석/공용 공간 시각 구분
- **트랙 B — 캐릭터 커스텀 (#4)**
  - 파츠 라이브러리 제작 (머리/얼굴/상의/하의/액세서리 등, 64x64 그리드, 동일 포즈셋)
  - 프리셋 조합 UI (도감 편집 페이지에 추가)
  - `profiles.avatar_parts` JSONB 컬럼 추가 (선택한 파츠 ID + 색상 코드)
  - 합성 로직: 클라이언트 사이드 캔버스 또는 서버 사이드 미리 합성 (성능 보고 결정)
  - AI 디렉터 진화는 M4 이후 옵션

### M3 — 소셜 (≈4-5주)
- **채팅 (#2)** — `docs/chat-feature-design.md` 우선순위 따름
  - 1단계: 상태메시지 채팅 (글자 100자 확대 + 게임 내 입력)
  - 2단계: 인접 채팅 (거리 4타일)
  - 3단계: 1:1 DM (도감/캐릭터 클릭 → DM 패널)
  - `chat_messages` 테이블 신설
- **커피챗 (#6)**: DM 위에 "커피챗 신청" 액션. 응답·일정 기록은 `coffee_chats` 테이블
- **랜덤런치 (#7)**: 매칭 큐 (opt-in), 매주 N요일 cron으로 매칭 후 DM 알림. `lunch_matches` 테이블
- **생일 (#10)**: 매일 cron으로 당일 생일자 확인 → 호피 NPC가 *본인 외* 접속자에게 알림 + 축하 메시지 수집 UI
- **NPC RAG 확장 (#9-b)**: Notion 사내 위키 페이지 임베딩 → pgvector. 페이지 범위는 별도 합의 (TBD)

### M4 — 온보딩 + PWA (≈2-3주)
- **온보딩 (#5)**: 신규 입사자(`profiles.created_at` 기반) 진입 시 체크리스트
  - 캐릭터 만들기 → 자리 찾기 → 도감 둘러보기 → 커피챗 1건 신청
  - NPC(호피)가 단계별 안내
- **PWA**: `apps/town`에 manifest + service worker. 오프라인 fallback 페이지
- (옵션) 채팅 페이지 참조 (#9-c) — `@notion 페이지명` 멘션 기능

### M5 — 루키즈 합류 (≈ 별도 산정)
- 기존 루키즈 레포 코드를 `apps/rookies/`로 이전
- `packages/auth`, `packages/people` 공유 활용
- `employment_type === 'intern'` 게이팅
- 출퇴근·월차·주간업무 테이블 추가 (Supabase)
- PWA manifest는 `apps/town`과 분리 또는 통합 (origin 동일 시 통합 권장)

---

## 4. 데이터 모델 변경

### Notion 직원 DB (마스터 스키마)
- `name`, `email`, `department`, `position`, `joined_at`, `birthday`
- `employment_type` (Select: 정규직/계약직/인턴)
- `seat` (Text 또는 Number — 좌석 ID 또는 `"row-col"`)
- `avatar_meta` (Text 또는 Rich Text — JSON 직렬화된 파츠 선택, 또는 Supabase 측에서만 관리)
- `is_active` (Checkbox — 퇴사자 sync 제거 트리거)

### Supabase 추가/변경
- `profiles` 확장: `employment_type`, `seat`, `birthday`, `notion_page_id`, `avatar_parts JSONB`
- `chat_messages` 신설 (sender_id, receiver_id, scope, message, created_at)
- `coffee_chats` 신설 (requester_id, requestee_id, status, scheduled_at, created_at)
- `lunch_matches` 신설 (match_group_id, user_id, week, joined_at, completed)
- `birthday_messages` 신설 (target_user_id, sender_id, message, created_at)
- `wiki_embeddings` 신설 (pgvector — Notion 페이지 임베딩)

### 마이그레이션 정책
- 기존 `app/admin/members/`로 등록된 데이터 → Notion으로 1회 export 후 sync 시작
- ADR 001(user_metadata 위치 저장)은 사실상 superseded — `profiles.last_position` 컬럼으로 옮김

---

## 5. 미해결 / TBD

| 항목 | 결정 시점 |
|---|---|
| 모노레포 도구 (Turborepo vs pnpm workspace) | M0 착수 |
| Teams Webhook 연동 (생일·매칭 알림) | M3 마무리 또는 M4 |
| NPC RAG에 포함할 Notion 페이지 범위 | M3 |
| 랜덤런치 매칭 주기·풀 크기·매칭 규칙 (부서 섞기 등) | M3 |
| 채팅 메시지 보존 기간 (영구 vs 30일) | M3 |
| 캐릭터 파츠 라이브러리 디자인 리소스 (사내 디자이너 vs 외주 vs 오픈셋) | M2 착수 전 |
| AI 디렉터 도입 시점 (모델·비용 검증) | M2 이후 별도 ADR |

---

## 6. 위험 요소

- **스코프 폭발**: 12개 항목. 마일스톤 엄격히 지킬 것. M5(루키즈) 합류는 M0~M4 안정화 *이후*
- **Notion API rate limit**: 30분 sync 권장, 변경 webhook은 추가 검토. Supabase 캐시 우선
- **권한 누수**: `employment_type` 기반 게이팅을 클라이언트에서만 하면 우회 가능 — **백엔드 RLS** + 라우터 미들웨어 양쪽
- **파츠 라이브러리 초기 비용**: M2 트랙 B의 가장 큰 리스크. 디자이너 확보 또는 오픈 픽셀셋(예: LPC) 활용 검토
- **인프라 비용**: `docs/infrastructure-plan.md`의 Phase 1(유료 전환) 시점이 M3 시점에 도래할 가능성 — 동시 진행
- **PRD 자체 변경 리스크**: 본 문서는 *초안*. M0 착수 전 1회 리뷰 권장

---

## 7. 성공 지표

### 정성
- 직원의 자발적 일일 접속 (단순 출근 도장 아닌 *체류*)
- 커피챗/랜덤런치 후속 만남 비율
- 신규 입사자 온보딩 만족도

### 정량 (M3 이후 추적)
- DAU/MAU
- 일평균 직원 간 채팅 메시지 수
- 커피챗 신청 → 성사 비율
- 랜덤런치 매칭 풀 참여율
- 생일 축하 메시지 수신 평균 건수
- 자리 정보 정확도 (Notion ↔ 실제 좌석 일치율)

---

## 8. 참고 문서

- `docs/chat-feature-design.md` — 채팅 상세 설계 (M3에서 그대로 활용)
- `docs/infrastructure-plan.md` — 인프라 전환 단계 (M3 시점과 연계)
- `docs/decisions/001-user-metadata-for-position.md` — *superseded 예정* (M1에서 `profiles.last_position`으로 이전)
- `docs/convention.md` — 코딩·문서 컨벤션
- 캐릭터 ref (M2 트랙 B):
  - https://github.com/pixel-agents-hq/pixel-agents
  - `blendi-remade/sprite-sheet-creator`
  - `MaartenGr/Sprite-Generator` (원작 `zfedoran/pixel-sprite-generator`)
  - `kitao/pyxel`
