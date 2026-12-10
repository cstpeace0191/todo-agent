# AGENTS.md — Todo-Agent 에이전트 공통 규칙 (단일 원본)

> Claude Code · Codex · Copilot · Antigravity 등 **모든 코딩 에이전트**가 읽는 규칙이다.
> 에이전트별 파일(CLAUDE.md 등)에는 규칙을 복사하지 말고 이 파일을 import 한다.

## 프로젝트 개요
- `backend/`: FastAPI (Python 3.14). 라우트 `src/routes/`, 모델 `src/models.py`, 저장소 `src/persistence/`
- 저장소: 기본 SQLite, `POSTGRES_HOST` 가 있으면 PostgreSQL. 저장소 함수를 바꾸면 `sqlite.py` 와 `postgres.py` 를 **함께** 고친다
- `src/ai/`: Google ADK + LiteLLM 기반 분류·브리핑. 테스트에서는 항상 mock 한다
- `client/`: React + Vite + TypeScript. `backend/src/static/` 은 빌드 산출물이므로 직접 고치지 않는다

## 설정 · 테스트
```bash
cd backend
uv venv && uv pip install -r requirements.txt   # uv sync 는 쓰지 않는다 (pytest 가 지워짐)
uv run --no-sync pytest -q                      # 또는: python -m pytest -q
uv run --no-sync ruff check <바꾼 파일.py>      # 바꾼 파일만 (기존 코드는 아직 ruff 를 다 통과하지 못함)
```

## 작업 규칙
1. **테스트 먼저**: 실패하는 테스트를 `backend/spec/` 에 쓰고 실패를 확인한 뒤 구현한다
2. 입력 검증은 `models.py` 의 Pydantic 모델·`Literal` 타입으로 한다 (잘못된 값 → 422, 없는 항목 → 404)
3. SQL 은 반드시 파라미터 바인딩(`?`, `$1`)을 쓴다. 문자열 결합 금지
4. **한 PR = 한 이슈**. 관련 없는 리팩터링·포맷 변경 금지
5. 브랜치 `feat/<이슈번호>-<설명>`, 커밋은 Conventional Commits
6. PR 본문: `Closes #<번호>`, **Verification**(실행한 명령과 결과), **Agent**(작성 주체)
7. 에이전트가 작성한 커밋에는 트레일러를 붙인다
   - `Co-authored-by: <에이전트> <noreply 주소>` 또는 `Assisted-by: <도구 이름>`
8. `.env` 와 비밀 값은 읽지도 커밋하지도 않는다. 머지·force push 는 사람만 한다

## Review guidelines
리뷰 에이전트(Codex `@codex review`, Claude 자동 리뷰 등)는 아래 기준으로 **P0 · P1 만** 보고한다.
- **P0**: 데이터 손실·보안(SQL 인젝션, 비밀 값 노출, 프롬프트 인젝션으로 인한 도구 오용), 기존 API 계약 파괴
- **P1**: 테스트 없는 동작 변경, 404/422 처리 누락, sqlite/postgres 한쪽만 수정, 이슈 범위 밖 변경
- 스타일·네이밍 같은 사소한 지적은 하지 않는다
- `src/ai/` 변경은 사용자 입력이 프롬프트로 들어가는 경로를 특히 확인한다
