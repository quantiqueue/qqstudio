"""Harbor agent for qqstudio: runs `qqstudio run` (headless, Continuous Work) on a Harbor task.

Use: harbor run -d terminal-bench/terminal-bench-2-1 --agent-import-path qqstudio_agent:QQStudioAgent \
       -m <provider>/<model> [--agent-kwarg version=0.2.0] [--ae NAME=value ...]

In the task container it installs a pinned Node.js and a qqstudio release archive, checks the archive against
the release's SHA256SUMS, and runs one task against an OpenAI-compatible endpoint. Afterwards it writes the ATIF
trajectory (trajectory.json in the agent's logs; qqstudio_atif.py beside this file). See README.md beside this file.

Version: Harbor's agent version (--agent-kwarg version=X.Y.Z), else QQ_VERSION, else the latest release (the
version that ran is recorded either way). Settings, read from --ae / the agent's extra env / the host environment:
  QQ_BASE_URL        OpenAI-compatible base URL (else OPENAI_BASE_URL); required
  QQSTUDIO_API_KEY   the endpoint's key (else OPENAI_API_KEY); none = no key sent
  QQ_MODEL           model name sent (default: -m without its first "provider/" part)
  QQ_EFFORT          none|minimal|low|medium|high|xhigh|max      -> --effort
  QQ_CONTEXT         context window in tokens                   -> --context
  QQ_REPLY_TOKENS    output cap per model call                  -> --reply-tokens
  QQ_VISION=1        the model takes pictures                   -> --vision
  QQ_WEB=1           keep the web tools (default: --no-web)
  QQ_LIMIT_TIME, QQ_LIMIT_TOKENS, QQ_LIMIT_STEPS  per-task limits (minutes, generated tokens, steps)
                     -> --limit-time / --limit-tokens / --limit-steps
  QQ_TARBALL         a local qqstudio.tar.gz to install instead of a release (unreleased builds; no checksum)
"""
import json
import shlex
import sys
from pathlib import Path

from harbor.agents.installed.base import BaseInstalledAgent, with_prompt_template
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qqstudio_atif  # noqa: E402  (beside this file)

NODE_VERSION = "22.12.0"
REPO = "quantiqueue/qqstudio"
HOST = "git" + "hub.com"
NODE = "/opt/qqnode/bin/node"
APP = "/installed-agent/qqstudio"
QQ = f"{NODE} {APP}/bin/qqstudio.js"


