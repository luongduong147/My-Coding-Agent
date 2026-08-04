#!/usr/bin/env python3
"""extract_events.py — Extract tool-trace events from trace system.
    
This template shows extraction from pas_ai_trace (Postgres). 
Adapt the DB query and event format to match your project's trace schema.

The output format MUST be:
[
  {
    "session_id": "string",
    "turn_id": "string",
    "user_chat": "string (the user's message for this turn)",
    "events": [
      {
        "type": "agent_tool_decision|tool_use|tool_result|agent_reply",
        "text": "string",    // for agent_tool_decision and agent_reply
        "tools": ["string"], // for agent_tool_decision: which tools the LLM decided to call
        "tool": "string",    // for tool_use and tool_result
        "args": "string",    // for tool_use: the arguments passed
        "status": "string",  // for tool_result: "OK" or "ERROR"
        "note": "string",    // for tool_result: any error note or summary
        "result": "string"   // for tool_result: the first portion of the result
      }
    ]
  }
]
"""
import json, argparse, sys


def extract_pas_ai_trace(db_config: dict, session_filter: str, output: str):
    """Example: extract from pas_ai_trace (Postgres, soc_ai schema).
    
    Span types used:
    - turn.start  → payload.input.goal = user message
    - llm.response → payload.response = agent text, payload.response_tool_calls = decisions
    - tool.request → payload.tool = tool name, payload.args = arguments
    - tool.response → payload.result = result, payload.note = error note
    """
    import psycopg
    conn = psycopg.connect(**db_config)
    cur = conn.cursor()
    
    # Get all test sessions
    cur.execute(f"""
        SELECT DISTINCT session_id, turn_id FROM pas_ai_trace
        WHERE at >= '2026-08-03 00:00:00'
          AND ({session_filter})
          AND span_type IN ('tool.request','llm.response')
          AND turn_id IS NOT NULL
        ORDER BY session_id, 
          (SELECT min(id) FROM pas_ai_trace t2 WHERE t2.session_id = pas_ai_trace.session_id AND t2.turn_id = pas_ai_trace.turn_id)
    """)
    turns = [(r[0], r[1]) for r in cur.fetchall()]
    
    results = []
    for sid, tid in turns:
        # Get user input
        cur.execute("""
            SELECT payload->'input' FROM pas_ai_trace
            WHERE session_id=%s AND turn_id=%s AND span_type='turn.start' AND payload ? 'input'
            ORDER BY id LIMIT 1
        """, (sid, tid))
        r = cur.fetchone()
        user_chat = str(r[0]["goal"]) if (r and r[0] and isinstance(r[0], dict) and r[0].get("goal")) else ""
        
        # Get events
        cur.execute("""
            SELECT span_type, payload->'tool' AS tool, payload->'response' AS resp,
                   payload->'response_tool_calls' AS dec, payload->'result' AS res,
                   payload->'note' AS note, payload->'args' AS args
            FROM pas_ai_trace
            WHERE session_id=%s AND turn_id=%s
              AND span_type IN ('llm.response','tool.request','tool.response')
            ORDER BY id
        """, (sid, tid))
        
        events = []
        for st, tool, resp, dec, res, note, args in cur.fetchall():
            if st == "llm.response":
                names = [d.get("name") for d in dec] if isinstance(dec, list) else []
                text = (resp or "").strip()
                if names:
                    events.append({"type": "agent_tool_decision", "text": text, "tools": names})
                elif text:
                    events.append({"type": "agent_reply", "text": text})
            elif st == "tool.request":
                args_str = json.dumps(args, ensure_ascii=False) if isinstance(args, dict) else str(args or "")
                events.append({"type": "tool_use", "tool": tool, "args": args_str[:200]})
            elif st == "tool.response":
                note_txt = note or ""
                res_str = json.dumps(res, ensure_ascii=False) if isinstance(res, dict) else str(res or "")
                events.append({"type": "tool_result", "tool": tool, "status": "ERROR" if note_txt else "OK",
                               "note": note_txt, "result": res_str[:300]})
        results.append({"session_id": sid, "turn_id": tid, "user_chat": user_chat, "events": events})
    
    conn.close()
    with open(output, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print(f"Extracted {len(results)} turns → {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract tool-trace events")
    parser.add_argument("--db-host", default="localhost")
    parser.add_argument("--db-port", default=5444, type=int)
    parser.add_argument("--db-name", default="soc_ai")
    parser.add_argument("--db-user", default="soc_ai")
    parser.add_argument("--db-pass", default="soc_ai")
    parser.add_argument("--db-options", default="-csearch_path=soc_ai")
    parser.add_argument("--session-filter", default="session_id LIKE 'scenario-%' OR session_id LIKE 'test-%'",
                        help="SQL WHERE clause to filter sessions")
    parser.add_argument("--output", default="chat_tool_history.json")
    parser.add_argument("--custom", default=None, help="Path to custom extractor script (Python module)")
    args = parser.parse_args()
    
    if args.custom:
        # Allow user to provide their own extraction logic
        import importlib.util
        spec = importlib.util.spec_from_file_location("custom_extractor", args.custom)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.extract(args)
    else:
        extract_pas_ai_trace(
            dict(host=args.db_host, port=args.db_port, dbname=args.db_name,
                 user=args.db_user, password=args.db_pass, options=args.db_options),
            args.session_filter, args.output
        )
