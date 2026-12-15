"""Verify the complete set of GitHub Actions jobs in the current attempt."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class VerificationError(ValueError):
    """The check cannot attest a successful attempt."""


class IncompleteResults(VerificationError):
    """The Actions and Checks APIs may still be updating."""


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def api_client(api_url, repository, token):
    root = f"{api_url}/repos/{repository}"

    def get(path):
        request = Request(
            root + path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
            },
        )
        with urlopen(request, timeout=15) as response:
            return json.load(response), response.headers.get("Link", "")

    return get


def all_pages(get, path, key, **params):
    rows = []
    total = None
    for page in range(1, 21):
        query = urlencode({**params, "per_page": 50, "page": page})
        result, links = get(f"{path}?{query}")
        if total is None:
            total = result["total_count"]
        if total != result["total_count"]:
            raise IncompleteResults(f"{key}: count changed during pagination")
        rows.extend(result[key])
        if 'rel="next"' not in links:
            if len(rows) != total:
                raise IncompleteResults(f"{key}: incomplete pagination")
            return rows
    raise VerificationError(f"{key}: exceeded the pagination limit")


def verify_metadata(record, *, run_id, attempt, workflow, repository, event, head):
    expected = {
        "id": run_id,
        "run_attempt": attempt,
        "workflow_id": workflow["workflow_id"],
        "path": workflow["workflow_path"],
        "event": event,
        "head_sha": head,
    }
    for key, value in expected.items():
        require(record[key] == value, f"Workflow run has a different {key}")
    for key in ("repository", "head_repository"):
        require(record[key]["full_name"] == repository, f"Unexpected {key} in run metadata")
    require(type(record["check_suite_id"]) is int and record["check_suite_id"] > 0,
            "Missing check suite identity")


def verify_jobs(jobs, context, expected, run_id, attempt, head):
    names = [job["name"] for job in jobs]
    require(len(names) == len(set(names)), "Duplicate job name in the attempt")
    require(len(jobs) == len({job["id"] for job in jobs}), "Duplicate job ID in the attempt")
    extra = set(names) - set(expected) - {context}
    require(not extra, f"Unexpected jobs: {', '.join(sorted(extra))}")

    missing = (set(expected) | {context}) - set(names)
    if missing:
        raise IncompleteResults(f"Jobs missing in this attempt: {', '.join(sorted(missing))}")

    for job in jobs:
        name = job["name"]
        require(job["run_id"] == run_id and job["run_attempt"] == attempt
                and job["head_sha"] == head, f"{name}: wrong run, attempt or commit")
        if name != context:
            require(job["status"] == "completed" and job["conclusion"] == "success",
                    f"{name}: {job['status']} / {job['conclusion']}")
    return jobs


def verify_check_runs(jobs, check_runs, app, suite, head, repo_api, context):
    by_id = {check["id"]: check for check in check_runs}
    require(len(by_id) == len(check_runs), "Duplicate check run ID")
    for job in jobs:
        prefix = f"{repo_api}/check-runs/"
        url = job["check_run_url"]
        identifier = url.removeprefix(prefix)
        require(url.startswith(prefix) and identifier.isdecimal(), "Unexpected check run URL")
        check = by_id.get(int(identifier))
        if check is None:
            raise IncompleteResults(f"{job['name']}: check run is not indexed yet")
        require(check["name"] == job["name"] and check["head_sha"] == head
                and check["check_suite"]["id"] == suite, f"{job['name']}: wrong check identity")
        require(all(check["app"][key] == value for key, value in app.items()),
                f"{job['name']}: unexpected check publisher")
        if job["name"] != context:
            require(check["status"] == "completed" and check["conclusion"] == "success",
                    f"{job['name']}: check run did not conclude successfully")


def verify_dependencies(needs, expected):
    require(set(needs) == set(expected), "Wrong dependency set")
    failed = [f"{name}={entry['result']}" for name, entry in needs.items()
              if entry["result"] != "success"]
    require(not failed, f"Dependencies did not succeed: {', '.join(failed)}")


def commit_identity(event, payload, repository, base, sha, commit):
    require(re.fullmatch(r"[a-f0-9]{40}", sha) is not None, "Invalid execution SHA")
    actual_sha, tree, *parents = commit
    require(actual_sha == sha, "Checkout does not match the execution SHA")
    if event == "push":
        require(payload["ref"] == f"refs/heads/{base}" and payload["after"] == sha,
                "Push identity does not match the execution")
        return sha, tree, None, None
    require(event == "pull_request", "Unsupported workflow event")
    pr = payload["pull_request"]
    require(pr["base"]["ref"] == base and pr["base"]["repo"]["full_name"] == repository
            and pr["head"]["repo"]["full_name"] == repository,
            "Expected an internal pull request targeting the protected branch")
    head = pr["head"]["sha"]
    require(len(parents) == 2 and parents[1] == head, "Invalid synthetic merge parents")
    return head, tree, parents[0], pr["number"]


def verify_current_pull(get, number, base, base_sha, head):
    pull, _ = get(f"/pulls/{number}")
    ref, _ = get(f"/git/ref/heads/{base}")
    require(pull["state"] == "open" and pull["head"]["sha"] == head
            and pull["base"]["ref"] == base, "Pull request changed during CI")
    require(ref["object"]["sha"] == base_sha,
            "Target branch moved. Update the pull request branch and wait for new checks.")


def verify_attempt(get, path, meta, catalog, workflow, repo_api):
    record, _ = get(path)
    verify_metadata(record, **meta)
    suite = record["check_suite_id"]
    context = workflow["context"]
    for retry in range(6):
        try:
            jobs = all_pages(get, f"{path}/jobs", "jobs")
            verify_jobs(jobs, context, workflow["expected_job_names"], meta["run_id"],
                        meta["attempt"], meta["head"])
            checks = all_pages(get, f"/check-suites/{suite}/check-runs", "check_runs", filter="all")
            verify_check_runs(jobs, checks, catalog["github_app"], suite, meta["head"],
                              repo_api, context)
            return
        except IncompleteResults:
            if retry == 5:
                raise
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    args = parser.parse_args()
    catalog = read_json(Path(__file__).with_name("checks-0.3.0.json"))
    matches = [check for check in catalog["checks"] if check["context"] == args.context]
    require(len(matches) == 1, "Unknown or ambiguous required context")
    workflow = matches[0]
    repository = os.environ["GITHUB_REPOSITORY"]
    event = os.environ["GITHUB_EVENT_NAME"]
    base = catalog["base_ref"]
    require(repository == catalog["repository"], "Unexpected repository")
    require(os.environ["GITHUB_WORKFLOW_REF"]
            == f"{repository}/{workflow['workflow_path']}@{os.environ['GITHUB_REF']}",
            "Unexpected workflow ref")
    verify_dependencies(json.loads(os.environ["QF_CI_NEEDS"]), workflow["needs"])
    sha = os.environ["GITHUB_SHA"]
    payload = read_json(os.environ["GITHUB_EVENT_PATH"])
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).split()
    # The commit object records parents even when checkout uses a shallow fetch.
    raw = subprocess.check_output(["git", "cat-file", "commit", "HEAD"])
    headers = raw.split(b"\n\n", 1)[0].splitlines()
    commit.extend(line.split()[1].decode("ascii") for line in headers
                  if line.startswith((b"tree ", b"parent ")))
    head, tree, base_sha, number = commit_identity(event, payload, repository, base, sha, commit)
    run_id = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    api_url = os.environ["GITHUB_API_URL"].rstrip("/")
    get = api_client(api_url, repository, os.environ["GH_TOKEN"])
    meta = dict(run_id=run_id, attempt=attempt, workflow=workflow,
                repository=repository, event=event, head=head)
    path = f"/actions/runs/{run_id}/attempts/{attempt}"
    verify_attempt(get, path, meta, catalog, workflow, f"{api_url}/repos/{repository}")
    current, _ = get(f"/actions/runs/{run_id}")
    verify_metadata(current, **meta)
    if number is not None:
        verify_current_pull(get, number, base, base_sha, head)
    count = len(workflow["expected_job_names"])
    summary = (
        f"{args.context}: {count}/{count} jobs succeeded\n"
        f"Run {run_id}, attempt {attempt}, head {head}\n"
        f"Executed {sha}, tree {tree}, parents {' '.join(commit[2:]) or '(none)'}\n"
    )
    print(summary, end="")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
        file.write(summary)


if __name__ == "__main__":
    try:
        main()
    except (HTTPError, URLError, OSError, ValueError, KeyError, TypeError,
            subprocess.CalledProcessError) as error:
        print(f"Required check failed: {error}", file=sys.stderr)
        sys.exit(1)