class QQStudioAgent(BaseInstalledAgent):
    @staticmethod
    def name() -> str:
        return "qqstudio"

    def get_version_command(self) -> str | None:
        return f"{QQ} --version"

    def parse_version(self, stdout: str) -> str:
        lines = stdout.strip().splitlines()
        return lines[-1].strip() if lines else "unknown"

    def _setting(self, *names: str) -> str | None:
        for n in names:
            v = self._get_env(n)
            if v:
                return v
        return None

    async def install(self, environment: BaseEnvironment) -> None:
        await self.ensure_system_dependencies(environment, ("curl", "xz", "ca_certificates"))
        arch = 'case "$(uname -m)" in aarch64|arm64) echo arm64;; *) echo x64;; esac'
        await self.exec_as_root(
            environment,
            command=(
                f"set -e; A=$({arch}); mkdir -p /opt/qqnode; "
                f"curl -fsSL https://nodejs.org/dist/v{NODE_VERSION}/node-v{NODE_VERSION}-linux-$A.tar.xz "
                f"| tar -xJ -C /opt/qqnode --strip-components=1; {NODE} -v"
            ),
        )
        unpack = f"rm -rf {APP}; mkdir -p {APP}; tar -xzf /tmp/qq/qqstudio.tar.gz -C {APP}; chmod -R a+rX {APP}"
        tarball = self._setting("QQ_TARBALL")
        if tarball:
            await self.exec_as_root(environment, command="mkdir -p /tmp/qq")
            await environment.upload_file(Path(tarball), "/tmp/qq/qqstudio.tar.gz")
            await self.exec_as_root(environment, command=f"set -e; {unpack}")
        else:
            version = self._version or self._setting("QQ_VERSION")
            version = version.lstrip("v") if version and version != "latest" else None
            base = f"https://{HOST}/{REPO}/releases/" + (f"download/v{version}" if version else "latest/download")
            await self.exec_as_root(
                environment,
                command=(
                    "set -e; rm -rf /tmp/qq; mkdir -p /tmp/qq; cd /tmp/qq; "
                    f"curl -fsSL -o qqstudio.tar.gz {base}/qqstudio.tar.gz; "
                    f"curl -fsSL -o SHA256SUMS {base}/SHA256SUMS; "
                    "grep ' qqstudio.tar.gz$' SHA256SUMS | sha256sum -c -; "
                    + unpack
                ),
            )
        result = await environment.exec(command=f"{QQ} --version")
        installed = self.parse_version(result.stdout or "")
        if self._version and self._version.lstrip("v") != installed:
            raise RuntimeError(f"asked for qqstudio {self._version}, installed {installed}")
        self._version = installed

    @with_prompt_template
    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        base = self._setting("QQ_BASE_URL", "OPENAI_BASE_URL")
        if not base:
            raise ValueError("Set QQ_BASE_URL (or OPENAI_BASE_URL) to the OpenAI-compatible endpoint, e.g. --ae QQ_BASE_URL=https://router.example.com/v1")
        model = self._setting("QQ_MODEL") or (self.model_name or "").split("/", 1)[-1]
        if not model:
            raise ValueError("Pass -m <provider>/<model> or set QQ_MODEL")
        flags = ["--base-url", base, "--model", model, "--json", "--logs", "/logs/agent/qq"]
        if not self._setting("QQ_WEB"):
            flags.append("--no-web")
        if self._setting("QQ_VISION"):
            flags.append("--vision")
        for name, flag in (("QQ_EFFORT", "--effort"), ("QQ_CONTEXT", "--context"), ("QQ_REPLY_TOKENS", "--reply-tokens"),
                           ("QQ_LIMIT_TIME", "--limit-time"), ("QQ_LIMIT_TOKENS", "--limit-tokens"), ("QQ_LIMIT_STEPS", "--limit-steps")):
            value = self._setting(name)
            if value:
                flags += [flag, value]
        key = self._setting("QQSTUDIO_API_KEY", "OPENAI_API_KEY")
        env = {"QQSTUDIO_API_KEY": key} if key else {}
        cmd = (
            "mkdir -p /logs/agent/qq; "
            f"{QQ} run " + " ".join(shlex.quote(f) for f in flags) + " -- " + shlex.quote(instruction)
            + " </dev/null 2>/logs/agent/qq/stderr.txt | tee /logs/agent/qqstudio.jsonl"
        )
        await self.exec_as_agent(environment, command=cmd, env=env)

    def populate_context_post_run(self, context: AgentContext) -> None:
        sess = self.logs_dir / "qq" / "session.json"
        if not sess.exists():
            return
        try:  # the ATIF trajectory (sub-agents embedded); a failure here mustn't lose the token counts below
            traj = qqstudio_atif.build(self.logs_dir / "qq")
            if traj:
                (self.logs_dir / "trajectory.json").write_text(json.dumps(traj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception as e:
            print(f"qqstudio: couldn't write trajectory.json: {e}", file=sys.stderr)
        try:
            msgs = json.loads(sess.read_text()).get("messages", [])
        except Exception:
            return
        usage = [m.get("_usage") or {} for m in msgs if m.get("role") == "assistant"]
        context.n_input_tokens = sum(int(u.get("prompt") or 0) for u in usage)
        context.n_output_tokens = sum(int(u.get("completion") or 0) for u in usage)
