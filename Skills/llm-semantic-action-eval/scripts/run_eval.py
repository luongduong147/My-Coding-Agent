#!/usr/bin/env python3
"""run_eval.py — LLM Semantic Action Evaluation (project-agnostic).

Usage:
  python scripts/run_eval.py \
    --catalog tool_catalog.json \
    --data chat_tool_history.json \
    --model deepseek-v4-flash \
    --output eval_results.json \
    --n-sample 1

Dependencies: openai
"""
import json, os, time, argparse, sys
from typing import List, Dict, Optional
from openai import OpenAI


# ─── 2-tier intent classification (deterministic, from catalog) ───

def classify_user_goal(user_chat: str, goal_keywords: Optional[Dict[str, List[str]]] = None) -> str:
    """Classify what the user ultimately wants, using keyword map from catalog.
    
    Override goal_keywords in tool_catalog.json to customize per project.
    Default: minimal generic keywords for GENERATE/EDIT/QUERY/CONFIRM.
    """
    t = (user_chat or "").lower()
    kw = goal_keywords or {
        "GENERATE": ["viết", "soạn", "tạo", "sinh", "generate", "create", "draft", "write"],
        "EDIT":     ["sửa", "edit", "điều chỉnh", "cập nhật", "modify", "update"],
        "QUERY":    ["tra cứu", "tìm", "search", "hỏi", "có gì", "liệt kê", "cho biết", "find", "look up", "list"],
        "CONFIRM":  ["✓", "ok", "chốt", "đồng ý", "xác nhận", "[select]", "tiếp tục", "được rồi", "confirm"],
    }
    for goal, patterns in kw.items():
        for p in patterns:
            if p in t:
                return goal
    return "OTHER"


def classify_current_action(tools_called: List[str],
                            action_tool_map: Optional[Dict[str, List[str]]] = None) -> str:
    """Classify what the agent is doing, using tool-name prefix map from catalog.
    
    action_tool_map should have keys: generate, edit, clarify.
    Each maps to a list of tool name prefixes/substrings.
    Any tool NOT matching these is treated as SEARCH.
    """
    if not tools_called:
        return "IDLE"
    atm = action_tool_map or {
        "generate": ["generate", "compose", "create", "draft", "write"],
        "edit":     ["edit", "update", "modify", "delete", "remove"],
        "clarify":  ["ask_user", "ask", "clarify", "confirm", "question"],
    }
    for t in tools_called:
        tl = t.lower()
        if any(c in tl for c in atm.get("generate", [])):
            return "GENERATE"
        if any(c in tl for c in atm.get("edit", [])):
            return "EDIT"
        if any(c in tl for c in atm.get("clarify", [])):
            return "CLARIFY"
    return "SEARCH"


# ─── LLM semantic validation ───

def build_turn_text(events: List[dict]) -> str:
    """Compact representation of tool sequence for LLM."""
    lines = []
    for i, e in enumerate(events, 1):
        t = e["type"]
        if t == "agent_tool_decision":
            tools = ", ".join(e.get("tools", []))
            lines.append(f"Step {i}: agent decided to use [{tools}]. Reasoning: {(e.get('text','') or '')[:120]}")
        elif t == "tool_use":
            lines.append(f"Step {i}: called [{e.get('tool','')}] with args: {str(e.get('args',''))[:120]}")
        elif t == "tool_result":
            note = e.get("note", "")
            status = e.get("status", "")
            prefix = f"({status}) " if status else ""
            lines.append(f"Step {i}: {prefix}[{e.get('tool','')}] result: {note[:100]}")
        elif t == "agent_reply":
            lines.append(f"Step {i}: agent replied: {(e.get('text','') or '')[:200]}")
    return "\n".join(lines)


def build_tool_catalog_text(catalog: dict) -> str:
    """Build a readable tool catalog from the JSON format."""
    tools = catalog.get("tools", {})
    lines = [f"Project: {catalog.get('project', 'Unknown')}", ""]
    for name, desc in tools.items():
        lines.append(f"  {name}: {desc}")
    return "\n".join(lines)


PROMPT_TEMPLATE = """
You are an expert AI agent evaluator. Given:
- A USER's chat message
- A CATALOG of available tools with descriptions
- The agent's step-by-step TOOL SEQUENCE (actual tools called, with their args and results)

Determine if the agent's tool sequence LOGICALLY MAKES SENSE for the user's request.

TOOL CATALOG:
{tool_catalog}

Evaluation criteria:
1. Is each tool call PURPOSEFUL — does it serve the user's request, given the tool's described capability?
2. Does the sequence PROGRESS logically, or is it LOOPING without adding value?
   (Parallel calls to the same tool with DIFFERENT inputs is NOT a loop — it's parallel exploration.)
3. Are there SKIPPED steps? If the user wants content generated and the agent has enough context, did it call the generation tool?
4. Irrelevant tools or over-clarification → FAIL.
5. Calling search/retrieval tools when the user just wants to chat (greeting) → FAIL.

Output ONLY a JSON object:
{{"pass": true/false, "reason": "brief explanation (1-2 sentences) in the user's language"}}

---
USER CHAT: {user_chat}
USER GOAL (for reference): {user_goal}
CURRENT ACTION (for reference): {current_action}

TOOL SEQUENCE:
{turn_text}
---
JSON:
""".strip()


