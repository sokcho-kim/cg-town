# 마을 질문 시스템 설계 (Village Questions)

> 최종 업데이트: 2026-06-22
> 상태: 확정 설계 (사용자 결정 반영) — 구현은 M1 인프라 위에서 시작
> 컨벤션: `docs/convention.md` 준수 (한국어 문서, 영어 식별자)

---

## 1. 개요

동물의 숲(Animal Crossing) 무드의 **참여형 질문 기능**. 관리자가 질문을 등록하면,
캐릭터를 가진 참여자(직원)가 호비(NPC)의 말 걸기를 통해 답하고, 그 답이 세 곳으로 흘러간다.

- **무엇이 아니다**: 호비가 사내 정보를 답하는 NPC RAG Q&A(별개 기능)와 다르다. 여기서는 **참여자가 답하는 쪽**이다.
- **무엇이다**: 관리자 질문 → 참여자 필수(소프트) 응답 → 도감/피드/NPC 학습으로 환류.

---

## 2. 핵심 결정 (사용자 합의)

| 항목 | 결정 | 비고 |
|---|---|---|
| 답변 용도 | ① 도감/프로필 공개 ② 게임 내 피드/게시판 ③ 호비 NPC 학습 | 질문별로 어디로 보낼지 지정 |
| 강제 수준 | **소프트 알림** | 안 해도 플레이 가능, 호비가 접속 시 계속 상기 |
| 전달 UX | **호비 NPC가 말 걸기** | 기존 NPC 대화 UI 재활용 |
| 질문 작성 창구 | **Notion "질문" DB** | 직원 DB 옆, 같은 sync worker가 읽음 (M1 인프라 재활용) |
| 응답 저장 | **Supabase 전용** | 동적 데이터, Notion으로 안 올림 |

> 작성 창구는 "Notion=마스터, 인앱 어드민 제거" 원칙과 일관되게 Notion으로 잡음.
> 인앱 질문 작성 패널이 필요해지면 별도 ADR로 전환.

---

## 3. 데이터 모델

### Notion "질문" DB (마스터)
| property | Notion 타입 | 매핑 |
|---|---|---|
| `title` | Title | 질문 내용 |
| `type` | Select (`text`/`single_choice`/`multi_choice`/`scale`) | 응답 형식 |
| `options` | Rich Text (JSON) | choice/scale 선택지 |
| `is_required` | Checkbox | 소프트 알림 대상 여부 |
| `answer_visibility` | Select (`profile`/`feed`/`private`) | 응답이 흘러갈 곳 |
| `feed_to_npc` | Checkbox | 공개 응답을 호비 지식으로 임베딩할지 |
| `starts_at` / `deadline` | Date | 노출 기간 (선택) |
| `is_active` | Checkbox | sync 노출/제거 트리거 |
| `sort_order` | Number | 표시 순서 |

### Supabase 테이블 (신규)

**`questions`** — Notion 질문 DB의 캐시
- `id` uuid PK
- `notion_page_id` text UNIQUE — Notion 행 참조
- `title` text — 질문 내용
- `type` text CHECK (`text`|`single_choice`|`multi_choice`|`scale`)
- `options` jsonb — 선택지
- `is_required` boolean DEFAULT true
- `answer_visibility` text CHECK (`profile`|`feed`|`private`) DEFAULT `feed`
- `feed_to_npc` boolean DEFAULT false
- `starts_at` timestamptz NULL, `deadline` timestamptz NULL
- `is_active` boolean DEFAULT true
- `sort_order` int DEFAULT 0
- `created_at` timestamptz DEFAULT now()

**`question_responses`** — 참여자 응답 (동적)
- `id` uuid PK
- `question_id` uuid FK → questions(id)
- `user_id` uuid FK → profiles(id)
- `answer` jsonb — 응답 원본 (text 또는 선택지 id 배열)
- `answer_text` text — 검색·표시·임베딩용 평문
- `created_at` / `updated_at` timestamptz
- UNIQUE (`question_id`, `user_id`) — 1인 1응답 (수정 가능)

---

## 4. 강제 로직 (소프트 알림)

1. 참여자 접속 시 프론트가 `GET /api/questions/pending` 호출
   - 조건: `is_active` AND `is_required` AND (deadline 없음 OR 미경과) AND 해당 user의 응답 없음
2. pending이 있으면:
   - 호비가 다가와 대화창으로 질문 (NPC 대화 큐)
   - UI에 미응답 배지 표시
3. 응답: `POST /api/questions/{id}/answer` (upsert)
4. 안 해도 차단 없음 — 다음 접속에 다시 상기

---

## 5. 응답 환류 (3개 싱크)

| 싱크 | 트리거 | 동작 |
|---|---|---|
| **도감/프로필** | `answer_visibility='profile'` | 도감 페이지에 "질문 답변" 섹션으로 공개 |
| **마을 피드** | `answer_visibility='feed'` | 게임 내 게시판/피드에 시간순 노출 (공개 응답) |
| **호비 NPC 학습** | `feed_to_npc=true` | 공개 응답을 `embed_and_store_document`로 임베딩 → 호비가 참조 |

> 프라이버시: `private` 응답은 도감·피드·NPC 어디에도 노출하지 않고 관리자 집계용으로만.
> NPC 임베딩은 공개(`profile`/`feed`) 응답에 한함.

---

## 6. 마일스톤 배치

이 기능은 단일 마일스톤이 아니라 M1 인프라 위에 세로 슬라이스로 쌓는다.

- **M1 (토대)** — Notion sync worker 일반화(직원 + 질문 DB), `questions`/`question_responses` 테이블, `GET /api/questions/pending` + `POST /api/questions/{id}/answer`
- **M3 인접 (소셜)** — 호비 말 걸기 전달 UX(프론트), 마을 피드, NPC 임베딩 환류
- **M4 인접 (온보딩)** — 신규 입사자 첫 질문 세트(자기소개 등)를 온보딩 체크리스트에 연결

---

## 7. 미해결 / TBD

| 항목 | 결정 시점 |
|---|---|
| audience 타게팅 (전체/부서/employment_type) — 초기엔 `all` 고정 | 필요 시 |
| 응답 공개 토글 (참여자가 개별 응답 비공개 선택 가능 여부) | M3 |
| 피드 보존 기간 / 페이지네이션 | M3 |
| 질문 작성 창구 Notion vs 인앱 패널 재검토 | 운영 후 |
| 호비 말 걸기 빈도·쿨다운 (스팸 방지) | M3 전달 UX 구현 시 |

---

## 8. 참고

- `docs/PRD-overhaul.md` — 전체 개편 PRD (#5 온보딩, #2 채팅, #9 NPC RAG와 인접)
- `docs/decisions/005-notion-employee-master.md` — Notion sync 인프라 (이 기능이 올라타는 토대)
- `docs/chat-feature-design.md` — 채팅 설계 (피드/대화 UI 참고)
