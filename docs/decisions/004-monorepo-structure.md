# 004. 모노레포 재구조화 (Turborepo + npm workspaces)

## 상태
**채택** (M0 — 구조 이전 완료)

## 날짜
2026-05-29

## 맥락
- 대대적 개편(`docs/PRD-overhaul.md`)으로 단일 앱(cg-town)에서 **다중 앱 + 공유 패키지** 구조로 확장 필요
  - `apps/town`: 현 가상 오피스 서비스
  - `apps/rookies`: 인턴 관리(루키즈) — 현재 별도 레포, M5에 합류
  - `packages/*`: Notion sync·auth·UI·Notion 래퍼 등 두 앱이 공유할 도메인 코드
- 기존: 루트에 `frontend/`(Next.js), `backend/`(FastAPI)가 평면 배치 → 공유 코드 둘 곳 없음, 루키즈 합류 경로 없음

## 결정
**Turborepo + npm workspaces** 모노레포로 전환한다.

### 도구 선택 근거
- **npm workspaces**: 기존 프론트가 이미 npm(`package-lock.json`) → lock 재생성·패키지 매니저 교체 없이 최소 마찰
- **Turborepo**: 태스크 오케스트레이션 + 캐싱(`turbo run build/dev/lint`), Vercel 친화
- pnpm은 디스크/속도 이점이 있으나 신규 설치 + lock 재생성 필요, 패키지 수가 적은 초기 단계에선 실익이 작아 보류
- **Python 백엔드는 JS workspace 밖**: `apps/town/backend`로 **위치만 이동**, turbo/npm이 묶지 않음 (자체 venv·requirements.txt 유지)

## 구조

```
cg-town/
├── package.json          # workspaces: ["apps/town/frontend", "packages/*"]
├── turbo.json            # tasks: build / dev / lint
├── apps/
│   ├── town/
│   │   ├── frontend/     # ← 기존 frontend/ (npm workspace)
│   │   └── backend/      # ← 기존 backend/ (Python, workspace 밖)
│   └── rookies/          # placeholder (M5)
└── packages/
    ├── people/   @cg-town/people   # Notion 직원 sync + 타입 (M1)
    ├── auth/     @cg-town/auth     # Supabase 래퍼
    ├── ui/       @cg-town/ui       # 디자인 시스템
    └── notion/   @cg-town/notion   # Notion API/MCP 래퍼 (M1)
```

- `tests/`, `scripts/`, `notebooks/`는 **루트 유지** (PRD M0 범위 밖 + 워크플로우 경로 보존)
- 공유 패키지는 TS 소스 직접 export(`main: src/index.ts`). 프론트가 소비 시 `next.config.js`의 `transpilePackages`에 추가 (M1 소비 시작 시점)

## 결과 / 영향

### 코드
- `git`상 `frontend/* → apps/town/frontend/*`, `backend/* → apps/town/backend/*` rename (히스토리는 `git log --follow`로 추적)
- `node_modules`는 루트로 hoist (`npm install`을 **루트에서 1회**)
- 백엔드 `venv`는 이전하지 않고 새 경로에서 재생성 (venv 내부 절대경로 때문)

### CI / 배포 (수동 갱신 필요 — 레포 밖)
- **Vercel**: 프로젝트 Root Directory `frontend` → **`apps/town/frontend`** 로 변경
- **백엔드 호스트**: 루트/시작 경로가 `backend/`를 참조했다면 `apps/town/backend`로 갱신
- **GitHub Actions**: 현 워크플로우 2개는 `frontend/`·`backend/` 경로 미참조(`tests/` 참조 + curl)라 **수정 불필요**

## 대안
- **pnpm workspaces**: 디스크/속도 우수하나 도구 교체 비용. 패키지 증가 시 재검토 여지
- **단일 레포 유지 + 디렉토리 컨벤션만**: 공유 코드 의존성 관리(버전·타입)가 수동이 되어 기각
- **앱별 멀티레포**: 루키즈 통합·공유 코드 목표에 역행하여 기각

## 참고
- `docs/PRD-overhaul.md` §2.1, §3 M0
- `WORKPLAN.md` — M0 체크리스트
