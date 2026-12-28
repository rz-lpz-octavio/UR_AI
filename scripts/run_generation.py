"""Run the generator in isolation and store every output unedited.

Each run gets a fresh temporary folder outside the repository that holds only
the two documents. The full event stream is kept, so the model used and the
pages read can be checked afterwards.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOCUMENTS = [REPO / "private/docs/manual.pdf", REPO / "private/docs/io_list.csv"]
PROMPTS = {"A": REPO / "prompts/prompt_a.txt", "B": REPO / "prompts/prompt_b.txt"}
OUTPUT_DIR = REPO / "private/runs"
RUNS_PER_PROMPT = 5

CLI = Path.home() / ".claude/local/claude"
CLI_VERSION = "2.1.358"
MODELS = {"opus": "claude-opus-5-6", "haiku": "claude-haiku-5-5"}
EFFORT = "high"
TIMEOUT_S = 1800

FLAGS = [
    "--effort", EFFORT,
    "--tools", "Read",
    "--allowedTools", "Read",
    "--disallowedTools", "mcp__*",
    "--strict-mcp-config",
    "--safe-mode",
    "--restricted",
    "--no-session-persistence",
    "--output-format", "stream-json",
    "--verbose",
]
SWITCHES = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
    "CLAUDE_CODE_DISABLE_ARTIFACT": "1",
    "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
    # Sin cambio de version ni de modelo a media serie
    "DISABLE_AUTOUPDATER": "1",
    "CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK": "1",
    "CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1",
}


def clean_env():
    # No hereda variables de la sesion que lanza el script
    env = {k: os.environ[k] for k in ("HOME", "PATH", "USER", "LANG") if k in os.environ}
    return env | SWITCHES


def execute(prompt, model, folder, stream_path):
    started = time.monotonic()
    with open(stream_path, "w", encoding="utf-8") as stream:
        result = subprocess.run(
            [str(CLI), "-p", prompt, "--model", model, *FLAGS], cwd=folder, env=clean_env(),
            stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE,
            text=True, timeout=TIMEOUT_S,
        )
    return result, round(time.monotonic() - started, 1)


def summarize(stream_path):
    summary = {"tools": None, "mcp_servers": None, "models": [], "reads": [],
               "denied": [], "final_text": None, "is_error": None}
    names = {}
    for line in stream_path.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event.get("type") == "system" and event.get("subtype") == "init":
            summary["tools"] = event.get("tools")
            summary["mcp_servers"] = event.get("mcp_servers")
        elif event.get("type") == "assistant":
            message = event["message"]
            if message.get("model") not in summary["models"]:
                summary["models"].append(message.get("model"))
            for block in message["content"]:
                if block["type"] == "tool_use":
                    names[block["id"]] = block["input"]
                    summary["reads"].append({"tool": block["name"], **block["input"]})
        elif event.get("type") == "user" and isinstance(event["message"]["content"], list):
            for block in event["message"]["content"]:
                if block.get("type") == "tool_result" and block.get("is_error"):
                    summary["denied"].append(
                        {**names.get(block["tool_use_id"], {}),
                         "error": str(block.get("content"))[:300]})
        elif event.get("type") == "result":
            summary["final_text"] = event.get("result")
            summary["is_error"] = event.get("is_error")
    return summary


def isolation_problems(summary, model):
    problems = []
    if summary["tools"] != ["Read"]:
        problems.append(f"unexpected tools: {summary['tools']}")
    if summary["mcp_servers"]:
        problems.append(f"MCP servers present: {summary['mcp_servers']}")
    if summary["models"] != [model]:
        problems.append(f"unexpected models: {summary['models']}")
    return problems


def check_version():
    found = subprocess.run([str(CLI), "--version"], env=clean_env(), check=True,
                           capture_output=True, text=True).stdout.split()[0]
    if found != CLI_VERSION:
        sys.exit(f"STOP: version {found}, expected {CLI_VERSION}")


def generate(run_id, model, prompt_path, documents, output_dir):
    target = output_dir / run_id
    # Nunca pisa una corrida existente
    target.mkdir(parents=True)
    folder = Path(tempfile.mkdtemp(prefix="run_"))
    try:
        for document in documents:
            shutil.copy(document, folder / document.name)
        prompt = prompt_path.read_text(encoding="utf-8").strip()
        date = datetime.now(timezone.utc).isoformat(timespec="seconds")
        result, seconds = execute(prompt, model, folder, target / "stream.jsonl")
    finally:
        shutil.rmtree(folder)

    summary = summarize(target / "stream.jsonl")
    (target / "out.txt").write_text(summary.pop("final_text") or "", encoding="utf-8")
    meta = {
        "run": run_id, "date_utc": date, "seconds": seconds, "model": model,
        "effort": EFFORT, "cli_version": CLI_VERSION, "flags": FLAGS,
        "switches": SWITCHES, "exit_code": result.returncode,
        "stderr": result.stderr[-2000:],
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "documents_sha256": {
            d.name: hashlib.sha256(d.read_bytes()).hexdigest() for d in documents},
        "isolation_problems": isolation_problems(summary, model), **summary,
    }
    (target / "meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def main():
    check_version()
    # Alterna modelos y prompts para repartir cualquier cambio del servicio
    for number in range(1, RUNS_PER_PROMPT + 1):
        for name, prompt_path in PROMPTS.items():
            for alias, model in MODELS.items():
                meta = generate(f"{alias}_{name}{number}", model, prompt_path,
                                DOCUMENTS, OUTPUT_DIR)
                print(meta["run"], meta["seconds"], "s, problems:",
                      meta["isolation_problems"])
                if meta["isolation_problems"] or meta["exit_code"] or meta["is_error"]:
                    sys.exit(f"STOP: check {meta['run']}")


if __name__ == "__main__":
    main()
