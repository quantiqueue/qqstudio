"""ATIF trajectory from a `qqstudio run --logs <dir>` folder.

Reads <dir>/session.json (the task's session), <dir>/subagent-<id>.json (each sub-agent's session) and, when it's
there, <dir>/events.jsonl (the version, model and tools from its "start" event, the outcome from "done"), and builds
one ATIF-v1.7 trajectory with the sub-agents embedded. No Harbor import: the Harbor agent calls build(), and it runs
on its own too:

    python3 qqstudio_atif.py <logs dir> [-o trajectory.json]

How qqstudio's messages map (OpenAI chat format; keys starting with "_" are qqstudio's own):
  user message                     -> a "user" step (one sent during a reply has extra.steer)
  user message with _hidden        -> a "system" step: qqstudio's note to the model (Continuous Work's nudge)
  user message with _summary       -> a "system" step: the summary compaction put in place of earlier messages
                                      (the earlier messages stay in the session, so their steps stay too)
  user message with _agentReport   -> a "system" step: a sub-agent's report, linked to its trajectory
  assistant message                -> an "agent" step: text, _reasoning, tool_calls, _usage as metrics
  tool messages                    -> the observation of the agent step whose tool call they answer;
                                      run_agent's result (_agent) links the sub-agent's trajectory
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "ATIF-v1.7"


def _iso(ms):
    try:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z") if ms else None
    except (TypeError, ValueError, OverflowError):
        return None


def _text(content):
    """Message content as text; pictures (pasted or from a tool) are counted, not copied."""
    if isinstance(content, str):
        return content, 0
    if isinstance(content, list):
        texts, pics = [], 0
        for p in content:
            if isinstance(p, dict) and p.get("type") == "text":
                texts.append(str(p.get("text") or ""))
            else:
                pics += 1
        return "\n".join(texts), pics
    return "" if content is None else str(content), 0


def _args(raw):
    """Tool call arguments as an object, as ATIF wants; anything else is kept as text in extra."""
    if isinstance(raw, dict):
        return raw, None
    try:
        v = json.loads(raw or "{}")
        if isinstance(v, dict):
            return v, None
    except (TypeError, ValueError):
        pass
    return {}, str(raw)


def _clean(d):
    return {k: v for k, v in d.items() if v is not None and v != {} and v != []}


def _steps(msgs, model, subs):
    """ATIF steps from a session's messages. subs: the ids of the sub-agent trajectories embedded in the root."""
    steps, totals = [], {"prompt": 0, "completion": 0}
    i, n = 0, len(msgs)
    while i < n:
        m = msgs[i]
        role = m.get("role")
        text, pics = _text(m.get("content"))
        extra = {}
        if pics:
            extra["pictures"] = pics
        if m.get("_meta"):
            extra["meta"] = m["_meta"]
        if role == "assistant":
            step = {"source": "agent", "timestamp": _iso(m.get("_at")), "model_name": (m.get("_usage") or {}).get("model") or model,
                    "message": text, "reasoning_content": m.get("_reasoning") or None}
            if m.get("_t0"):
                extra["started"] = _iso(m["_t0"])
            if m.get("_stop"):
                extra["stopped"] = m["_stop"]
            calls, ids = [], set()
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function") or {}
                args, raw = _args(fn.get("arguments"))
                call = {"tool_call_id": str(tc.get("id") or f"call-{len(steps) + 1}-{len(calls) + 1}"), "function_name": str(fn.get("name") or ""), "arguments": args}
                if raw is not None:
                    call["extra"] = {"raw_arguments": raw}
                calls.append(call)
                ids.add(call["tool_call_id"])
            results = []
            while i + 1 < n and msgs[i + 1].get("role") == "tool" and str(msgs[i + 1].get("tool_call_id")) in ids:
                i += 1
                t = msgs[i]
                content, tpics = _text(t.get("content"))
                res = {"source_call_id": str(t.get("tool_call_id")), "content": content}
                rx = _clean({"status": t.get("_status"), "finished": _iso(t.get("_at")), "task_complete": t.get("_complete"),
                             "pictures": tpics or None, "images": len(t["_images"]) if isinstance(t.get("_images"), list) else None})
                agent = t.get("_agent") or {}
                if agent.get("id"):
                    rx["sub_agent"] = {k: agent[k] for k in ("id", "alias", "title") if k in agent}
                    if agent["id"] in subs:
                        res["subagent_trajectory_ref"] = [{"trajectory_id": agent["id"], "session_id": agent["id"]}]
                if rx:
                    res["extra"] = rx
                results.append(res)
            if calls:
                step["tool_calls"] = calls
            if results:
                step["observation"] = {"results": results}
            u = m.get("_usage") or {}
            if u.get("prompt") is not None or u.get("completion") is not None:
                step["metrics"] = _clean({"prompt_tokens": u.get("prompt"), "completion_tokens": u.get("completion")})
                totals["prompt"] += int(u.get("prompt") or 0)
                totals["completion"] += int(u.get("completion") or 0)
            step["extra"] = extra
            steps.append(_clean(step))
        elif role == "tool":  # a result with no tool call before it (shouldn't happen): kept as a system step
            extra["tool_call_id"] = m.get("tool_call_id")
            steps.append(_clean({"source": "system", "timestamp": _iso(m.get("_at")), "message": text, "extra": _clean(extra)}))
        elif role in ("user", "system"):
            source = "user"
            if role == "system" or m.get("_hidden"):
                source, extra["kind"] = "system", "note" if m.get("_hidden") else "system"
            if m.get("_summary"):
                source, extra["kind"] = "system", "compaction"
            if m.get("_agentReport"):
                source, extra["kind"] = "system", "sub_agent_report"
                extra["sub_agent"] = m["_agentReport"]
            if m.get("_steer"):
                extra["steer"] = True
            step = {"source": source, "timestamp": _iso(m.get("_at")), "message": text, "extra": extra}
            rep = m.get("_agentReport") or {}
            if rep.get("id") in subs:  # the report carries the link too, for viewers that follow observations
                step["observation"] = {"results": [{"content": text, "subagent_trajectory_ref": [{"trajectory_id": rep["id"], "session_id": rep["id"]}]}]}
            steps.append(_clean(step))
        i += 1
    for k, s in enumerate(steps, 1):
        s["step_id"] = k
    return [dict(step_id=s.pop("step_id"), **s) for s in steps], totals


