#!/usr/bin/env bash
# 헤드리스 Claude(claude -p)로 열린 agent-task 이슈를 분류하고 담당 라벨을 붙인다.
#
#   ./scripts/agent_triage.sh            # 분류 결과만 출력 (라벨 변경 없음)
#   APPLY=1 ./scripts/agent_triage.sh    # agent:* · size:* 라벨까지 붙인다
#
#   필요: gh (로그인), claude (Claude Code), python
#   이미 agent:* 라벨이 있는 이슈는 건너뛴다.
set -euo pipefail

LABEL="${LABEL:-agent-task}"
APPLY="${APPLY:-0}"
PY="$(command -v python3 || command -v python)"

numbers=$(gh issue list --state open --label "$LABEL" --limit 100 \
  --json number,labels \
  --jq '.[] | select([.labels[].name | startswith("agent:")] | any | not) | .number')

if [ -z "$numbers" ]; then
  echo "분류할 이슈가 없습니다 (label=$LABEL, agent:* 라벨 없는 열린 이슈)."
  exit 0
fi

PROMPT='너는 스프린트 분류 담당이다. 아래 GitHub 이슈를 읽고 JSON 한 줄만 출력해라. 다른 글은 쓰지 마라.
형식: {"agent":"claude|codex|copilot|human","size":"S|M|L","reason":"한 문장"}
기준:
- claude: 여러 파일(라우트+저장소+테스트)을 함께 바꾸는 백엔드 기능, 테스트 우선 구현
- copilot: 범위가 좁고 명확한 작은 수정, 문서·설정 변경
- codex: 리팩터링·보안 점검처럼 리뷰 성격이 강한 작업
- human: 요구사항이 모호하거나 설계 결정이 필요함, 또는 size 가 L
- size: S=파일 1~2개, M=3~5개, L=더 쪼개야 함'

printf "%-6s %-8s %-4s %s\n" "ISSUE" "AGENT" "SIZE" "REASON"
for n in $numbers; do
  issue=$(gh issue view "$n" --json number,title,body --jq '"#\(.number) \(.title)\n\n\(.body)"')
  raw=$(printf '%s\n\n---\n%s\n' "$PROMPT" "$issue" | claude -p --output-format text 2>/dev/null || true)

  # 응답에서 JSON 한 줄을 뽑아 필드를 꺼낸다 (실패하면 human/L)
  parsed=$(printf '%s' "$raw" | PYTHONIOENCODING=utf-8 "$PY" -c '
import json, re, sys
text = sys.stdin.read()
m = re.search(r"\{.*\}", text, re.S)
try:
    d = json.loads(m.group(0)) if m else {}
except ValueError:
    d = {}
agent = d.get("agent") if d.get("agent") in ("claude", "codex", "copilot", "human") else "human"
size = d.get("size") if d.get("size") in ("S", "M", "L") else "L"
reason = str(d.get("reason") or "분류 실패 - 사람이 확인").replace("\t", " ")
print(agent, size, reason, sep="\t")
')
  IFS=$'\t' read -r agent size reason <<<"$parsed"
  printf "%-6s %-8s %-4s %s\n" "#$n" "$agent" "$size" "$reason"

  if [ "$APPLY" = "1" ]; then
    gh label create "agent:$agent" --force >/dev/null 2>&1 || true
    gh label create "size:$size" --force >/dev/null 2>&1 || true
    gh issue edit "$n" --add-label "agent:$agent,size:$size" >/dev/null
    gh issue comment "$n" --body "🤖 triage: **agent:$agent**, **size:$size** — $reason" >/dev/null
  fi
done

[ "$APPLY" = "1" ] || echo -e "\n(미리보기) 라벨을 붙이려면: APPLY=1 ./scripts/agent_triage.sh"
