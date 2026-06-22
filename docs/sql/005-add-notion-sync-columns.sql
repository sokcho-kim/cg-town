-- 005-add-notion-sync-columns.sql
-- Notion 직원 마스터 sync를 위한 profiles 컬럼 추가 (ADR: docs/decisions/005)
--
-- employment_type: 고용형태 (full_time | contract | intern) — 기능 게이팅용
-- seat:            좌석 ID 또는 "row-col" 좌표 (M2 자리배치도)
-- birthday:        생일 (M3 생일 기능)
-- notion_page_id:  Notion 직원 행 ID (sync 매칭 키)
-- last_position:   마지막 위치 {x, y} (ADR 001 user_metadata 방식 대체)
-- is_active:       재직 여부 (Notion is_active=false → 비활성화, 삭제 아님)

ALTER TABLE profiles ADD COLUMN IF NOT EXISTS employment_type text DEFAULT 'full_time';
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS seat text DEFAULT '';
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS birthday date;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS notion_page_id text;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS last_position jsonb;
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS is_active boolean DEFAULT true;

-- employment_type 허용값 제약 (NPC 등 기존 행은 기본값 full_time)
ALTER TABLE profiles DROP CONSTRAINT IF EXISTS profiles_employment_type_check;
ALTER TABLE profiles ADD CONSTRAINT profiles_employment_type_check
  CHECK (employment_type IN ('full_time', 'contract', 'intern'));

-- sync 매칭 키 인덱스 (upsert 시 notion_page_id 조회)
CREATE UNIQUE INDEX IF NOT EXISTS profiles_notion_page_id_idx
  ON profiles (notion_page_id)
  WHERE notion_page_id IS NOT NULL;

-- RLS 정책은 기존 profiles 테이블 정책을 따릅니다.
-- 새 컬럼은 기존 SELECT/UPDATE 정책에 자동으로 포함됩니다.