def llm_validate(turn: dict, catalog_text: str, client, model: str,
                 max_retries: int = 3) -> dict:
    """One LLM call: does this tool sequence make sense?"""
    turn_text = build_turn_text(turn.get("events", []))
    prompt = PROMPT_TEMPLATE.format(
        tool_catalog=catalog_text,
        user_chat=turn.get("user_chat", ""),
        user_goal=turn.get("user_goal", "?"),
        current_action=turn.get("current_action", "?"),
        turn_text=turn_text,
    )
    last_error = ""
    for attempt in range(max_retries):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=300,
            )
            raw = resp.choices[0].message.content.strip()
            raw = raw.lstrip("```json").rstrip("```").strip()
            data = json.loads(raw)
            return {"pass": bool(data.get("pass")), "reason": str(data.get("reason", ""))[:250]}
        except Exception as err:
            last_error = str(err)[:150]
            if attempt < max_retries - 1:
                time.sleep(2 * (attempt + 1))
    return {"pass": None, "reason": f"LLM_ERR: {last_error}"}


# ─── Main ───

def main():
    parser = argparse.ArgumentParser(description="LLM Semantic Action Evaluation")
    parser.add_argument("--catalog", required=True, help="tool_catalog.json")
    parser.add_argument("--data", required=True, help="chat_tool_history.json")
    parser.add_argument("--model", default="deepseek-v4-flash")
    parser.add_argument("--base-url", default=None, help="API base URL (default: OpenAI default)")
    parser.add_argument("--api-key", default=None, help="API key (or set OPENAI_API_KEY env)")
    parser.add_argument("--output", default="eval_results.json")
    parser.add_argument("--n-sample", type=int, default=1, help="Number of LLM samples per turn (for CI)")
    parser.add_argument("--resume", action="store_true", help="Resume from existing output file")
    args = parser.parse_args()

    catalog = json.load(open(args.catalog))
    data = json.load(open(args.data))
    catalog_text = build_tool_catalog_text(catalog)
    goal_keywords = catalog.get("goal_keywords", {})
    action_tool_map = catalog.get("action_tool_map", {})

    client = OpenAI(
        api_key=args.api_key or os.environ.get("OPENAI_API_KEY", "sk-xxx"),
        base_url=args.base_url or os.environ.get("OPENAI_BASE_URL"),
    )

    results = []
    done_keys = set()
    if args.resume and os.path.exists(args.output):
        old = json.load(open(args.output))
        results = old
        done_keys = {(r["session_id"], r["turn_id"]) for r in old if r.get("llm_pass") is not None}
        print(f"Resuming: {len(done_keys)}/{len(data)} already evaluated")

    for i, turn in enumerate(data):
        sid, tid = turn["session_id"], turn["turn_id"]
        if (sid, tid) in done_keys:
            continue

        tools_called = [e["tool"] for e in turn.get("events", []) if e["type"] == "tool_use"]
        user_goal = classify_user_goal(turn.get("user_chat", ""), goal_keywords)
        current_action = classify_current_action(tools_called, action_tool_map)

        # Run N samples
        samples = []
        for _ in range(args.n_sample):
            turn_ctx = {**turn, "user_goal": user_goal, "current_action": current_action}
            res = llm_validate(turn_ctx, catalog_text, client, args.model)
            samples.append(res)
            if args.n_sample > 1:
                time.sleep(0.5)

        # Aggregate samples
        n_pass = sum(1 for s in samples if s["pass"] is True)
        n_fail = sum(1 for s in samples if s["pass"] is False)
        llm_pass = True if n_pass > n_fail else (False if n_fail > n_pass else None)
        reason = "; ".join(s["reason"] for s in samples if s["reason"])

        r = {
            "session_id": sid,
            "turn_id": tid,
            "user_chat": turn.get("user_chat", "")[:200],
            "user_goal": user_goal,
            "current_action": current_action,
            "tools_called": tools_called,
            "llm_pass": llm_pass,
            "llm_reason": reason,
            "n_samples": args.n_sample,
            "n_pass": n_pass,
            "n_fail": n_fail,
        }
        results.append(r)

        icon = "✓" if llm_pass else ("✗" if llm_pass is False else "?")
        print(f"[{len(results)}/{len(data)}] {sid} {tid} | goal={user_goal} act={current_action} → {icon} | {reason[:80]}")

        # Checkpoint
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        time.sleep(0.3)

    # Final summary
    n = len(results)
    n_ev = sum(1 for r in results if r["llm_pass"] is not None)
    n_pass = sum(1 for r in results if r["llm_pass"] is True)
    n_fail = sum(1 for r in results if r["llm_pass"] is False)
    print(f"\nDone: {n} turns, {n_pass} PASS, {n_fail} FAIL ({100*n_pass/max(n_ev,1):.1f}%)")
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
