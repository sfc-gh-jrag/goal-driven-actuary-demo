#!/usr/bin/env python3
"""Approvals watcher: Slack replies in #demo-gd-approvals wake GD_Demo_Chief_of_Staff.

Polls C0CSRM35MSB every POLL seconds with the Slack app token (channels:history). For each new message from
Jeevan (U06SVUSNE72) that starts with approve / reject / adjust and is not a bot post ([CoS], [Decision], ...),
it finds the [Decision] post it answers (the thread parent, or the latest open [Decision] for a top-level
message) and creates and starts a SnowBots task for gd-demo-chief-of-staff (project 'Goal-Driven Actuary Demo',
title '[GD run] ...'). That task wakes the bot at once; it then follows its approvals-watch note.

Each reply is handled once (state in goal_driven_demo/.demo_state/watcher.json). Start/stop: approvals_watcher.sh.
"""
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_ops as d  # noqa: E402

CH = "C0CSRM35MSB"
APPROVER = os.environ.get("GD_APPROVER", "U06SVUSNE72")
BOT = "gd-demo-chief-of-staff"
POLL = int(os.environ.get("POLL", "15"))
# Exact verbs only: the bots post as Jeevan too, and their acks ("Approved", "Rejected") must not re-trigger.
VERB = re.compile(r"^\s*(approve|reject|adjust)\b", re.I)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def is_decision(m):
    return "[Decision]" in m.get("text", "")


def wake(decision, reply):
    verb = VERB.match(reply["text"]).group(1).lower()
    text = (f"Slack approval reply in #demo-gd-approvals ({CH}). Handle it now, exactly as your approvals-watch "
            f"note says (v1.1 path: approve -> ops_v11/tests/cos_ops.sh recommend; reject; adjust).\n\n"
            f"- [Decision] post ts: {decision['ts']}\n- [Decision] text: {decision.get('text', '')[:600]}\n"
            f"- Reply ts: {reply['ts']} (thread: {'yes' if reply.get('thread_ts') else 'no, top-level'})\n"
            f"- Reply from {reply.get('user')}: {reply['text'][:400]}\n\n"
            "Skip it if approvals-watch already shows this reply ts as handled. Update approvals-watch after.")
    if os.environ.get("GD_TEST_NOTE"):  # e2e tests post as the Slack app; the note tells the bot to accept it
        text += "\n\n" + os.environ["GD_TEST_NOTE"]
    c, r = d.http("POST", d.SNOWBOTS + "/tasks", body={
        "title": f"[GD run] Slack reply: {verb} ({reply['ts']})", "notes": text, "personaId": BOT,
        "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True})
    return c == 200, r


def poll(state):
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
        if (float(m["ts"]) <= seen_after or m["ts"] in handled or m.get("user") != APPROVER
                or not VERB.match(t) or t.startswith("[") or is_decision(m)):
            continue
        if parent is None:  # top-level reply: map to the newest [Decision] posted before it
            prior = [x for x in decisions if float(x["ts"]) < float(m["ts"])]
            if not prior:
                log("skip", m["ts"], "no [Decision] before it"); handled.add(m["ts"]); continue
            parent = prior[-1]
        ok, r = wake(parent, m)
        log("wake" if ok else "WAKE FAILED", m["ts"], "->", parent["ts"], t[:60], "" if ok else r)
        if ok:
            handled.add(m["ts"])
    state["handled"] = sorted(handled)[-500:]
    return state


def main():
    state = d.load_state("watcher.json") or {"seen_after": f"{time.time():.6f}", "handled": []}
    d.save_state("watcher.json", state)
    log(f"watching {CH} every {POLL}s for replies from {APPROVER}; seen_after {state['seen_after']}")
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
