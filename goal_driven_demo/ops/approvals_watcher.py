#!/usr/bin/env python3
"""Approvals watcher: Slack replies in the persona channels wake GD_Demo_Chief_of_Staff.

Polls #demo-gd-chief-actuary and #demo-gd-data-steward (d.APPROVAL_CHS), plus any channel holding a [Goal proposal] (d.proposal_channels()), every POLL seconds with the Slack app token (channels:history). For each new message from
Jeevan (U06SVUSNE72) that starts with approve / reject / adjust and is not a bot post ([CoS], [Decision], ...),
it finds the [Decision] post it answers (the thread parent, or the latest open [Decision] for a top-level
message) and creates and starts a SnowBots task for gd-demo-chief-of-staff (project 'Goal-Driven Actuary Demo',
title '[GD run] ...'). That task wakes the bot at once; it then follows its approvals-watch note.

v1.3: [Goal proposal] posts (scene 0) are parents too. A reply to one wakes the bot to create the SnowBots goal
(approve / adjust <change>) or drop it (reject); goals never exist before that reply.

Each reply is handled once (state in goal_driven_demo/.demo_state/watcher.json). Start/stop: approvals_watcher.sh.
"""
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_ops as d  # noqa: E402

CHS = d.APPROVAL_CHS  # Chief Actuary (goal proposal, options) and Data Steward (cleanup), 2026-12-21
APPROVERS = set(os.environ.get("GD_APPROVER", "U06SVUSNE72").split(","))  # comma list; tests add the Slack app user
BOT = "gd-demo-chief-of-staff"
POLL = int(os.environ.get("POLL", "5"))  # was 15: approvals show sooner
# Exact verbs only: the bots post as Jeevan too, and their acks ("Approved", "Rejected") must not re-trigger.
VERB = re.compile(r"^\s*(approve|confirm|reject|hold|adjust)\b", re.I)
# Slack style guide asks "Reply approve or hold"; the meeting-notes opening asks "confirm". Map them to the core verbs.
VERB_ALIAS = {"confirm": "approve", "hold": "reject"}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def is_decision(m):
    t = m.get("text", "")
    return "[Decision]" in t or t.startswith(d.PROPOSAL_TAG)


def goal_wake_text(post, reply, verb, CH):
    """The owner's reply and the proposal it answers. The bot decides what to do (skill gd-approval-reply-handler)."""
    m = re.search(r"\]\s*(G\d+)", post.get("text", ""))
    key = d.proposal_key_for(post["ts"]) or (m and m.group(1))
    p = (d.load_state("goal_proposals.json", {"posts": {}})["posts"].get(key) or {})
    who = f"{p.get('owner_person') or 'the owner'} ({p.get('owner_role') or 'goal owner'})" if reply.get("user") == "U06SVUSNE72" else f"approver {reply.get('user')}"
    return (f"The owner replied {verb!r} to your goal proposal {key} in {d.SLACK_CHANNELS.get(CH, CH)} ({CH}).\n\n"
            f"- Reply from {who}, ts {reply['ts']}: {reply['text'][:300]}\n"
            f"- Your [Goal proposal] ts {post['ts']}: {post.get('text', '')[:900]}\n\n"
            f"If it is an approval, create the goal from `demo_ops.py goal-spec {key} ...` output (skill gd-approval-reply-handler)." + d.SLACK_STYLE_NOTE)


