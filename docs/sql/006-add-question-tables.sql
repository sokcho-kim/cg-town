-- 006-add-question-tables.sql
-- 마을 질문 시스템 (설계: docs/village-questions-design.md)
--
-- questions:           관리자가 Notion "질문" DB에 등록 → sync로 캐시
-- question_responses:  참여자(직원) 응답 (동적, Supabase 전용)

-- ── questions: Notion 질문 DB의 캐시 ──────────────────────────────
CREATE TABLE IF NOT EXISTS questions (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  notion_page_id    text UNIQUE,                       -- Notion 행 참조 (sync 매칭 키)
  title             text NOT NULL,                     -- 질문 내용
  type              text NOT NULL DEFAULT 'text'        -- 응답 형식
                    CHECK (type IN ('text', 'single_choice', 'multi_choice', 'scale')),
  options           jsonb,                             -- choice/scale 선택지
  is_required       boolean NOT NULL DEFAULT true,     -- 소프트 알림 대상 여부
  answer_visibility text NOT NULL DEFAULT 'feed'        -- 응답이 흘러갈 곳
                    CHECK (answer_visibility IN ('profile', 'feed', 'private')),
  feed_to_npc       boolean NOT NULL DEFAULT false,    -- 공개 응답을 호비 지식으로 임베딩할지
  starts_at         timestamptz,
  deadline          timestamptz,
  sort_order        int NOT NULL DEFAULT 0,
  is_active         boolean NOT NULL DEFAULT true,
  created_at        timestamptz NOT NULL DEFAULT now()
);

-- pending 질문 조회용 (활성 + 필수 + 정렬)
CREATE INDEX IF NOT EXISTS questions_active_idx
  ON questions (is_active, is_required, sort_order);

-- ── question_responses: 참여자 응답 ──────────────────────────────
CREATE TABLE IF NOT EXISTS question_responses (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  question_id  uuid NOT NULL REFERENCES questions (id) ON DELETE CASCADE,
  user_id      uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
  answer       jsonb NOT NULL,                          -- 응답 원본 (text 또는 선택지 id 배열)
  answer_text  text,                                    -- 검색·표시·임베딩용 평문
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (question_id, user_id)                         -- 1인 1응답 (수정 가능)
);

-- 특정 질문의 응답 모아보기 / 특정 유저의 응답 조회
CREATE INDEX IF NOT EXISTS question_responses_question_idx ON question_responses (question_id);
CREATE INDEX IF NOT EXISTS question_responses_user_idx     ON question_responses (user_id);

-- ── RLS ──────────────────────────────────────────────────────────
ALTER TABLE questions          ENABLE ROW LEVEL SECURITY;
ALTER TABLE question_responses ENABLE ROW LEVEL SECURITY;

-- 질문: 인증된 유저는 활성 질문 읽기 가능 (작성/수정은 service role sync만)
CREATE POLICY "Authenticated can read active questions"
  ON questions FOR SELECT TO authenticated
  USING (is_active = true);

-- 응답: 공개(profile/feed) 응답은 인증된 유저가 읽기, private은 본인만
CREATE POLICY "Read public or own responses"
  ON question_responses FOR SELECT TO authenticated
  USING (
    user_id = auth.uid()
    OR EXISTS (
      SELECT 1 FROM questions q
      WHERE q.id = question_responses.question_id
        AND q.answer_visibility IN ('profile', 'feed')
    )
  );

-- 응답: 본인 응답만 작성·수정
CREATE POLICY "Insert own responses"
  ON question_responses FOR INSERT TO authenticated
  WITH CHECK (user_id = auth.uid());

CREATE POLICY "Update own responses"
  ON question_responses FOR UPDATE TO authenticated
  USING (user_id = auth.uid());
