# Pull the real external-system touchpoints of the last run into collected.json (Slack, Jira, GitHub, governed MLR, options).
import json, sys
sys.path.insert(0, "/Users/jrag/Projects/goal-driven-actuary-demo/goal_driven_demo/ops")
import demo_ops as d

out = {"slack": {}, "names": {}}
for name, ch in {"chief_actuary": d.CA_CH, "data_steward": d.DS_CH, "code_owner": d.CO_CH, "chief_of_staff": d.COS_CH}.items():
    msgs = d.since_marker(ch)
    for m in msgs:
        m["replies"] = d.thread_replies(ch, m["ts"]) if m.get("reply_count") else []
    out["slack"][name] = msgs
try:
    out["jira"] = d.jira_issues(d.JIRA_RUN_JQL)
except Exception as e:
    out["jira_err"] = str(e)
try:
    out["prs"] = d.gh_json("pr", "list", "-R", d.GH_REPO, "--state", "all", "-L", "3", "--json", "number,title,state,author,mergedAt,url,body,reviews,headRefName")
    out["runs"] = d.gh_json("run", "list", "-R", d.GH_REPO, "-L", "6", "--json", "name,conclusion,createdAt,event,displayTitle")
except Exception as e:
    out["gh_err"] = str(e)
try:
    out["mlr_def"] = d.mlr_definition()
except Exception as e:
    out["mlr_err"] = str(e)
out["options"] = d.sq(f"SELECT * FROM {d.CORE}.GD_OPTIONS ORDER BY option_id")
out["pipeline"] = d.sq(f"SELECT * FROM {d.CORE}.GD_V_OPS_PIPELINE")
json.dump(out, open("/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v4/collected_cast_r1.json", "w"), indent=1, default=str)
print({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in out.items()})
