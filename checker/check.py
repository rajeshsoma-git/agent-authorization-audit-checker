"""Flag agent tool calls with missing authorization decision records.

Prototype, checking a proposed shape from OpenTelemetry issue #766, not an adopted convention. Input is JSON: a list of events, or an object with an
"events" list. Tool call events carry gen_ai.tool.call.id and
gen_ai.tool.name, with an optional outcome hint. Decision events are
named gen_ai.authorization.decision and join by gen_ai.tool.call.id.
"""
import json
import sys


def load_events(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        return data.get("events", [])
    return data


def attrs(event):
    return event.get("attributes", event)


def check(events):
    calls = []
    decisions = {}
    for event in events:
        a = attrs(event)
        name = event.get("name") or a.get("name")
        if name == "gen_ai.authorization.decision":
            call_id = a.get("gen_ai.tool.call.id")
            if call_id:
                decisions.setdefault(call_id, []).append(a)
            else:
                decisions.setdefault("__unjoinable__", []).append(a)
        elif a.get("gen_ai.tool.call.id") and a.get("gen_ai.tool.name"):
            # A tool call proposal or execution record.
            if name != "gen_ai.authorization.decision":
                calls.append(a)
    findings = []
    for decision in decisions.pop("__unjoinable__", []):
        findings.append({"tool_call_id": None, "tool_name": decision.get("gen_ai.tool.name"),
                         "issue": "unjoinable_decision",
                         "detail": "Decision record has no tool call id to join on."})
    seen = set()
    for call in calls:
        call_id = call["gen_ai.tool.call.id"]
        if call_id in seen:
            continue
        seen.add(call_id)
        tool = call.get("gen_ai.tool.name")
        matched = decisions.get(call_id, [])
        if not matched:
            findings.append({
                "tool_call_id": call_id,
                "tool_name": tool,
                "issue": "missing_decision_record",
                "detail": "No authorization decision joined to this call. "
                          "If it was denied, it may never have executed.",
            })
            continue
        outcomes = {d.get("gen_ai.authorization.decision.outcome") for d in matched}
        if "approved" in outcomes and "denied" in outcomes:
            findings.append({"tool_call_id": call_id, "tool_name": tool,
                             "issue": "conflicting_outcomes",
                             "detail": "Approved and denied decisions joined to the same call."})
        for decision in matched:
            if not decision.get("gen_ai.authorization.decision.id"):
                findings.append({"tool_call_id": call_id, "tool_name": tool,
                                 "issue": "missing_decision_id",
                                 "detail": "Decision record has no decision id."})
            if decision.get("gen_ai.authorization.decider.type") not in (None, "human", "policy_engine", "system"):
                findings.append({"tool_call_id": call_id, "tool_name": tool,
                                 "issue": "invalid_decider",
                                 "detail": "Decider type is not human, policy_engine, or system."})
            if not decision.get("gen_ai.authorization.decider.type"):
                findings.append({
                    "tool_call_id": call_id,
                    "tool_name": tool,
                    "issue": "missing_decider",
                    "detail": "Decision record has no decider type.",
                })
            if decision.get("gen_ai.authorization.decider.type") == "policy_engine" and not (
                decision.get("gen_ai.authorization.policy.id")
                and decision.get("gen_ai.authorization.policy.version")
            ):
                findings.append({
                    "tool_call_id": call_id,
                    "tool_name": tool,
                    "issue": "missing_policy",
                    "detail": "Policy decision is missing the policy id, the version, or both.",
                })
            if decision.get("gen_ai.authorization.decision.outcome") not in ("approved", "denied"):
                findings.append({
                    "tool_call_id": call_id,
                    "tool_name": tool,
                    "issue": "missing_outcome",
                    "detail": "Decision record outcome is not approved or denied.",
                })
    return findings


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 1:
        print("Usage: python -m checker.check <trace.json>", file=sys.stderr)
        return 2
    try:
        events = load_events(argv[0])
        if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
            raise ValueError("events must be a list of objects")
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    findings = check(events)
    print(json.dumps({"findings": findings, "count": len(findings)}, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
