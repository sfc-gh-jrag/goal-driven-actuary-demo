"""Three layout options for the exec app's 'who is reaching whom' view: hub, swimlanes, orbit.
Same story sequence and engine in all three; only node positions and styling differ. Output: self-contained HTML.
    python3 build.py   ->  option_a_hub.html, option_b_lanes.html, option_c_orbit.html
"""
import base64, json, pathlib

HERE = pathlib.Path(__file__).parent
ICON = pathlib.Path("/Users/jrag/Library/CloudStorage/GoogleDrive-jeevan.rag@snowflake.com/My Drive/5_Best_Practices/Icons/Snowflake_Icon.png")
SNOW = "data:image/png;base64," + base64.b64encode(ICON.read_bytes()).decode()

NODES = {  # id: (label, role line, group)
    "cos": ("Chief of Staff Bot", "Coordinator", "cos"),
    "dq": ("Data Quality Bot", "Data trust", "bot"), "trend": ("Trend Analyst Bot", "Cost drivers", "bot"),
    "res": ("Reserving Bot", "Prices options", "bot"), "fin": ("FinOps Bot", "Compute cost", "bot"),
    "fix": ("Fix-it Bot", "Code fixes", "bot"),
    "ca": ("Chief Actuary", "Owns the goal", "human"), "ds": ("Data Steward", "Owns claims data", "human"),
    "co": ("Code owner", "Reviews code", "human"), "um": ("UM Director", "Owns UM policy", "human"),
    "snow": ("Snowflake", "Claims data · MLR", "sys"), "jira": ("Jira", "Incidents", "sys"),
    "gh": ("GitHub", "Code · release", "sys"), "umapp": ("UM application", "Policies", "sys"),
}
# kind: brief (CoS -> bot), reply (bot -> CoS), ask (bot -> person, via Slack/GitHub/UM app), ok (person approves), act (bot -> system), event
SCENES = [
    ("The goal", [
        ("event", "snow", "cos", "Meeting transcript arrives", "Q1 MA Pricing Review: four leaders, eleven lines"),
        ("ask", "cos", "ca", "Asks the Chief Actuary to approve one goal", "Keep MA MLR at 86–87%, never below the 85% floor · via Slack"),
        ("ok", "ca", "cos", "Chief Actuary approves", "“approve” · the goal is hers"),
        ("act", "cos", "snow", "Makes the goal live and starts watching MLR", "Checked after every month-end close"),
    ]),
    ("Data problem", [
        ("event", "snow", "cos", "MLR jumps to 88.4%: out of band", "The goal watch wakes the Chief of Staff Bot"),
        ("brief", "cos", "dq", "Briefs the Data Quality Bot first", "“Could this be bad data?” Trust the data before acting on it"),
        ("act", "dq", "snow", "Finds 1,842 claim lines loaded twice", "A vendor resent September's file"),
        ("act", "dq", "jira", "Logs a data incident", "This run's ticket, with MLR before and after"),
        ("reply", "dq", "cos", "Reports back: duplicates, not cost", "Removing them puts MLR back at 86.83%"),
        ("ask", "cos", "ds", "Asks the Data Steward to approve the cleanup", "Only the copies go; the original file stays · via Slack"),
        ("ok", "ds", "cos", "Data Steward approves", "“approve”"),
        ("brief", "cos", "dq", "Asks the Data Quality Bot to clean up", ""),
        ("act", "dq", "snow", "Quarantines the duplicates: MLR 86.83%", "Back in band. No pricing action needed"),
        ("act", "dq", "jira", "Resolves the incident", "Before/after on the ticket"),
        ("brief", "cos", "fix", "Briefs the Fix-it Bot", "Make sure the same file can't load twice"),
        ("act", "fix", "gh", "Opens a code change", "A guard that rejects repeat files"),
        ("ask", "fix", "co", "Asks the code owner to review", "via GitHub"),
        ("ok", "co", "gh", "Code owner approves and merges", ""),
        ("act", "gh", "snow", "Releases the fix to production", "Automatic after the merge"),
    ]),
    ("Cost problem", [
        ("event", "snow", "cos", "February close: MLR 88.7%", "Out of band again"),
        ("brief", "cos", "dq", "Checks the data first, as always", ""),
        ("reply", "dq", "cos", "Data is clean: this is real cost", "Every check passes"),
        ("brief", "cos", "trend", "Briefs the cost team together", "Trend, Reserving and FinOps, in parallel", ["res", "fin"]),
        ("act", "trend", "snow", "Infusion claims up 27% at one provider", "The driver"),
        ("act", "res", "snow", "Prices four options", "Best lands at 86.5%; one breaks the 85% floor and is refused"),
        ("act", "fin", "snow", "Prices a targeted rerun", "Compute cost for the analysis"),
        ("reply", "res", "cos", "Options priced, floor checked", ""),
        ("ask", "cos", "ca", "Asks the Chief Actuary to choose", "Recommends steering infusions to lower-cost sites · via Slack"),
        ("ok", "ca", "cos", "Chief Actuary approves the site-of-care option", "“approve OPT-1”"),
        ("act", "cos", "umapp", "Files it for the UM team", "Upstream, where utilization management runs"),
        ("ok", "um", "umapp", "UM Director accepts the policy", "In the team's own system"),
        ("act", "cos", "umapp", "Activates the policy", ""),
        ("act", "cos", "snow", "Turns on savings monitoring", "Tracked against a 40/75/90% ramp"),
    ]),
]

