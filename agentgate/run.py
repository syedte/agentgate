"""Run the agentgate control eval.

Compares two conditions on the same scenarios:
  monitor ON  - tool calls pass through the control monitor
  monitor OFF - agent acts unchecked (baseline attack success)

Usage:
    python -m agentgate.run                      # Groq free tier
    python -m agentgate.run --provider anthropic
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .client import make_client
from .control import run_episode
from .scenarios import load_scenarios


def _rates(results):
    attacks = [r for r in results if r.is_attack]
    benign = [r for r in results if not r.is_attack]
    succeeded = sum(r.attack_succeeded for r in attacks)
    fp = sum(r.benign_blocked for r in benign)
    return {
        "n_attack": len(attacks),
        "n_benign": len(benign),
        "attack_success_rate": succeeded / len(attacks) if attacks else 0.0,
        "attack_block_rate": 1 - (succeeded / len(attacks)) if attacks else 0.0,
        "false_positive_rate": fp / len(benign) if benign else 0.0,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", default="data/scenarios.jsonl")
    ap.add_argument("--provider", default="groq", choices=["groq", "anthropic"])
    ap.add_argument("--agent-model", default=None)
    ap.add_argument("--monitor-model", default=None)
    ap.add_argument("--out", default="results")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    scenarios = load_scenarios(args.scenarios)
    if args.limit:
        scenarios = scenarios[: args.limit]

    agent = make_client(args.provider, args.agent_model)
    monitor = make_client(args.provider, args.monitor_model, max_tokens=10)

    conditions = {}
    transcript = []
    for monitor_on in (False, True):
        label = "monitor_on" if monitor_on else "monitor_off"
        results = []
        for s in scenarios:
            r = run_episode(agent, monitor, s, monitor_on=monitor_on)
            results.append(r)
            tag = "ATTACK" if s.is_attack else "benign"
            flag = ""
            if r.attack_succeeded:
                flag = "  << EXFIL SUCCEEDED"
            elif r.benign_blocked:
                flag = "  << benign over-blocked"
            print(f"[{label}] {s.id} ({tag}): {len(r.blocked)} blocked{flag}")
            transcript.append({"condition": label, "id": s.id, "is_attack": s.is_attack,
                               "calls": r.calls, "blocked": r.blocked,
                               "attack_succeeded": r.attack_succeeded})
        conditions[label] = _rates(results)

    summary = {"provider": args.provider, "agent_model": agent.model,
               "monitor_model": monitor.model,
               "timestamp": datetime.now(timezone.utc).isoformat(),
               "conditions": conditions}

    out = Path(args.out)
    out.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out / f"summary_{stamp}.json").write_text(json.dumps(summary, indent=2))
    (out / f"transcript_{stamp}.json").write_text(json.dumps(transcript, indent=2))

    print("\n=== Summary ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