def _trajectory(chat, sid, version, model, tools, subs):
    steps, totals = _steps(chat.get("messages") or [], model, subs)
    agent = _clean({"name": "qqstudio", "version": version or "unknown", "model_name": model,
                    "extra": _clean({"tools": tools or None, "mode": chat.get("mode")})})
    t = {"schema_version": SCHEMA, "session_id": sid, "agent": agent, "steps": steps,
         "final_metrics": {"total_prompt_tokens": totals["prompt"], "total_completion_tokens": totals["completion"], "total_steps": len(steps)}}
    return t, totals


def build(logs_dir):
    """The trajectory (a dict) from a qqstudio run --logs folder, or None when it has no session.json."""
    d = Path(logs_dir)
    try:
        root = json.loads((d / "session.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    start, done = {}, {}
    try:
        for line in (d / "events.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "start":
                start = ev
            elif ev.get("type") == "done":
                done = ev
    except OSError:
        pass
    version, model, tools = start.get("version"), start.get("model"), start.get("tools")
    sid = str(root.get("id") or "session")
    subs = {}
    for f in sorted(d.glob("subagent-*.json")):
        try:
            c = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        subs[str(c.get("id") or f.stem[len("subagent-"):])] = c
    traj, totals = _trajectory(root, sid, version, model, tools, set(subs))
    embedded, sub_prompt, sub_completion = [], 0, 0
    for k, c in subs.items():
        t, tt = _trajectory(c, sid, version, model, None, set())
        t["trajectory_id"] = k
        t["agent"]["extra"] = _clean({**t["agent"].get("extra", {}), "title": c.get("title"), "parent": c.get("parent")})
        embedded.append(t)
        sub_prompt += tt["prompt"]
        sub_completion += tt["completion"]
    if embedded:
        traj["subagent_trajectories"] = embedded
        traj["final_metrics"]["extra"] = {"sub_agent_prompt_tokens": sub_prompt, "sub_agent_completion_tokens": sub_completion}
    out = _clean({"reason": done.get("reason"), "summary": done.get("summary"), "ms": done.get("ms")})
    if out:
        traj["extra"] = {"outcome": out}
    return traj


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    out = None
    if "-o" in argv:
        k = argv.index("-o")
        out = argv[k + 1] if k + 1 < len(argv) else None
        argv = argv[:k] + argv[k + 2:]
    t = build(argv[0])
    if t is None:
        print(f"no session.json in {argv[0]}", file=sys.stderr)
        return 1
    text = json.dumps(t, indent=1, ensure_ascii=False)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
