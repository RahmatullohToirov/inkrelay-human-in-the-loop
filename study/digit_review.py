"""Validate a browser decision stream by regenerating each successive query."""

from inkrelay import Conflict
from .digits import POLICIES, recorded_digits, results_for, session
from .pen import GALLERIES
from .evaluate import BUDGET


def reconstruct(writer, gallery, policy, answers):
    if gallery not in GALLERIES or policy not in POLICIES:
        raise ValueError("Invalid gallery or selection policy")
    page = next((p for p in recorded_digits() if p["writer"] == writer), None)
    if page is None:
        raise ValueError("Unknown digit group")
    if not isinstance(answers, list) or len(answers) != BUDGET:
        raise ValueError("Incomplete digit review")
    agent = session(page["pool"], gallery, policy)
    for pair in answers:
        q = agent.next()
        if not isinstance(pair, list) or len(pair) != 2 or pair[0] != q.key:
            raise ValueError("The submitted stream does not follow the selected policy")
        agent.answer(q, pair[1])
    return page, agent


def import_digits(data, journal):
    if (
        data.get("task") != "digits"
        or data.get("budget") != BUDGET
        or type(data.get("budget")) is not int
    ):
        raise ValueError("Expected an eight-item digit review")
    writer, gallery, policy = (
        data.get("writer"),
        data.get("gallery"),
        data.get("policy"),
    )
    _, agent = reconstruct(writer, gallery, policy, data.get("answers"))
    return agent.seal(journal, name="/".join(("digits", writer, gallery, policy)))


def report_digits(state):
    state.result()
    _, writer, gallery, policy = state.plan.name.split("/")
    if (
        state.version != BUDGET + 1
        or state.plan.budget != BUDGET
        or len(state.plan.tasks) != BUDGET
        or list(state.answers) != [t.key for t in state.plan.tasks]
    ):
        raise Conflict("Unexpected digit history")
    pairs = [[t.key, state.answers[t.key]] for t in state.plan.tasks]
    page, agent = reconstruct(writer, gallery, policy, pairs)
    if state.plan != agent.plan(name=state.plan.name):
        raise Conflict("Archived proposal differs from replay")
    truth = {str(a["sample"]): a["truth"] for a in page["pool"]}
    result = results_for(page, gallery, agent.history)
    result.update(
        policy=policy,
        matched=sum(truth[k] == v for k, v in pairs),
        abstained=sum(v is None for _, v in pairs),
        reviewed=len(pairs),
    )
    return result
