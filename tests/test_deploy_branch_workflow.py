"""deploy-branch.yml: the step that moves `deploy`, run under bash with a stub `gh`.

The step's text is read from .github/workflows/deploy-branch.yml itself. The suite has
no YAML library, so extract_step() reads the one `run: |` block of the step named
STEP_NAME and fails when that shape changes (another name, other env names, no block).
The test sets the step's env itself, so test_pinned_expressions() pins the workflow's own
expressions for it (which commit, the override) and the job's `if:`, written out below.

A stub `gh` on PATH answers each call from a table of canned replies and records it
(for a read of .github, also what the log and the summary held at that moment);
a call the table does not hold fails the case. Nothing reaches the network. The step's
other tools (bash, jq, tr) are the machine's own, as on the runner.

Each case writes out what it expects: the exit code, the write calls the step made,
and key lines of the log and of the job summary.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "deploy-branch.yml"
STEP_NAME = "Fast-forward deploy to the tested commit"
# The step's env as the workflow writes it; the test supplies these values itself.
STEP_ENV = {
    "GH_TOKEN": "${{ github.token }}",
    "REPO": "${{ github.repository }}",
    "EVENT": "${{ github.event_name }}",
    "SHA": "${{ github.event_name == 'workflow_dispatch' && github.sha || github.event.workflow_run.head_sha }}",
    "SKIP_CHECK": "${{ github.event_name == 'workflow_dispatch' && inputs.skip_web_ci_check }}",
}
JOB_NAME = "fast-forward-deploy"
# The job's `if:` (a folded block), as one line.
JOB_IF = (
    "(github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main') || "
    "(github.event_name == 'workflow_run' && "
    "github.event.workflow_run.path == '.github/workflows/web-ci.yml' && "
    "github.event.workflow_run.event == 'push' && "
    "github.event.workflow_run.head_branch == 'main' && "
    "github.event.workflow_run.head_repository.full_name == github.repository && "
    "github.event.workflow_run.conclusion == 'success')")


def extract_step(text: str) -> tuple[dict[str, str], str]:
    """STEP_NAME's env and its `run: |` block, dedented as YAML reads a literal block."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.strip() == f"- name: {STEP_NAME}"]
    assert len(starts) == 1, f"expected one step named {STEP_NAME!r}, found {len(starts)}"
    name_indent = len(lines[starts[0]]) - len(lines[starts[0]].lstrip())
    key_indent = name_indent + 2
    env, run_at = {}, None
    for j in range(starts[0] + 1, len(lines)):
        line = lines[j]
        indent = len(line) - len(line.lstrip())
        if line.strip() and indent <= name_indent:
            break
        if indent == key_indent and line.strip() == "run: |":
            run_at = j
            break
        if indent == key_indent + 2 and re.fullmatch(r"[A-Z_]+: .+", line.strip()):
            name, value = line.strip().split(": ", 1)
            env[name] = value
    assert run_at is not None, f"step {STEP_NAME!r} has no `run: |` block"
    assert list(env) == list(STEP_ENV), f"the step's env is {list(env)}; this test sets {list(STEP_ENV)}"
    body, block_indent = [], None
    for line in lines[run_at + 1:]:
        if not line.strip():
            body.append("")
            continue
        indent = len(line) - len(line.lstrip())
        if block_indent is None:
            block_indent = indent
        if indent < block_indent:
            break
        body.append(line[block_indent:])
    while body and not body[-1]:
        body.pop()
    assert body and body[0] == "set -euo pipefail", "the step no longer starts with set -euo pipefail"
    return env, "\n".join(body) + "\n"


