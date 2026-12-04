<p align="center"><img src="docs/qqstudio-2.png" alt="qqstudio" width="400"></p>

<h3 align="center">Run models your way: engines, settings and workspaces in one place.</h3>

<p align="center"><a href="#install">Install</a> · <a href="#first-steps">First steps</a> · <a href="#whats-in-it">What's in it</a> · <a href="#run-headless">Run headless</a> · <a href="#troubleshooting">Troubleshooting</a> · <a href="#support-qqstudio">Support</a></p>

<p align="center">
<a href="https://github.com/quantiqueue/qqstudio/releases/latest"><img src="https://img.shields.io/github/v/release/quantiqueue/qqstudio?label=release&color=e8762d" alt="Latest release"></a>
<a href="https://github.com/quantiqueue/qqstudio/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/quantiqueue/qqstudio/ci.yml?branch=main&label=CI&logo=github" alt="CI"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-4c1" alt="License: MIT"></a>
<a href="https://buymeacoffee.com/quantiqueue"><img src="https://img.shields.io/badge/Buy_me_a_coffee-FFDD00?logo=buymeacoffee&logoColor=black" alt="Buy me a coffee"></a>
</p>

<p align="center"><img src="docs/landing-prompt-1.gif" alt="A qqstudio session: the agent answers with a TL;DR of qqstudio" width="900"></p>

- **Engines with a button.** Download a llama.cpp build for your graphics card, or Strata (a faster engine for a few models), from Settings. qqstudio suggests the right build and keeps it updated.
- **Or connect one.** Any OpenAI-compatible endpoint works too: OpenRouter, Ollama, LM Studio, or a server on another computer.
- **Loadouts.** An engine, a model and how to run it (context, GPU layers, sampling…). Sessions pick a loadout, and it loads when it's used.
- **A real agent.** Files, web, scripts, background commands, questions, a task list and sub-agents, plus your MCP servers and skills. Tools are easy to add and manage.
- **Continuous Work.** Give it a task and walk away: it keeps working until the task is done, and you can still steer it with messages. The same agent also runs headless, from a terminal or a script.
- **Workspaces with memory.** Each workspace has its own files and can remember what matters across sessions, so a new session can pick up earlier work.
- **No dependencies.** Plain Node.js 18 or newer. No `npm install`.

## Install

**Windows** (PowerShell):

```powershell
irm https://github.com/quantiqueue/qqstudio/releases/latest/download/install.ps1 | iex
```

**macOS and Linux:**

```sh
curl -fsSL https://github.com/quantiqueue/qqstudio/releases/latest/download/install.sh | sh
```

No admin rights and nothing to install first: it uses your Node.js if it's 18 or newer, otherwise it downloads a private copy just for qqstudio. You get a `qqstudio` command and a shortcut (Start Menu on Windows, your applications menu on Linux, `~/Applications` on a Mac) that opens qqstudio in its own window. Closing the window keeps qqstudio running; on Windows its tray icon has **Open qqstudio** and **Quit qqstudio**, everywhere `qqstudio --stop` stops it.

- **Update:** run the same line again. Your sessions, settings, engines and models (in `~/.qqstudio`) are never touched.
- **Uninstall:** `qqstudio --uninstall`. It asks before deleting engines and models, and separately before deleting your settings and sessions.
- **From a terminal:** `qqstudio` (runs there, Ctrl+C stops it), `qqstudio --open` (opens your browser), `qqstudio --help`.

### First steps

1. **Settings → Engines:** download a llama.cpp build (the suggested one fits your graphics card) or Strata. You can also point at a `llama-server` you already have, or connect an OpenAI-compatible endpoint (then skip to step 3).
2. **Settings → Install Models:** search Hugging Face and download a GGUF model. Models you already have can go in `~/.qqstudio/models` (LM Studio-style folders work).
3. **Settings → Models:** pick **Create Loadout** on a model, adjust it if you like, and save.
4. **Start a session:** pick the loadout in the composer and send a message. The loadout loads by itself the first time.

## What's in it

### Engines and loadouts

- **llama.cpp builds** for your system (Windows, Linux, macOS; x64 and arm64) and graphics card: CUDA, Vulkan, ROCm, SYCL, Metal or CPU. Each installed build checks for newer ones and updates in place, keeping its loadouts.
- **Strata** runs Qwen3.8-Flash-Next and a few related models much faster than llama.cpp (about 4× on the same files in our tests: 59–70 tok/s instead of 15). It also runs Inkling 2 Mini (including its own `.strata` builds), Qwen3.6-35B-A3B and Qwen4-35B-A3B. qqstudio keeps its copy of Strata separate from a Strata app you installed yourself.
- **Loadouts** hold everything model- or server-related: context size, GPU layers, KV cache, draft model, sampling and more, each with help text. Several loadouts can share a model, for example a long-context one and a fast one.
- **Connected engines:** an OpenAI-compatible endpoint (a hosted model, a router like OpenRouter, Ollama, LM Studio, a llama-server on another computer). qqstudio only sends it requests: nothing to load or update. Its API key is kept in your data folder and never shown in full. **Settings → Models** lists what it serves, with a filter for long lists and, where the endpoint says, each model's context, picture input, tool support and price. Create Loadout fills those in for you.

### Sessions and the agent

