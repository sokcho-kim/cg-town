# CG Town

CG Inside 사내 가상 오피스 & 직원 도감 서비스

> Phaser.js 기반 2D 멀티플레이어 오피스에서 동료를 만나고, AI NPC에게 회사 정보를 물어보세요.

---

## 주요 기능

- **가상 오피스** — Phaser.js 2D 맵에서 실시간 멀티플레이어 이동 (WebSocket)
- **직원 도감** — 부서별 직원 프로필 조회 및 편집
- **AI NPC 채팅** — RAG 기반 사내 정보 답변 (DB → RAG → 웹 검색 폴백)
- **구내식당 메뉴** — 자동 스크래핑으로 오늘의 메뉴 안내

---

## 기술 스택

| 구분 | 기술 |
|------|------|
| Frontend | Next.js 14 (App Router), Phaser.js 3, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | Python FastAPI, LangChain, OpenAI API |
| Database | Supabase (PostgreSQL + pgvector) |
| Infra | GitHub Actions (메뉴 스크래핑, NPC 상태 갱신) |

---

## 프로젝트 구조

> **모노레포** (Turborepo + npm workspaces) — `docs/decisions/004-monorepo-structure.md`

```
cg-town/                     # 모노레포 루트 (package.json workspaces + turbo.json)
├── apps/
│   ├── town/                # CG Town (현 서비스)
│   │   ├── frontend/        # Next.js 프론트엔드
│   │   │   ├── app/         #   App Router (auth / dogam / admin)
│   │   │   ├── components/  #   React 컴포넌트 (PhaserGame, NpcChat 등)
│   │   │   ├── hooks/       #   커스텀 훅 (useMultiplayer 등)
│   │   │   ├── lib/         #   유틸리티, Supabase 클라이언트, 게임 설정
│   │   │   └── public/      #   정적 에셋 (맵, 캐릭터 이미지)
│   │   └── backend/         # FastAPI 백엔드 (api / ws / rag / main.py)
│   └── rookies/             # 루키즈 (인턴 관리) — placeholder, M5 합류
│
├── packages/                # 공유 패키지 (JS workspaces)
│   ├── people/              #   직원 도메인 (Notion sync + 타입) — M1
│   ├── auth/                #   Supabase auth 래퍼
│   ├── ui/                  #   공유 디자인 시스템
│   └── notion/              #   Notion API / MCP 래퍼 — M1
│
├── docs/                    # 문서 (API 명세, 컨벤션, ADR, PRD)
├── scripts/                 # 유틸리티 스크립트 (아바타 업로드 등)
├── tests/                   # 프로토타입 (식단 스크래퍼 등)
└── notebooks/               # 학습용 노트북
```

---

## 시작하기

### 프론트엔드 (모노레포 루트에서)

```bash
npm install                         # 루트에서 1회 — workspaces 전체 설치
npm run town:dev                    # http://localhost:3000 (= turbo run dev 도 가능)
```

`.env.local`은 `apps/town/frontend/`에 둔다 (`cp apps/town/frontend/.env.local.example apps/town/frontend/.env.local`).

### 백엔드 (Python — workspace 밖)

```bash
cd apps/town/backend
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # Supabase, OpenAI 키 입력
uvicorn main:app --reload           # http://localhost:8000
```

---

## 브랜치 전략

| 브랜치 | 용도 |
|--------|------|
| `main` | 운영 (프로덕션) |
| `dev` | 개발 |

---

## 문서

- [API 명세서](./docs/api_spec.md)
- [코딩 컨벤션](./docs/convention.md)
- [셋업 가이드](./docs/SETUP-GUIDE.md)
- [아키텍처 결정 기록](./docs/decisions/)