def extract_job_if(text: str) -> str:
    """JOB_NAME's `if: >-` block, folded to one line; fails on any other shape."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line == f"  {JOB_NAME}:"]
    assert len(starts) == 1, f"expected one job {JOB_NAME!r}, found {len(starts)}"
    at = None
    for j in range(starts[0] + 1, len(lines)):
        line = lines[j]
        if line.strip() and not line.startswith("    "):
            break
        if line == "    if: >-":
            at = j
            break
    assert at is not None, f"job {JOB_NAME!r} has no `if: >-` block"
    folded = []
    for line in lines[at + 1:]:
        if not line.startswith("     "):
            break
        assert line.startswith("      ") and not line.startswith("       "), f"unexpected indent: {line!r}"
        folded.append(line.strip())
    return " ".join(folded)


STEP_ENV_FOUND, STEP = extract_step(WORKFLOW.read_text())

# A stub for `gh api`: answers from GH_STUB_ROUTES ("METHOD endpoint" -> reply) and
# appends each call to GH_STUB_LOG. A reply is {"status", "body"}, {"raw"} (text sent
# as a 200 reply) or {"transport"}. At a read of contents/.github it also records what the
# step's log (GH_STUB_STEP_LOG) and summary held at that moment.
# Like gh: --jq output is raw (jq -r); an HTTP error prints the body (unless --silent)
# and "gh: <message> (HTTP <status>)" on stderr; any failure exits 1.
GH_STUB = r'''
import json, os, subprocess, sys
args = sys.argv[1:]
if not args or args[0] != "api":
    sys.exit(f"gh stub: only `gh api` is stubbed, got {args!r}")
method, jq_expr, silent, fields, endpoint = "GET", None, False, {}, None
i = 1
while i < len(args):
    a = args[i]
    if a == "-X":
        method = args[i + 1]; i += 2
    elif a == "--jq":
        jq_expr = args[i + 1]; i += 2
    elif a in ("-f", "-F"):
        k, _, v = args[i + 1].partition("="); fields[k] = v; i += 2
    elif a == "--silent":
        silent = True; i += 1
    elif endpoint is None and not a.startswith("-"):
        endpoint = a; i += 1
    else:
        sys.exit(f"gh stub: unexpected argument {a!r}")
call = {"method": method, "endpoint": endpoint, "fields": fields}
if "/contents/.github" in endpoint:
    with open(os.environ["GH_STUB_STEP_LOG"]) as fh:
        call["log_then"] = fh.read()
    with open(os.environ["GITHUB_STEP_SUMMARY"]) as fh:
        call["summary_then"] = fh.read()
with open(os.environ["GH_STUB_LOG"], "a") as fh:
    fh.write(json.dumps(call) + "\n")
with open(os.environ["GH_STUB_ROUTES"]) as fh:
    routes = json.load(fh)
key = f"{method} {endpoint}"
if key not in routes:
    print(f"gh stub: no reply for {key}", file=sys.stderr); sys.exit(97)
reply = routes[key]
if "transport" in reply:
    print(reply["transport"], file=sys.stderr); sys.exit(1)
body = reply["raw"] if "raw" in reply else json.dumps(reply["body"])
if reply.get("status", 200) >= 400:
    if not silent:
        print(body)
    print(f"gh: {reply['body']['message']} (HTTP {reply['status']})", file=sys.stderr); sys.exit(1)
if silent:
    sys.exit(0)
if jq_expr is None:
    print(body); sys.exit(0)
r = subprocess.run(["jq", "-r", jq_expr], input=body, text=True, capture_output=True)
sys.stdout.write(r.stdout); sys.stderr.write(r.stderr); sys.exit(r.returncode)
'''

REPO = "o/r"
TESTED = "1" * 40  # the newest commit whose web-ci push run on main succeeded
NOTES = "2" * 40   # a notes commit on top of it: same build inputs
OLD = "3" * 40     # where deploy is
NEWER = "5" * 40   # a deploy that already holds the commit
TREE_T, TREE_N = "a1" * 20, "a2" * 20
WEB, WEB2, DATA, VERCEL = "b1" * 20, "b4" * 20, "b2" * 20, "b3" * 20
WF_MAIN, WF_OTHER = "c1" * 20, "c2" * 20
RUN_URL = "https://github.com/o/r/actions/runs/7"
RUNS = (f"repos/{REPO}/actions/workflows/web-ci.yml/runs"
        "?event=push&branch=main&status=success&exclude_pull_requests=true&per_page=50")
DEPLOY_REF = f"GET repos/{REPO}/git/matching-refs/heads/deploy"
PATCH = f"PATCH repos/{REPO}/git/refs/heads/deploy"
POST = f"POST repos/{REPO}/git/refs"


def ok(body):
    return {"status": 200, "body": body}


def http(status, message):
    return {"status": status, "body": {"message": message, "status": str(status)}}


def on_main(sha, status):
    return {f"GET repos/{REPO}/compare/{sha}...main": ok({"status": status})}


def deploy_at(sha):
    return {DEPLOY_REF: ok([{"ref": "refs/heads/deploy", "object": {"sha": sha}}] if sha else [])}


def compare(base, head, status):
    return {f"GET repos/{REPO}/compare/{base}...{head}": ok({"status": status})}


def entry(path, kind, sha, mode):
    return {"path": path, "mode": mode, "type": kind, "sha": sha}


def tree(web=WEB, **change):
    reply = {"sha": "x", "truncated": False, "tree": [
        entry(".github", "tree", "e0" * 20, "040000"),
        entry("data", "tree", DATA, "040000"),
        entry("vercel.json", "blob", VERCEL, "100644"),
        entry("web", "tree", web, "040000"),
    ]}
    if "truncated" in change:
        if change["truncated"] is None:
            del reply["truncated"]
        else:
            reply["truncated"] = change["truncated"]
    for e in reply["tree"]:
        if e["path"] == change.get("path"):
            e.update(change.get("set", {}))
            for k in change.get("drop", []):
                del e[k]
    if change.get("remove"):
        reply["tree"] = [e for e in reply["tree"] if e["path"] != change["remove"]]
    return ok(reply)


def run(sha, path=".github/workflows/web-ci.yml", event="push"):
    return {"path": path, "event": event, "head_branch": "main",
            "head_repository": {"full_name": REPO}, "conclusion": "success",
            "head_sha": sha, "html_url": RUN_URL}


def hand_check(runs=None, tested_tree=None, notes_tree=None):
    """Replies for the hand-run check of NOTES against TESTED."""
    return {
        f"GET {RUNS}": runs if runs is not None else ok({"workflow_runs": [run(TESTED)]}),
        f"GET repos/{REPO}/git/commits/{TESTED}": ok({"tree": {"sha": TREE_T}}),
        f"GET repos/{REPO}/git/commits/{NOTES}": ok({"tree": {"sha": TREE_N}}),
        f"GET repos/{REPO}/git/trees/{TREE_T}": tested_tree or tree(),
        f"GET repos/{REPO}/git/trees/{TREE_N}": notes_tree or tree(),
    }


def texts(*values):
    """A reply made of several JSON texts, back to back."""
    return {"raw": "".join(json.dumps(v) for v in values)}


def workflows_dir(ref, reply):
    return {f"GET repos/{REPO}/contents/.github?ref={ref}": reply}


def wf(sha):
    return ok([{"name": "ISSUE_TEMPLATE", "type": "dir", "sha": "d0" * 20},
               {"name": "workflows", "type": "dir", "sha": sha}])


AUTO_MOVE = {**on_main(TESTED, "ahead"), **deploy_at(OLD), **compare(OLD, TESTED, "ahead"), PATCH: ok({})}
HAND_MOVE = {**on_main(NOTES, "identical"), **hand_check(), **deploy_at(TESTED),
             **compare(TESTED, NOTES, "ahead"), PATCH: ok({})}
MOVE_AUTO = f"PATCH repos/o/r/git/refs/heads/deploy force=false sha={TESTED}"
MOVE_HAND = f"PATCH repos/o/r/git/refs/heads/deploy force=false sha={NOTES}"
REFUSED_403 = http(403, "Resource not accessible by integration")
REFUSED_MSG = (
    f"GitHub refused to move deploy from {OLD} to {TESTED} "
    "(gh: Resource not accessible by integration (HTTP 403)). Do not re-run this run: "
    "a re-run targets the same commit. Start a new run by hand from main: it checks web-ci "
    "itself and attempts the move when main's build inputs are those of the newest commit "
    "whose web-ci push run on main succeeded.")
GITHUB_REFUSED = f"::error::{REFUSED_MSG} deploy did not move."
CREATE_REFUSED_MSG = (
    f"GitHub refused to create deploy at {TESTED} "
    "(gh: Resource not accessible by integration (HTTP 403)). Do not re-run this run: "
    "a re-run targets the same commit. Start a new run by hand from main: it checks web-ci "
    "itself and attempts the move when main's build inputs are those of the newest commit "
    "whose web-ci push run on main succeeded.")
DIFFERS = (
    f"The workflow files (.github/workflows) of {TESTED} differ from main's current ones. "
    "That may explain this refusal: an inference from the runs of 2026-11-30, not documented "
    "by GitHub. The refused run of that day was also the first started by workflow_run, so the "
    "trigger is not ruled out until an automatic run has moved deploy.")
SAME = (f"Cause unknown. The workflow files of {TESTED} are main's current ones, which points "
        "away from the workflow-file explanation.")
NOT_COMPARED = f"Cause unknown: the workflow files of {TESTED} could not be compared with main's."
BAD_INPUTS = f"::error::Could not read the build inputs of {TESTED}. deploy did not move."
NOT_ONE = "the reply is not exactly one JSON text"
NOT_CONFIRMED_502 = (
    f"The request to move deploy from {OLD} to {TESTED} could not be confirmed "
    "(gh: Server Error (HTTP 502)). GitHub may have applied it. Check where deploy is, "
    "then re-run this run.")
NOT_CONFIRMED_403 = (
    f"The request to move deploy from {OLD} to {TESTED} could not be confirmed "
    "(gh: Must have admin rights to Repository. (HTTP 403)). GitHub may have applied it. "
    "Check where deploy is, then re-run this run.")
NOT_CONFIRMED_NO_REPLY = (
    f"The request to move deploy from {OLD} to {TESTED} could not be confirmed "
    "(error connecting to api.github.com). GitHub may have applied it. Check where deploy is, "
    "then re-run this run.")
NOT_CONFIRMED_OVERRIDE = (
    f"The request to move deploy from {TESTED} to {NOTES} could not be confirmed "
    "(gh: Server Error (HTTP 502)). GitHub may have applied it. Check where deploy is, then "
    "start a new run instead of re-running this one: this run skipped the web-ci check, and "
    "whether a new run skips it too is the owner's decision.")


def not_one_auto(key, reply):
    """A reply on the automatic path that is not one JSON text: the step stops there with
    jq's error status (5) and no summary, as it stops on any failed call there."""
    return {"routes": {**AUTO_MOVE, key: reply}, "exit": 5, "writes": [], "log": [NOT_ONE],
            "summary": [], "absent": ["deploy did not move", "Moved deploy"]}