- The agent runs on the server, so a reply keeps going when you close the page, and you can follow it from another device.
- **Tools:** list, read (also PDF and Office documents), search, write, edit, move and delete files; search the web and read pages; run commands and scripts, also long-running ones in the background; ask you multiple-choice questions; keep a task list you can see.
- **Sub-agents** take separate pieces of work and report back. Past the limit they wait their turn instead of failing.
- **MCP servers** (stdio and Streamable HTTP, in the Claude Desktop `mcp.json` format) and **skills** (`SKILL.md` folders).
- **Thinking** is shown in folds, with effort and thinking budgets per session. Long sessions are compacted, messages you send during a reply can steer it, wait for it to finish or interrupt it, and secrets in tool results are masked before they're saved.
- **Tool approval per session:** **Manual** asks before tools marked Ask first, **Auto** runs them without asking, and **Continuous Work** keeps going until the task is done: no approvals, no questions, and the model checks its result and marks the task complete. You can still steer it with messages, and optional limits per task (minutes, tokens or steps) are in Settings → Sessions.
- **Guards** warn about a model that loops and stop one that repeats the same tool call.

### Workspaces and memory

- Each workspace has its sessions, a files folder (attachments, pasted pictures and what the model makes) and a description.
- **Memory** (configurable for workspaces) keeps preferences, facts, decisions and work to come back to, with where it lives. It works in the background: there's nothing to approve. With Memory on, the model also reads the workspace's name and description as instructions.

### Safety

- Tools that read or change your files, run commands or reach the web ask before they run, unless you set a session to Auto or Continuous Work.
- qqstudio listens on this PC only. **Settings → Server → Network access** opens it to your network (to use it from a phone or tablet), protected by an access key.

## Run headless

`qqstudio run` runs one task from a terminal or a script, in Continuous Work, and exits when it's done. It uses the loadout that's loaded in qqstudio, or any OpenAI-compatible endpoint. Nothing is added to your workspaces or sessions.

```sh
qqstudio run -- "write squares.py that prints 1 to 10 squared, and run it"
qqstudio run --base-url http://127.0.0.1:11434/v1 --model qwen3.5:4b --context 32768 --json -- "fix the failing test"
```

- **Where:** `--cwd <dir>` is the task's folder (default: the current one). `--instruction-file <file>` reads the task from a file.
- **Model:** `--base-url <url> --model <name>` for an endpoint; its API key comes from `QQSTUDIO_API_KEY` or `OPENAI_API_KEY` (or `--api-key-env <NAME>`). `--effort`, `--context`, `--reply-tokens` and `--vision` set the rest.
- **Limits:** `--limit-time <minutes>`, `--limit-tokens <n>`, `--limit-steps <n>`. None by default; the model is told at 75% and 90% of a limit. `--no-web` and `--no-agents` leave those tools out.
- **Output:** the result as text, or one JSON event per line with `--json`. `--logs <dir>` keeps the session (`session.json`), each sub-agent's session (`subagent-<id>.json`), the events and the server log.
- **Exit codes:** 0 done, 1 error, 2 stopped (a limit or Ctrl+C), 3 ended without marking the task complete.

`qqstudio run --help` lists everything. The `bench/` folder has an agent for Harbor, to run benchmarks like Terminal-Bench with qqstudio.

## Options

Command-line flags (`qqstudio --help`): `--port`, `--host`, `--open`, `--app` (its own window, in the background), `--stop`, `--data-dir`, `--uninstall`, `--version`, and `qqstudio run` (above).

Or set these as environment variables before starting:

| Variable | Default | What it does |
|---|---|---|
| `PORT` | 8003 | Port of the web page |
| `QQSTUDIO_HOME` | `~/.qqstudio` | Where sessions, settings, engines and models are kept |
| `LLAMA_PORT` | 9931 | Port of the running loadout |
| `LLAMA_URL` | | Use a llama-server you run yourself instead of loadouts |
| `GITHUB_TOKEN` | | Raises GitHub's limit for checking engine releases |
| `HF_TOKEN` | | For gated models on Hugging Face |

## Platforms

qqstudio is developed and used on Windows. Linux and macOS are supported in the code (engine downloads, processes and folders for each system). Reports are welcome.

## Troubleshooting

- **It won't start ("EADDRINUSE: address already in use"):** qqstudio (or something else) is already using port 8003. Close it (`qqstudio --stop`), or start with another port (`qqstudio --port 8010`).
- **The model never calls tools:** check its chat template supports tool calls. qqstudio always starts llama.cpp with `--jinja`.
- **A connected engine answers HTTP 429:** it's busy or you've hit its rate limit (free models on OpenRouter have tight ones). qqstudio retries a few times first; the error shows the provider's own reason.
- **Replies from a connected engine stop short ("cut off"):** its context is smaller than the loadout's Context size. Set the size the endpoint really serves (for Ollama, its Context length setting).
- **Engine releases don't load:** GitHub allows 60 checks an hour without a token. qqstudio shows the last list it got meanwhile, or set `GITHUB_TOKEN`.
- **The page doesn't load from another device:** turn on Network access in Settings → Server, and allow the port through your firewall.

## Support qqstudio

qqstudio is free and [MIT-licensed](LICENSE). I build it, test it and pay for the resources myself. A coffee helps me add more features and keep supporting issues.

<a href="https://buymeacoffee.com/quantiqueue"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="50"></a>

Contact me via [GitHub](https://github.com/quantiqueue).

<sub>qqstudio is not affiliated with or endorsed by llama.cpp, Strata, Hugging Face, OpenRouter, Ollama, LM Studio or the makers of the models and MCP servers it works with.</sub>
