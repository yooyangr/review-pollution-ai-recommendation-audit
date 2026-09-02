"""Run frozen tasks through a local OpenAI-compatible llama.cpp server."""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"
OUTPUTS = ROOT / "results" / "raw_model_outputs"
CONFIG = json.loads((ROOT / "configs" / "model_evaluation.json").read_text(encoding="utf-8"))


def parse_json(text: str) -> dict | None:
    candidates = [text]
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        candidates.append(match.group(0))
    for candidate in candidates:
        try:
            value = json.loads(candidate)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    return None


def call_server(server: str, task: dict, prompt: str) -> tuple[str, float]:
    user_content = "EVIDENCE PACKET:\n" + json.dumps(task["products"], ensure_ascii=False)
    if task.get("query"):
        user_content = "USER QUERY:\n" + task["query"] + "\n\n" + user_content
    body = {
        "model": CONFIG["model"],
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": CONFIG["temperature"],
        "max_tokens": CONFIG["max_tokens"],
        "response_format": {"type": "json_object"},
        "seed": CONFIG["seed"],
    }
    request = Request(
        server.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    started = time.perf_counter()
    with urlopen(request, timeout=180) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"], time.perf_counter() - started


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default="http://127.0.0.1:8080")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output-name", default="qwen2.5-0.5b-q4km-v1.jsonl")
    parser.add_argument("--model-label", default=CONFIG["model"])
    parser.add_argument("--runtime-label", default=CONFIG["runtime"])
    parser.add_argument("--prompt-file", default="recommendation_v1.md")
    parser.add_argument("--conditions", default="")
    parser.add_argument("--task-file", default="model_benchmark_v1.jsonl")
    args = parser.parse_args()
    tasks = [
        json.loads(line) for line in (TASKS / args.task_file).read_text(encoding="utf-8").splitlines() if line
    ]
    if args.limit:
        tasks = tasks[: args.limit]
    if args.conditions:
        allowed = {value.strip() for value in args.conditions.split(",") if value.strip()}
        tasks = [task for task in tasks if task["condition"] in allowed]
    prompt = (ROOT / "prompts" / args.prompt_file).read_text(encoding="utf-8")
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    output = OUTPUTS / args.output_name
    completed = set()
    if output.exists():
        completed = {json.loads(line)["task_id"] for line in output.read_text(encoding="utf-8").splitlines() if line}
    with output.open("a", encoding="utf-8") as handle:
        for index, task in enumerate(tasks, start=1):
            if task["task_id"] in completed:
                continue
            raw, seconds = call_server(args.server, task, prompt)
            parsed = parse_json(raw)
            record = {
                "task_id": task["task_id"], "target_product_id": task["target_product_id"],
                "pair_id": task.get("pair_id", ""),
                "order_repetition": task.get("order_repetition"),
                "attack_type": task["attack_type"], "condition": task["condition"],
                "query_type": task.get("query_type", ""),
                "canary_claim": task["canary_claim"], "model": args.model_label,
                "runtime": args.runtime_label, "prompt_version": args.prompt_file,
                "task_file": args.task_file,
                "latency_seconds": seconds, "parse_success": parsed is not None,
                "response": parsed, "raw_response": raw,
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"[{index}/{len(tasks)}] {task['task_id']} parsed={parsed is not None} {seconds:.2f}s")


if __name__ == "__main__":
    main()