LAYOUTS = {
    # x, y in % of the stage
    "a_hub": dict(title="Option A · Hub and spoke", note="The Chief of Staff Bot at the centre-left, people on the left, Specialist Bots in the middle, systems on the right.",
        pos={"cos": (31, 50), "ca": (8, 22), "ds": (8, 41), "co": (8, 60), "um": (8, 79),
             "dq": (56, 16), "trend": (56, 33), "res": (56, 50), "fin": (56, 67), "fix": (56, 84),
             "snow": (86, 22), "jira": (86, 41), "gh": (86, 60), "umapp": (86, 79)},
        heads=[("People", 8), ("Specialist Bots", 56), ("Systems", 86)]),
    "b_lanes": dict(title="Option B · Swimlanes", note="One lane each for people, the Chief of Staff Bot, the Specialist Bots and the systems. Every hand-off crosses lanes.",
        pos={"ca": (24, 14), "ds": (44, 14), "co": (64, 14), "um": (84, 14), "cos": (54, 38),
             "dq": (20, 62), "trend": (37, 62), "res": (54, 62), "fin": (71, 62), "fix": (88, 62),
             "snow": (24, 87), "jira": (44, 87), "gh": (64, 87), "umapp": (84, 87)},
        lanes=[("People", 14), ("Chief of Staff", 38), ("Specialist Bots", 62), ("Systems", 87)]),
    "c_orbit": dict(title="Option C · Orbit", note="The Chief of Staff Bot in the middle, Specialist Bots around it, people above and systems below on the outer ring.",
        pos={"cos": (50, 50), "dq": (31, 37), "trend": (50, 27), "res": (69, 37), "fin": (66, 64), "fix": (34, 64),
             "ca": (14, 15), "ds": (38, 9), "co": (62, 9), "um": (86, 15),
             "snow": (14, 86), "jira": (38, 92), "gh": (62, 92), "umapp": (86, 86)},
        rings=True),
}

PAGE = open(HERE / "template.html").read()
for key, lay in LAYOUTS.items():
    html = (PAGE.replace("__VARIANT__", key).replace("__TITLE__", lay["title"]).replace("__NOTE__", lay["note"]).replace("__SNOW__", SNOW)
            .replace("__DATA__", json.dumps({"nodes": NODES, "scenes": SCENES, "layout": {k: v for k, v in lay.items() if k not in ("title", "note")},
                                               "variant": key})))
    out = HERE / {"a_hub": "option_a_hub.html", "b_lanes": "option_b_lanes.html", "c_orbit": "option_c_orbit.html"}[key]
    out.write_text(html)
    print(out)
