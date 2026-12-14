# agent-authorization-audit-checker

A small checker for one audit question: when an agent tool call was approved or denied, is there a decision record joined to that specific call?

Feed it a JSON trace. It flags tool calls with no authorization decision joined by call id, decision records with no decider type, and policy decisions with no policy id or version. A denied call never executes, so it often has no tool span. If the trace still carries the proposed call, this flags the missing decision. If neither the call nor the decision was recorded, there is nothing here to flag.

This is a prototype. It isn't production code, and nothing here is deployed anywhere. There's no employer code in the repo, and no architecture, prompts, thresholds, or customer detail either. The decision shape it checks is the one I proposed in the OpenTelemetry GenAI semantic conventions discussion in [issue #766](https://github.com/open-telemetry/semantic-conventions-genai/issues/766). It's still a proposal under discussion, not an adopted convention. This repository is a personal prototype, not an OpenTelemetry project, and it shouldn't be read as endorsed by OpenTelemetry or by my employer.

## Run it

Python standard library only. Tests need pytest.

```bash
python -m checker.check examples/clean.json
python -m checker.check examples/gaps.json
python -m pytest tests/
```

Exit code 0 means no findings. Exit code 1 means findings were printed as JSON. Exit code 2 means the input could not be read.

## Input shape

A JSON list of events, or an object with an `events` list. Tool calls carry `gen_ai.tool.name` and `gen_ai.tool.call.id`. Decision events are named `gen_ai.authorization.decision` and join to the call by `gen_ai.tool.call.id`. See `examples/` for both a clean trace and one with gaps.

## What it checks

- Missing decision record: a tool call with no decision joined to it
- Missing decider: a decision record with no `gen_ai.authorization.decider.type`
- Missing policy: a `policy_engine` decision missing the policy id, the version, or both. The checker enforces this for `policy_engine` decisions only
- Missing outcome: an outcome that isn't `approved` or `denied`

It checks correlation in telemetry. Telemetry isn't the audit log, and this checker can't prove a durable record exists behind a decision id. It also can't see calls that were never recorded in the trace you give it. It joins on call id only, so traces where no call id was supplied will read as gaps, and a decision with no call id is flagged as unjoinable. A decision with a call id but no tool call event returns no findings, which is right for a denial with no execution span.

## License

Apache License 2.0. See the `LICENSE` file.
