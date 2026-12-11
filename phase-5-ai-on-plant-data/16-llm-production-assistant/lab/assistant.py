"""Production assistant: the Claude tool-use loop around the read-only tools.

Real run (requires ANTHROPIC_API_KEY, NOT run in this repo):
    export ANTHROPIC_API_KEY=...        # never commit the key
    uv run --with anthropic --with scikit-learn python assistant.py \
        "Why did shift 2's OEE drop yesterday?"

Offline runs that need no key and make no network call:
    --dry-run   print the first request body that would be sent, then stop
    --scripted  replace the model with a hard-coded script of tool calls, so you
                can watch the loop run the real tools. The final text in this mode
                is a fixed placeholder, NOT an answer written by an LLM.
"""

from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace

from tools import TOOLS, run_tool

MODEL = "claude-sonnet-5-5"   # model ID from the Claude models overview, Dec 2026
TODAY = "2026-12-11"          # fixed so the demo data lines up; use date.today() in production

SYSTEM = f"""You are the production assistant for a bottle-filling line with a Filler FX-200.
Today is {TODAY}. Production days start at 06:00; shift 1 is 06:00-14:00,
shift 2 is 14:00-22:00, shift 3 is 22:00-06:00.
Answer with numbers from the tools, never from memory. Compare against other shifts
before calling something a drop. When you name a cause or a fix, cite the manual
section you got it from, for example (FX-200 manual §5). If the tools do not
contain the answer, say so. You can only read data; you cannot change the machine."""


def ask(client, question: str, max_turns: int = 8) -> str:
    messages = [{"role": "user", "content": question}]
    for turn in range(max_turns):
        response = client.messages.create(
            model=MODEL, max_tokens=2048, system=SYSTEM, tools=TOOLS, messages=messages,
        )
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # 1. keep Claude's turn exactly as it came back
        messages.append({"role": "assistant", "content": response.content})
        # 2. run every tool_use block and answer each one with a tool_result block
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            output, is_error = run_tool(block.name, block.input)
            print(f"[turn {turn + 1}] {block.name}({json.dumps(block.input)}) "
                  f"-> {len(output)} chars{' ERROR' if is_error else ''}", file=sys.stderr)
            results.append({"type": "tool_result", "tool_use_id": block.id,
                            "content": output, "is_error": is_error})
        # 3. tool results go back as the next user message, results first
        messages.append({"role": "user", "content": results})
    return "Stopped: too many tool calls without a final answer."


class ScriptedClient:
    """Stand-in for anthropic.Anthropic() that replays a fixed list of tool calls."""

    SCRIPT = [
        [("get_oee_per_shift", {"date_from": "2026-12-09", "date_to": "2026-12-10"})],
        [("list_downtime", {"day": "2026-12-10", "shift": 2})],
        [("search_manual", {"query": "repeated A21 capper torque fault"})],
    ]

    def __init__(self):
        self.messages = SimpleNamespace(create=self._create)
        self.step = 0

    def _create(self, **kw):
        if self.step < len(self.SCRIPT):
            calls = self.SCRIPT[self.step]
            self.step += 1
            blocks = [SimpleNamespace(type="tool_use", id=f"toolu_demo_{self.step}_{i}",
                                      name=n, input=a) for i, (n, a) in enumerate(calls)]
            return SimpleNamespace(stop_reason="tool_use", content=blocks)
        n_results = sum(1 for m in kw["messages"] if m["role"] == "user"
                        and isinstance(m["content"], list))
        text = (f"[scripted mode: {n_results} tool results were sent back; a real model "
                "would now write the answer from them]")
        return SimpleNamespace(stop_reason="end_turn",
                               content=[SimpleNamespace(type="text", text=text)])


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    question = args[0] if args else "Why did shift 2's OEE drop yesterday?"

    if "--dry-run" in sys.argv:
        body = {"model": MODEL, "max_tokens": 2048, "system": SYSTEM, "tools": TOOLS,
                "messages": [{"role": "user", "content": question}]}
        print(json.dumps(body, indent=2)[:1500], "\n... (truncated)")
        return

    if "--scripted" in sys.argv:
        client = ScriptedClient()
    else:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            sys.exit("Set ANTHROPIC_API_KEY first, or use --dry-run / --scripted.")
        import anthropic
        client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY from the environment

    print(ask(client, question))


if __name__ == "__main__":
    main()
