#!/usr/bin/env python3
"""report.py — Generate evaluation report from LLM Semantic eval results."""
import json, argparse
from collections import Counter, defaultdict


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="eval_results.json")
    parser.add_argument("--output", default="report.md")
    parser.add_argument("--geval", default=None, help="Optional GEval results for comparison")
    args = parser.parse_args()

    results = json.load(open(args.data))
    n = len(results)
    n_ev = sum(1 for r in results if r["llm_pass"] is not None)
    n_pass = sum(1 for r in results if r["llm_pass"] is True)
    n_fail = sum(1 for r in results if r["llm_pass"] is False)

    lines = []
    lines.append("# LLM Semantic Action Evaluation Report")
    lines.append("")
    lines.append(f"- **Turns evaluated:** {n} ({n_ev} with LLM verdict)")
    lines.append(f"- **Pass rate:** {n_pass}/{n_ev} ({100*n_pass/max(n_ev,1):.1f}%)")
    lines.append("")

    # By user_goal
    lines.append("## By User Goal")
    lines.append("")
    lines.append("| User Goal | Turns | LLM Pass | Rate |")
    lines.append("|---|---|---|---|")
    for goal in ["GENERATE", "EDIT", "QUERY", "CONFIRM", "OTHER"]:
        sub = [r for r in results if r.get("user_goal") == goal or r.get("intent") == goal]
        if sub:
            sp = sum(1 for r in sub if r["llm_pass"] is True)
            se = sum(1 for r in sub if r["llm_pass"] is not None)
            lines.append(f"| {goal} | {len(sub)} | {sp}/{se} | {100*sp/max(se,1):.1f}% |")
    lines.append("")

    # By current_action
    lines.append("## By Current Action")
    lines.append("")
    lines.append("| Current Action | Turns | LLM Pass | Rate |")
    lines.append("|---|---|---|---|")
    for act in ["SEARCH", "CLARIFY", "GENERATE", "EDIT", "IDLE"]:
        sub = [r for r in results if r.get("current_action") == act or r.get("phase") == act]
        if sub:
            sp = sum(1 for r in sub if r["llm_pass"] is True)
            se = sum(1 for r in sub if r["llm_pass"] is not None)
            lines.append(f"| {act} | {len(sub)} | {sp}/{se} | {100*sp/max(se,1):.1f}% |")
    lines.append("")

    # Cross: user_goal × current_action
    lines.append("## Cross: User Goal × Current Action")
    lines.append("")
    cross = defaultdict(lambda: {"n": 0, "pass": 0})
    for r in results:
        ug = r.get("user_goal") or r.get("intent", "?")
        ca = r.get("current_action") or r.get("phase", "?")
        k = (ug, ca)
        cross[k]["n"] += 1
        if r["llm_pass"] is True:
            cross[k]["pass"] += 1
    lines.append("| User Goal | Current Action | Turns | Pass | Rate |")
    lines.append("|---|---|---|---|---|")
    for (goal, act), v in sorted(cross.items()):
        if v["n"] >= 2:
            lines.append(f"| {goal} | {act} | {v['n']} | {v['pass']} | {100*v['pass']/v['n']:.1f}% |")
    lines.append("")

    # Top failures
    lines.append("## Top Failure Patterns")
    lines.append("")
    fail_reasons = Counter()
    for r in results:
        if r["llm_pass"] is False:
            reason = (r.get("llm_reason") or "")[:120]
            fail_reasons[reason] += 1
    for reason, cnt in fail_reasons.most_common(8):
        lines.append(f"- ({cnt}x) {reason}")
    lines.append("")

    # Tool frequency
    lines.append("## Tool Usage")
    lines.append("")
    tool_counts = Counter()
    for r in results:
        for t in r.get("tools_called", []):
            tool_counts[t] += 1
    for tool, cnt in tool_counts.most_common(10):
        lines.append(f"- `{tool}`: {cnt}")
    lines.append("")

    # GEval comparison
    if args.geval and __import__("os").path.exists(args.geval):
        geval = json.load(open(args.geval))
        gmap = {(x["session_id"], x["turn_id"]): x for x in geval}
        overlap = [r for r in results if (r["session_id"], r["turn_id"]) in gmap]
        agree = 0
        disagree = []
        for r in overlap:
            gx = gmap[(r["session_id"], r["turn_id"])]
            ga = gx.get("action_correct_pass")
            if ga is not None:
                hp = bool(r.get("llm_pass"))
                if hp == bool(ga):
                    agree += 1
                else:
                    disagree.append((r, ga))
        lines.append("## GEval Comparison")
        lines.append("")
        lines.append(f"- Overlap: {len(overlap)} turns")
        lines.append(f"- Agreement: {agree}/{len(overlap)} ({100*agree/max(len(overlap),1):.1f}%)")
        lines.append(f"- Disagreements: {len(disagree)}")
        for r, ga in disagree:
            lines.append(f"  - {r['session_id']} {r['turn_id']}: GEval={'PASS' if ga else 'FAIL'} vs LLM={'PASS' if r['llm_pass'] else 'FAIL'} | goal={r.get('user_goal', r.get('intent','?'))} act={r.get('current_action', r.get('phase','?'))}")

    with open(args.output, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Report saved: {args.output}")


if __name__ == "__main__":
    main()
