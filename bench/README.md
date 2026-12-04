# qqstudio on Harbor

`qqstudio_agent.py` is a Harbor agent that runs qqstudio on benchmark tasks
(Terminal-Bench and others). It isn't part of the app and isn't shipped with it.

For each task it installs Node.js 22 and a qqstudio release in the task's container, checks the archive
against the release's `SHA256SUMS`, and runs one task headless:

```
qqstudio run --base-url <endpoint> --model <name> --json --logs /logs/agent/qq --no-web -- "<instruction>"
```

That's the same qqstudio as the app, in its Continuous Work mode: tools run without asking, there are no
questions to the user, and the task ends when the model calls `task_complete`.

## Run it

```
harbor run -d terminal-bench/terminal-bench-2-1 \
  --agent-import-path qqstudio_agent:QQStudioAgent \
  -m <provider>/<model> \
  --agent-kwarg version=0.2.0 \
  --ae QQ_BASE_URL=https://router.example.com/v1 --ae QQSTUDIO_API_KEY=... --ae QQ_EFFORT=low
```

Run it from this folder, or put this folder on `PYTHONPATH`.

## Settings

The version comes from Harbor (`--agent-kwarg version=X.Y.Z`), else `QQ_VERSION`, else the latest
release. The version that ran is recorded with the job either way, so the adapter doesn't change between
releases.

Everything else is read from `--ae NAME=value`, the agent's extra env, or the environment:

| Setting | Meaning |
|---|---|
| `QQ_BASE_URL` | OpenAI-compatible base URL (else `OPENAI_BASE_URL`). Required. |
| `QQSTUDIO_API_KEY` | The endpoint's key (else `OPENAI_API_KEY`). None: no key is sent. |
| `QQ_MODEL` | The model name to send. Default: `-m` without its first `provider/` part. |
| `QQ_EFFORT` | `none`, `minimal`, `low`, `medium`, `high`, `xhigh` or `max` (`--effort`). |
| `QQ_CONTEXT` | The context window in tokens; compaction starts at 90% of it (`--context`). |
| `QQ_REPLY_TOKENS` | The output cap per model call (`--reply-tokens`). |
| `QQ_VISION=1` | The model reads pictures (`--vision`). |
| `QQ_WEB=1` | Keep the web tools. They're off by default. |
| `QQ_LIMIT_TIME`, `QQ_LIMIT_TOKENS`, `QQ_LIMIT_STEPS` | Per-task limits: minutes, generated tokens, steps (`--limit-time`, `--limit-tokens`, `--limit-steps`). |
| `QQ_TARBALL` | A local `qqstudio.tar.gz` to install instead of a release (unreleased builds; no checksum). |

## What it leaves in the logs

- `/logs/agent/trajectory.json`: the run as an [ATIF](https://docs.harborframework.com/agents/atif) trajectory
  (ATIF-v1.7), with each sub-agent's trajectory embedded. `qqstudio_atif.py` builds it; it also runs on its own:
  `python3 qqstudio_atif.py <logs dir> -o trajectory.json`.
- `/logs/agent/qqstudio.jsonl`: one JSON event per line (`start`, `step`, `tool_result`, `complete`, `done`, …).
- `/logs/agent/qq/session.json`: the transcript (OpenAI chat messages; `_usage` on each assistant message
  holds the engine's token counts), rewritten after every step so a timeout still leaves it.
- `/logs/agent/qq/subagent-<id>.json`: each sub-agent's session, the same way.
- `/logs/agent/qq/events.jsonl` and `qqstudio.log`: the same events, and qqstudio's own log.

Exit codes of `qqstudio run`: 0 task complete, 1 error, 2 stopped (a limit or a signal), 3 the model stopped
without calling `task_complete`.
