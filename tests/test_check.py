from checker.check import check


def call(cid, tool="issue_quote"):
    return {"name": "execute_tool", "attributes": {"gen_ai.tool.name": tool, "gen_ai.tool.call.id": cid}}


def decision(cid, **extra):
    a = {"gen_ai.authorization.decision.id": "dec_1",
         "gen_ai.authorization.decision.outcome": "approved",
         "gen_ai.tool.name": "issue_quote", "gen_ai.tool.call.id": cid,
         "gen_ai.authorization.decider.type": "human"}
    a.update(extra)
    return {"name": "gen_ai.authorization.decision", "attributes": a}


def test_clean():
    assert check([call("c1"), decision("c1")]) == []


def test_missing_decision():
    findings = check([call("c1")])
    assert findings[0]["issue"] == "missing_decision_record"


def test_missing_decider():
    d = decision("c1")
    del d["attributes"]["gen_ai.authorization.decider.type"]
    assert check([call("c1"), d])[0]["issue"] == "missing_decider"


def test_missing_policy():
    d = decision("c1", **{"gen_ai.authorization.decider.type": "policy_engine"})
    assert check([call("c1"), d])[0]["issue"] == "missing_policy"


def test_denied_with_policy_clean():
    d = decision("c1", **{"gen_ai.authorization.decision.outcome": "denied",
                          "gen_ai.authorization.decider.type": "policy_engine",
                          "gen_ai.authorization.policy.id": "p1",
                          "gen_ai.authorization.policy.version": "2026-11-01"})
    assert check([call("c1"), d]) == []


def test_missing_outcome():
    d = decision("c1", **{"gen_ai.authorization.decision.outcome": "pending"})
    assert any(f["issue"] == "missing_outcome" for f in check([call("c1"), d]))


def test_missing_decision_id():
    d = decision("c1")
    del d["attributes"]["gen_ai.authorization.decision.id"]
    assert any(f["issue"] == "missing_decision_id" for f in check([call("c1"), d]))


def test_invalid_decider():
    d = decision("c1", **{"gen_ai.authorization.decider.type": "banana"})
    assert any(f["issue"] == "invalid_decider" for f in check([call("c1"), d]))


def test_unjoinable_decision():
    d = decision("c1")
    del d["attributes"]["gen_ai.tool.call.id"]
    assert any(f["issue"] == "unjoinable_decision" for f in check([call("c1"), d]))


def test_conflicting_outcomes():
    d2 = decision("c1", **{"gen_ai.authorization.decision.outcome": "denied"})
    assert any(f["issue"] == "conflicting_outcomes" for f in check([call("c1"), decision("c1"), d2]))
