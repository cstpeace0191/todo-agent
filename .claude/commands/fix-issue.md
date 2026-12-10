---
description: GitHub 이슈를 읽고 테스트 우선으로 구현한 뒤 draft PR 을 만든다
argument-hint: <이슈 번호>
---

GitHub 이슈 #$ARGUMENTS 를 처리한다. CLAUDE.md 의 작업 규칙을 따른다.

1. `gh issue view $ARGUMENTS` 로 이슈 본문과 수용 기준(Acceptance criteria)을 읽는다
2. 바꿀 파일과 테스트 계획을 짧게 보여 주고 **내 승인을 기다린다**
3. 승인 후 `feat/$ARGUMENTS-<짧은-설명>` 브랜치를 만든다
4. 수용 기준마다 실패하는 테스트를 `backend/spec/` 에 먼저 쓰고
   `cd backend && uv run --no-sync pytest -q` 로 **실패를 확인**한다 (몇 개가 실패했는지 기록)
5. 테스트가 통과할 때까지 최소한으로 구현한다. 관련 없는 코드는 건드리지 않는다
6. 전체 테스트를 다시 돌리고, 바꾼 파이썬 파일만 `uv run --no-sync ruff check <파일...>` 로 검사한다
7. Conventional Commits 형식으로 커밋하고 push 한다
8. `gh pr create --draft` 로 PR 을 만든다. 본문은 `.github/pull_request_template.md` 형식을 채운다
   - `Closes #$ARGUMENTS`
   - **Verification**: 4단계(실패)와 6단계(통과)의 실제 명령과 결과 숫자
9. 마지막에 PR URL 을 알려 준다