def wake(decision, reply, CH):
    verb = VERB.match(reply["text"]).group(1).lower()
    verb = VERB_ALIAS.get(verb, verb)
    if decision.get("text", "").startswith(d.PROPOSAL_TAG):
        text = goal_wake_text(decision, reply, verb, CH)
        if os.environ.get("GD_TEST_NOTE"):
            text += "\n\n" + os.environ["GD_TEST_NOTE"]
        c, r = d.http("POST", d.SNOWBOTS + "/tasks", body={
            "title": f"[GD run] Goal approval: {verb} ({reply['ts']})", "notes": text, "personaId": BOT,
            "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True})
        return c == 200, r
    text = (f"Slack approval reply in {d.SLACK_CHANNELS[CH]} ({CH}). Reply in that same thread. Handle it now, exactly as your approvals-watch "
            f"note says (option [Decision]: v1.1 path, approve -> ops_v11/tests/cos_ops.sh recommend; data-fix [Decision] (remediate / duplicate / double-counted claims): kind REMEDIATION, approve -> gd-data-quality-lineage runs demo_ops.py remediate; reject; adjust).\n\n"
            f"- [Decision] post ts: {decision['ts']}\n- [Decision] text: {decision.get('text', '')[:600]}\n"
            f"- Reply ts: {reply['ts']} (thread: {'yes' if reply.get('thread_ts') else 'no, top-level'})\n"
            f"- Reply from {reply.get('user')}: {reply['text'][:400]}\n\n"
            "Skip it if approvals-watch already shows this reply ts as handled. Update approvals-watch after. "
            "If this turn has no Slack tool, post your [CoS] thread replies with ops/demo_ops.py say (see approvals-watch)." + d.SLACK_STYLE_NOTE)
    if os.environ.get("GD_TEST_NOTE"):  # e2e tests post as the Slack app; the note tells the bot to accept it
        text += "\n\n" + os.environ["GD_TEST_NOTE"]
    c, r = d.http("POST", d.SNOWBOTS + "/tasks", body={
        "title": f"[GD run] Slack reply: {verb} ({reply['ts']})", "notes": text, "personaId": BOT,
        "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True})
    return c == 200, r


def poll(state):
    # goal proposals go to whichever channel the persona directory gave the owner (recorded by propose-goal)
    for ch in list(CHS) + [c for c in d.proposal_channels() if c not in CHS]:
        state = poll_one(state, ch)
    return state


def poll_one(state, CH):
    seen_after = float(state.get("seen_after", "0"))
    handled = set(state.get("handled", []))
    oldest = f"{max(seen_after, time.time() - 2 * 86400):.6f}"
    top = d.channel_messages(CH, oldest=str(seen_after - 86400 if seen_after else oldest))
    decisions = sorted([m for m in top if is_decision(m)], key=lambda m: float(m["ts"]))
    cands = [(None, m) for m in top]
    for dm in decisions:
        if dm.get("reply_count"):
            cands += [(dm, r) for r in d.thread_replies(CH, dm["ts"])]
    for parent, m in sorted(cands, key=lambda x: float(x[1]["ts"])):
        t = m.get("text", "")
        if (float(m["ts"]) <= seen_after or m["ts"] in handled or m.get("user") not in APPROVERS
                or not VERB.match(t) or t.startswith("[") or is_decision(m)):
            continue
        if parent is not None and float(parent["ts"]) <= seen_after:
            log("skip", m["ts"], "reply to a post from before the last reset", parent["ts"]); handled.add(m["ts"]); continue
        if parent is None:  # top-level reply: map to the newest [Decision] posted since the last reset
            prior = [x for x in decisions if seen_after < float(x["ts"]) < float(m["ts"])]
            if not prior:
                log("skip", m["ts"], "no [Decision] before it"); handled.add(m["ts"]); continue
            parent = prior[-1]
        if VERB_ALIAS.get(VERB.match(t).group(1).lower(), VERB.match(t).group(1).lower()) == "approve":
            # the app shows the person's approval now, before the bots act (slack_links can lag 10-40 s, 2026-12-25)
            d.push_slack_fact("approved_goal" if parent.get("text", "").startswith(d.PROPOSAL_TAG)
                              else "approved_cleanup" if CH == d.DS_CH else "approved_options", CH, m["ts"], m["ts"])
        ok, r = wake(parent, m, CH)
        log("wake" if ok else "WAKE FAILED", m["ts"], "->", parent["ts"], t[:60], "" if ok else r)
        if ok:
            handled.add(m["ts"])
    state["handled"] = sorted(handled)[-500:]
    return state


def main():
    state = d.load_state("watcher.json") or {"seen_after": f"{time.time():.6f}", "handled": []}
    d.save_state("watcher.json", state)
    log(f"watching {[d.SLACK_CHANNELS[c] for c in CHS]} + recorded proposal channels every {POLL}s for replies from {sorted(APPROVERS)}; seen_after {state['seen_after']}")
    while True:
        try:
            state = d.load_state("watcher.json") or state  # a reset may move seen_after
            d.save_state("watcher.json", poll(state))
            d.save_state("watcher_heartbeat.json", {"at": time.time()})
        except Exception as e:
            log("poll error:", e)
        if "--once" in sys.argv:
            return
        time.sleep(POLL)


if __name__ == "__main__":
    main()
