#!/usr/bin/env python3
"""주체(에이전트)별 PR 병합률 · 리뷰 시간 · 수정 요청 수를 계산해 Markdown 리포트로 출력한다.

    gh pr list --state all --limit 500 \
      --json number,author,headRefName,state,createdAt,mergedAt,labels,reviews > prs.json
    python measure.py prs.json > report.md
    python measure.py prs.json --since 2026-12-01      # 기간 제한

표준 라이브러리만 쓴다.

주체 판별 순서: agent:* 라벨 → 작성자(봇) → 브랜치 접두사(claude/ codex/ copilot/) → human
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone

AGENTS = ("claude", "codex", "copilot", "antigravity", "human")


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def hours(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    return (end - start).total_seconds() / 3600


def agent_of(pr: dict) -> str:
    for label in pr.get("labels") or []:
        name = (label.get("name") or "").lower()
        if name.startswith("agent:"):
            return name.split(":", 1)[1] or "human"

    author = pr.get("author") or {}
    login = (author.get("login") or "").lower()
    branch = (pr.get("headRefName") or "").lower()
    if "copilot" in login or branch.startswith("copilot/"):
        return "copilot"
    if "codex" in login or branch.startswith("codex/"):
        return "codex"
    if login.startswith("claude") or branch.startswith("claude/"):
        return "claude"
    return "human"


def review_stats(pr: dict) -> tuple[float | None, int, int]:
    """(첫 리뷰까지 걸린 시간[h], 수정 요청 수, 사람 리뷰 수). PR 작성자 본인의 리뷰는 제외."""
    created = parse_time(pr.get("createdAt"))
    author = ((pr.get("author") or {}).get("login") or "").lower()
    first = None
    changes_requested = 0
    human_reviews = 0
    for r in pr.get("reviews") or []:
        reviewer = ((r.get("author") or {}).get("login") or "").lower()
        if reviewer == author:
            continue
        submitted = parse_time(r.get("submittedAt"))
        if submitted and (first is None or submitted < first):
            first = submitted
        if r.get("state") == "CHANGES_REQUESTED":
            changes_requested += 1
        if not any(bot in reviewer for bot in ("[bot]", "claude", "codex", "copilot")):
            human_reviews += 1
    return hours(created, first), changes_requested, human_reviews


def median(values: list[float]) -> str:
    return f"{statistics.median(values):.1f}" if values else "-"


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "-"


def build_report(prs: list[dict], since: datetime | None) -> str:
    if since:
        prs = [p for p in prs if (parse_time(p.get("createdAt")) or since) >= since]

    rows = defaultdict(lambda: {
        "total": 0, "merged": 0, "closed": 0, "open": 0,
        "merge_h": [], "review_h": [], "changes": 0, "no_review_merged": 0,
    })
    detail = []
    for pr in sorted(prs, key=lambda p: p.get("number", 0)):
        agent = agent_of(pr)
        state = (pr.get("state") or "").upper()
        created = parse_time(pr.get("createdAt"))
        merged_at = parse_time(pr.get("mergedAt"))
        first_review_h, changes, human_reviews = review_stats(pr)

        row = rows[agent]
        row["total"] += 1
        if state == "MERGED" or merged_at:
            row["merged"] += 1
            merge_h = hours(created, merged_at)
            if merge_h is not None:
                row["merge_h"].append(merge_h)
            if human_reviews == 0:
                row["no_review_merged"] += 1
        elif state == "CLOSED":
            row["closed"] += 1
        else:
            row["open"] += 1
        if first_review_h is not None:
            row["review_h"].append(first_review_h)
        row["changes"] += changes

        detail.append((pr.get("number"), agent, state.lower(), pr.get("headRefName") or "",
                       f"{first_review_h:.1f}" if first_review_h is not None else "-",
                       changes,
                       f"{hours(created, merged_at):.1f}" if merged_at else "-"))

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [
        "# Sprint PR 리포트 — 주체별 병합률 · 리뷰 부담",
        "",
        f"- 생성: {now}  |  대상 PR: {len(prs)}건" + (f"  |  기간: {since.date()} 이후" if since else ""),
        "- **병합률** = merged / (merged + closed) — 아직 열린 PR 은 분모에서 뺀다",
        "- **수정 요청** = 리뷰 상태가 CHANGES_REQUESTED 인 횟수 (사람이 떠안은 리뷰 부담)",
        "",
        "## 주체별 요약",
        "",
        "| 주체 | PR | merged | closed | open | 병합률 | 첫 리뷰까지(h, 중앙값) | 머지까지(h, 중앙값) | 수정 요청 | PR당 수정 요청 | 사람 리뷰 없이 머지 |",
        "|------|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    order = [a for a in AGENTS if a in rows] + sorted(a for a in rows if a not in AGENTS)
    for agent in order:
        r = rows[agent]
        decided = r["merged"] + r["closed"]
        per_pr = f"{r['changes'] / r['total']:.2f}" if r["total"] else "-"
        out.append(
            f"| {agent} | {r['total']} | {r['merged']} | {r['closed']} | {r['open']} | "
            f"{pct(r['merged'], decided)} | {median(r['review_h'])} | {median(r['merge_h'])} | "
            f"{r['changes']} | {per_pr} | {r['no_review_merged']} |"
        )

    out += [
        "",
        "## PR 상세",
        "",
        "| # | 주체 | 상태 | 브랜치 | 첫 리뷰(h) | 수정 요청 | 머지까지(h) |",
        "|---:|------|------|--------|---:|---:|---:|",
    ]
    for number, agent, state, branch, review_h, changes, merge_h in detail:
        out.append(f"| {number} | {agent} | {state} | `{branch}` | {review_h} | {changes} | {merge_h} |")

    small = [a for a in order if rows[a]["merged"] + rows[a]["closed"] < 5]
    out += [
        "",
        "## 해석 시 주의",
        "",
        "- 병합률만 보지 말고 **수정 요청 수**와 **리뷰 시간**을 함께 본다 (리뷰 부담이 큰 PR 은 병합돼도 비용이 크다)",
        "- 이슈 크기가 주체마다 다르면 비교가 왜곡된다 — size:* 라벨이 비슷한 PR 끼리 비교한다",
        "- '사람 리뷰 없이 머지' 가 0 이 아니면 게이트(CODEOWNERS · 브랜치 보호)를 점검한다",
    ]
    if small:
        out.append(f"- 결정된 PR 이 5건 미만인 주체({', '.join(small)})는 표본이 작아 병합률을 일반화하기 어렵다")
    out += [
        "",
        "## 회고 → 규칙 파일 PR",
        "",
        "- 수정 요청이 반복된 이유 Top 3:",
        "- AGENTS.md 에 추가할 규칙:",
        "- 다음 스프린트에서 바꿀 배정 기준:",
        "",
    ]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="주체별 PR 병합률 · 리뷰 부담 리포트")
    parser.add_argument("prs_json", help="gh pr list --json ... 결과 파일")
    parser.add_argument("--since", help="이 날짜(YYYY-MM-DD) 이후 생성된 PR 만")
    args = parser.parse_args(argv)

    with open(args.prs_json, encoding="utf-8-sig") as f:
        prs = json.load(f)
    since = datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc) if args.since else None

    # Windows 에서 `> report.md` 로 리다이렉트해도 UTF-8 로 저장되도록
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(build_report(prs, since))
    return 0


if __name__ == "__main__":
    sys.exit(main())