def not_one_hand(log, routes):
    """A reply to the hand-run check that is not one JSON text: refused as a failed lookup."""
    return {"event": "workflow_dispatch", "sha": NOTES, "routes": {**HAND_MOVE, **routes},
            "exit": 1, "writes": [], "log": [log, NOT_ONE], "summary": ["### deploy did not move"]}


def malformed(**change):
    return {"event": "workflow_dispatch", "sha": NOTES,
            "routes": {**HAND_MOVE, **hand_check(tested_tree=tree(**change))},
            "exit": 1, "writes": [], "log": [BAD_INPUTS], "summary": ["### deploy did not move"]}


CASES = {
    # The automatic path (workflow_run): the commit web-ci tested.
    "automatic move": {
        "routes": AUTO_MOVE, "exit": 0, "writes": [MOVE_AUTO],
        "log": [f"Moved deploy from {OLD} to {TESTED}."], "summary": []},
    "automatic stay": {
        "routes": {**AUTO_MOVE, **deploy_at(NEWER), **compare(NEWER, TESTED, "behind")},
        "exit": 0, "writes": [],
        "log": [f"deploy is at {NEWER}, which already contains {TESTED}. deploy stays."], "summary": []},
    "not on main": {
        "routes": {**AUTO_MOVE, **on_main(TESTED, "diverged")}, "exit": 1, "writes": [],
        "log": [f"::error::main does not contain {TESTED} (diverged). deploy did not move."],
        "summary": ["### deploy did not move", f"main does not contain {TESTED} (diverged)."]},
    "not on main (main behind the commit)": {
        "routes": {**AUTO_MOVE, **on_main(TESTED, "behind")}, "exit": 1, "writes": [],
        "log": [f"::error::main does not contain {TESTED} (behind). deploy did not move."],
        "summary": ["### deploy did not move", f"main does not contain {TESTED} (behind)."]},
    "deploy diverged": {
        "routes": {**AUTO_MOVE, **compare(OLD, TESTED, "diverged")}, "exit": 1, "writes": [],
        "log": [f"::error::deploy ({OLD}) and {TESTED} have diverged (diverged). deploy did not move."],
        "summary": ["### deploy did not move"]},
    "create deploy": {
        "routes": {**AUTO_MOVE, **deploy_at(None), POST: ok({})}, "exit": 0,
        "writes": [f"POST repos/o/r/git/refs ref=refs/heads/deploy sha={TESTED}"],
        "log": [f"Created deploy at {TESTED}."], "summary": []},
    # A run by hand (workflow_dispatch): main's head at dispatch, checked against web-ci.
    "hand run passes": {
        "event": "workflow_dispatch", "sha": NOTES, "routes": HAND_MOVE, "exit": 0,
        "writes": [MOVE_HAND],
        "log": [f"The build inputs of {NOTES} are those of {TESTED}, which web-ci passed ({RUN_URL}).",
                f"Moved deploy from {TESTED} to {NOTES}."], "summary": []},
    "hand run, run path with an @ref suffix": {
        "event": "workflow_dispatch", "sha": NOTES,
        "routes": {**HAND_MOVE, **hand_check(runs=ok({"workflow_runs": [
            run(TESTED, path=".github/workflows/web-ci.yml@refs/heads/main")]}))},
        "exit": 0, "writes": [MOVE_HAND],
        "log": [f"The build inputs of {NOTES} are those of {TESTED}, which web-ci passed ({RUN_URL})."],
        "summary": []},
    "hand run, build inputs differ": {
        "event": "workflow_dispatch", "sha": NOTES,
        "routes": {**HAND_MOVE, **hand_check(notes_tree=tree(web=WEB2))}, "exit": 1, "writes": [],
        "log": [f"::error::The build inputs (web/, data/, vercel.json) of {NOTES} differ from those of "
                f"{TESTED}, the newest commit whose web-ci push run on main succeeded ({RUN_URL}). "
                "Wait for web-ci on main, or the owner decides. deploy did not move."],
        "summary": ["### deploy did not move"]},
    "hand run, no successful run": {
        "event": "workflow_dispatch", "sha": NOTES,
        "routes": {**HAND_MOVE, **hand_check(runs=ok({"workflow_runs": [
            run(TESTED, event="pull_request"), run(TESTED, path=".github/workflows/other.yml")]}))},
        "exit": 1, "writes": [],
        "log": ["::error::No successful web-ci push run on main was found. deploy did not move."],
        "summary": ["### deploy did not move"]},
    "hand run, runs lookup fails": {
        "event": "workflow_dispatch", "sha": NOTES,
        "routes": {**HAND_MOVE, **hand_check(runs=http(502, "Server Error"))}, "exit": 1, "writes": [],
        "log": ["::error::Could not list the web-ci runs. deploy did not move."],
        "summary": ["### deploy did not move"]},
    "hand run, commit lookup fails": {
        "event": "workflow_dispatch", "sha": NOTES,
        "routes": {**HAND_MOVE, f"GET repos/{REPO}/git/commits/{TESTED}": http(502, "Server Error")},
        "exit": 1, "writes": [], "log": [BAD_INPUTS], "summary": ["### deploy did not move"]},
    "hand run, tree lookup fails": {
        "event": "workflow_dispatch", "sha": NOTES,
        "routes": {**HAND_MOVE, **hand_check(tested_tree=http(502, "Server Error"))},
        "exit": 1, "writes": [], "log": [BAD_INPUTS], "summary": ["### deploy did not move"]},
    "hand run, override on": {
        "event": "workflow_dispatch", "sha": NOTES, "skip": "true",
        # No replies for the check: a lookup would fail the case.
        "routes": {**on_main(NOTES, "identical"), **deploy_at(TESTED),
                   **compare(TESTED, NOTES, "ahead"), PATCH: ok({})},
        "exit": 0, "writes": [MOVE_HAND],
        "log": [f"::warning::skip_web_ci_check is on, the owner override: the web-ci check is skipped, "
                f"and deploy can move to {NOTES} untested.", f"Moved deploy from {TESTED} to {NOTES}."],
        "summary": ["### web-ci check skipped"]},
    "hand run, override on, commit not on main": {
        "event": "workflow_dispatch", "sha": NOTES, "skip": "true",
        "routes": on_main(NOTES, "diverged"), "exit": 1, "writes": [],
        "log": [f"::error::main does not contain {NOTES} (diverged). deploy did not move."],
        "summary": ["### web-ci check skipped", "### deploy did not move"]},
    "hand run, override on, write not confirmed": {
        "event": "workflow_dispatch", "sha": NOTES, "skip": "true",
        "routes": {**on_main(NOTES, "identical"), **deploy_at(TESTED),
                   **compare(TESTED, NOTES, "ahead"), PATCH: http(502, "Server Error")},
        "exit": 1, "writes": [MOVE_HAND], "log": [f"::error::{NOT_CONFIRMED_OVERRIDE}"],
        "summary": ["### web-ci check skipped", "### deploy write not confirmed", NOT_CONFIRMED_OVERRIDE],
        "absent": ["then re-run this run", "deploy did not move"]},
    # Replies that are not exactly one JSON text, for each lookup the step reads.
    "compare with main, two JSON texts": not_one_auto(
        f"GET repos/{REPO}/compare/{TESTED}...main", texts({"status": "ahead"}, {"status": "ahead"})),
    "compare with main, empty text then a valid one": not_one_auto(
        f"GET repos/{REPO}/compare/{TESTED}...main", texts({}, {"status": "ahead"})),
    "deploy ref, two JSON texts": not_one_auto(DEPLOY_REF, texts(
        [{"ref": "refs/heads/deploy", "object": {"sha": OLD}}], [{"ref": "refs/heads/deploy", "object": {"sha": OLD}}])),
    "deploy ref, empty text then a valid one": not_one_auto(DEPLOY_REF, texts(
        [], [{"ref": "refs/heads/deploy", "object": {"sha": OLD}}])),
    "compare with deploy, two JSON texts": not_one_auto(
        f"GET repos/{REPO}/compare/{OLD}...{TESTED}", texts({"status": "ahead"}, {"status": "ahead"})),
    "compare with deploy, empty text then a valid one": not_one_auto(
        f"GET repos/{REPO}/compare/{OLD}...{TESTED}", texts({}, {"status": "ahead"})),
    "runs lookup, two JSON texts": not_one_hand(
        "::error::Could not list the web-ci runs. deploy did not move.",
        hand_check(runs=texts({"workflow_runs": [run(TESTED)]}, {"workflow_runs": [run(TESTED)]}))),
    "runs lookup, empty text then a valid one": not_one_hand(
        "::error::Could not list the web-ci runs. deploy did not move.",
        hand_check(runs=texts({}, {"workflow_runs": [run(TESTED)]}))),
    "commit lookup, two JSON texts": not_one_hand(BAD_INPUTS, {
        f"GET repos/{REPO}/git/commits/{TESTED}": texts({"tree": {"sha": TREE_T}}, {"tree": {"sha": TREE_T}})}),
    "commit lookup, empty text then a valid one": not_one_hand(BAD_INPUTS, {
        f"GET repos/{REPO}/git/commits/{TESTED}": texts({}, {"tree": {"sha": TREE_T}})}),
    "tree read, two JSON texts": not_one_hand(BAD_INPUTS, hand_check(
        tested_tree=texts(tree()["body"], tree()["body"]))),
    "tree read, empty text then a valid one": not_one_hand(BAD_INPUTS, hand_check(
        tested_tree=texts({}, tree()["body"]))),
    # Tree replies the check must not trust.
    "tree reply without truncated": malformed(truncated=None),
    "tree reply marked truncated": malformed(truncated=True),
    "tree entry without sha": malformed(path="web", drop=["sha"]),
    "tree entry sha with a newline": malformed(path="web", set={"sha": WEB + "\n"}),
    "tree entry sha too short": malformed(path="data", set={"sha": "abc"}),
    "tree entry mode an empty array": malformed(path="web", set={"mode": []}),
    "tree entry mode empty": malformed(path="vercel.json", set={"mode": ""}),
    "tree without vercel.json": malformed(remove="vercel.json"),
    # The write that moves or creates deploy fails.
    "write refused, workflow files differ": {
        "routes": {**AUTO_MOVE, PATCH: REFUSED_403,
                   **workflows_dir(TESTED, wf(WF_OTHER)), **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [MOVE_AUTO], "log": [GITHUB_REFUSED, DIFFERS], "order": True, "reads": 2,
        "summary": ["### deploy did not move", DIFFERS]},
    "write refused, workflow files the same": {
        "routes": {**AUTO_MOVE, PATCH: REFUSED_403,
                   **workflows_dir(TESTED, wf(WF_MAIN)), **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [MOVE_AUTO], "log": [GITHUB_REFUSED, SAME], "order": True, "reads": 2,
        "summary": ["### deploy did not move", SAME]},
    "write refused, workflow lookup fails": {
        "routes": {**AUTO_MOVE, PATCH: REFUSED_403,
                   **workflows_dir(TESTED, http(502, "Server Error")), **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [MOVE_AUTO], "log": [GITHUB_REFUSED, NOT_COMPARED], "order": True, "reads": 1,
        "summary": ["### deploy did not move", NOT_COMPARED]},
    "write refused, workflow id malformed": {
        "routes": {**AUTO_MOVE, PATCH: REFUSED_403,
                   **workflows_dir(TESTED, wf("c2")), **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [MOVE_AUTO], "log": [GITHUB_REFUSED, NOT_COMPARED], "order": True, "reads": 1,
        "summary": ["### deploy did not move", NOT_COMPARED]},
    "write refused, workflows reply of two JSON texts": {
        "routes": {**AUTO_MOVE, PATCH: REFUSED_403,
                   **workflows_dir(TESTED, {"raw": json.dumps([{"name": "workflows", "type": "dir", "sha": WF_OTHER}])
                                            + json.dumps([{"name": "workflows", "type": "dir", "sha": WF_MAIN}])}),
                   **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [MOVE_AUTO], "log": [GITHUB_REFUSED, NOT_COMPARED], "order": True, "reads": 1,
        "summary": ["### deploy did not move", NOT_COMPARED]},
    "write refused, workflows reply of an empty text then a valid one": {
        "routes": {**AUTO_MOVE, PATCH: REFUSED_403,
                   **workflows_dir(TESTED, texts([], wf(WF_OTHER)["body"])), **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [MOVE_AUTO], "log": [GITHUB_REFUSED, NOT_COMPARED, NOT_ONE], "order": True,
        "reads": 1, "summary": ["### deploy did not move", NOT_COMPARED]},
    "create refused": {
        "routes": {**AUTO_MOVE, **deploy_at(None), POST: REFUSED_403,
                   **workflows_dir(TESTED, wf(WF_OTHER)), **workflows_dir("main", wf(WF_MAIN))},
        "exit": 1, "writes": [f"POST repos/o/r/git/refs ref=refs/heads/deploy sha={TESTED}"],
        "log": [f"::error::{CREATE_REFUSED_MSG} deploy did not move.", DIFFERS], "order": True, "reads": 2,
        "seen": (f"::error::{CREATE_REFUSED_MSG} deploy did not move.", CREATE_REFUSED_MSG),
        "summary": ["### deploy did not move", DIFFERS]},
    "write fails with HTTP 502": {
        "routes": {**AUTO_MOVE, PATCH: http(502, "Server Error")},
        "exit": 1, "writes": [MOVE_AUTO], "absent": ["deploy did not move", "GitHub refused"],
        "log": [f"::error::{NOT_CONFIRMED_502}"],
        "summary": ["### deploy write not confirmed", NOT_CONFIRMED_502]},
    "write fails with another 403": {
        "routes": {**AUTO_MOVE, PATCH: http(403, "Must have admin rights to Repository.")},
        "exit": 1, "writes": [MOVE_AUTO], "absent": ["deploy did not move", "GitHub refused"],
        "log": [f"::error::{NOT_CONFIRMED_403}"],
        "summary": ["### deploy write not confirmed", NOT_CONFIRMED_403]},
    "write fails without a reply": {
        "routes": {**AUTO_MOVE, PATCH: {"transport": "error connecting to api.github.com"}},
        "exit": 1, "writes": [MOVE_AUTO], "absent": ["deploy did not move", "GitHub refused"],
        "log": [f"::error::{NOT_CONFIRMED_NO_REPLY}"],
        "summary": ["### deploy write not confirmed", NOT_CONFIRMED_NO_REPLY]},
}


def run_step(tmp_path: Path, case: dict) -> tuple[int, str, str, list[str], list[dict]]:
    assert shutil.which("jq"), "jq is needed: the step pipes GitHub's replies through it"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    stub.write_text(f"#!{sys.executable} -I\n{GH_STUB}")
    stub.chmod(0o755)
    (tmp_path / "routes.json").write_text(json.dumps(case["routes"]))
    (tmp_path / "step.sh").write_text(STEP)
    summary = tmp_path / "summary.md"
    summary.write_text("")
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "GH_STUB_ROUTES": str(tmp_path / "routes.json"),
        "GH_STUB_LOG": str(tmp_path / "calls.jsonl"),
        "GH_STUB_STEP_LOG": str(tmp_path / "step.log"),
        "GITHUB_STEP_SUMMARY": str(summary),
        "GH_TOKEN": "stub", "REPO": REPO,
        "EVENT": case.get("event", "workflow_run"),
        "SHA": case.get("sha", TESTED),
        "SKIP_CHECK": case.get("skip", "false"),
    }
    # The step names no shell, so GitHub runs it as `bash -e {0}` (the live log of run
    # 46537288649: "shell: /usr/bin/bash -e {0}"); the step itself sets -euo pipefail.
    # Its output goes to a file, which the stub reads at a .github read.
    with open(tmp_path / "step.log", "w") as out:
        proc = subprocess.run(["bash", "-e", str(tmp_path / "step.sh")], env=env, cwd=tmp_path,
                              stdout=out, stderr=subprocess.STDOUT, text=True, timeout=60)
    log = (tmp_path / "step.log").read_text()
    calls = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text().splitlines()]
    writes = [" ".join([c["method"], c["endpoint"]] + [f"{k}={v}" for k, v in sorted(c["fields"].items())])
              for c in calls if c["method"] != "GET"]
    reads = [c for c in calls if "/contents/.github" in c["endpoint"]]
    return proc.returncode, log, summary.read_text(), writes, reads


@pytest.mark.parametrize("name", list(CASES))
def test_deploy_step(tmp_path, name):
    case = CASES[name]
    code, log, summary, writes, reads = run_step(tmp_path, case)
    assert "gh stub:" not in log, log
    assert code == case["exit"], log
    assert writes == case["writes"], log
    for line in case["log"]:
        assert line in log, f"missing from the log: {line!r}\n{log}"
    for line in case["summary"]:
        assert line in summary, f"missing from the summary: {line!r}\n{summary}"
    if not case["summary"]:
        assert summary == "", summary
    for text in case.get("absent", []):
        assert text not in log + summary, f"{text!r} should not appear\n{log}\n{summary}"
    if case.get("order"):
        # GitHub's error and the advice come before the diagnosis, in both places.
        assert log.index(case["log"][0]) < log.index(case["log"][1]), log
        assert summary.index("GitHub refused to") < summary.index(case["summary"][1]), summary
    # The .github reads come only after the error and the advice are in the log and the summary.
    assert len(reads) == case.get("reads", 0), reads
    seen_log, seen_summary = case.get("seen", (GITHUB_REFUSED, REFUSED_MSG))
    for read in reads:
        assert seen_log in read["log_then"], read["log_then"]
        assert seen_summary in read["summary_then"], read["summary_then"]


def test_pinned_expressions():
    """The values the test sets itself are the workflow's own expressions."""
    text = WORKFLOW.read_text()
    assert STEP_ENV_FOUND == STEP_ENV
    assert extract_job_if(text) == JOB_IF


def test_extract_step_fails_loudly_on_another_shape():
    text = WORKFLOW.read_text()
    with pytest.raises(AssertionError, match="expected one step"):
        extract_step(text.replace(f"- name: {STEP_NAME}", "- name: Something else"))
    with pytest.raises(AssertionError, match="the step's env"):
        extract_step(text.replace("          EVENT: ${{ github.event_name }}\n", ""))
    with pytest.raises(AssertionError, match="no `if: >-` block"):
        extract_job_if(text.replace("    if: >-\n", "    if: |\n"))
    with pytest.raises(AssertionError, match="unexpected indent"):
        extract_job_if(text.replace("      github.ref == 'refs/heads/main') ||", "        github.ref == 'refs/heads/main') ||"))
    with pytest.raises(AssertionError, match="no `run: |` block"):
        extract_step(text.replace("        run: |\n", "        run: >\n"))
