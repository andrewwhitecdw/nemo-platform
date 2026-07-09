#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""
Seed the local platform with experiment data from the remote dev environment.

Creates:
  - 1 experiment group  (eval-posted-on-docs)
  - 2 experiments       (minimax-m3, glm-5.2)  — same dataset, comparable
  - 3 sessions each     — synthetic ATIF payloads built from remote session data
                          so traces exist and the comparison view has real content

Usage:
    uv run scripts/seed_local_experiments.py
"""

import json
import urllib.error
import urllib.request

REMOTE = "https://nemo-platform-freeplay.dev.aire.nvidia.com"
LOCAL = "http://localhost:8080"
WORKSPACE = "default"
REMOTE_WORKSPACE = "qa-copilot"
GROUP_NAME = "eval-posted-on-docs"
EXPERIMENTS = ["minimax-m3", "glm-5.2"]
SESSIONS_TO_COPY = 3  # per experiment


# ── helpers ──────────────────────────────────────────────────────────────────


def get(url: str) -> dict:
    with urllib.request.urlopen(url) as r:
        return json.loads(r.read())


def post(url: str, body: dict) -> dict:
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        if e.code == 409:
            print("  already exists (409), skipping")
            return {}
        raise RuntimeError(f"POST {url} → {e.code}: {error_body}") from e


def local(path: str) -> str:
    return f"{LOCAL}/apis/intake/v2/workspaces/{WORKSPACE}{path}"


def remote(path: str) -> str:
    return f"{REMOTE}/apis/intake/v2/workspaces/{REMOTE_WORKSPACE}{path}"


# ── step 1: experiment group ──────────────────────────────────────────────────

print(f"\n1. Creating experiment group '{GROUP_NAME}' locally…")
group_resp = post(
    local("/experiment-groups"),
    {
        "name": GROUP_NAME,
        "description": f"Seeded from {REMOTE} for local UI development",
    },
)
group_id = group_resp.get("id", "")
if not group_id:
    # Already existed — fetch it
    data = get(local(f"/experiment-groups/{GROUP_NAME}"))
    group_id = data["id"]
print(f"   group id: {group_id}")


# ── step 2: experiments ───────────────────────────────────────────────────────

print("\n2. Creating experiments…")
for exp_name in EXPERIMENTS:
    print(f"   {exp_name}…", end=" ", flush=True)
    post(
        local("/experiments"),
        {
            "name": exp_name,
            "experiment_group_id": group_id,
            "dataset_name": "scenarios",
            "description": f"Seeded from {REMOTE}",
        },
    )
    print("ok")


# ── step 3: sessions via synthetic ATIF ──────────────────────────────────────

print(f"\n3. Ingesting {SESSIONS_TO_COPY} sessions per experiment…")

for exp_name in EXPERIMENTS:
    print(f"\n   [{exp_name}]")
    sessions_url = remote(f"/experiments/{exp_name}/sessions?page_size={SESSIONS_TO_COPY}")
    sessions = get(sessions_url)["data"]

    for session in sessions:
        test_case_id = session.get("test_case_id") or session["session_id"]
        session_id = session["session_id"]
        inp = (session.get("input") or "")[:2000]  # truncate for local
        scores = session.get("evaluator_scores") or {}

        print(f"     {test_case_id[:50]}…", end=" ", flush=True)

        # Build evaluator steps from the remote evaluator_scores
        eval_steps = [
            {
                "type": "evaluator",
                "name": f"eval.{metric}",
                "input": json.dumps({"test_case_id": test_case_id}),
                "output": json.dumps({"score": score}),
                "metrics": {metric: score},
                "timestamps": {
                    "started_at": session["started_at"],
                    "ended_at": session.get("ended_at") or session["started_at"],
                },
            }
            for metric, score in scores.items()
        ]

        payload = {
            "schema_version": "ATIF-v1.7",
            "session_id": session_id,
            "experiment_context": {
                "experiment_id": exp_name,
                "test_case_id": test_case_id,
            },
            "agent": {
                "name": "pi",
                "input": inp,
                "output": session.get("input", "")[:500],  # brief
                "timestamps": {
                    "started_at": session["started_at"],
                    "ended_at": session.get("ended_at") or session["started_at"],
                },
            },
            "steps": eval_steps,
        }

        post(local("/ingest/atif"), payload)
        print("ok")

print(f"""
Done. Navigate to:
  http://localhost:8080/studio/workspaces/{WORKSPACE}/experiment/{GROUP_NAME}

Then click an experiment → click a test case row → use the "Compare to…" dropdown.

Direct trace URL (after clicking through):
  /experiment/{GROUP_NAME}/minimax-m3/traces/<traceId>?compareWith=glm-5.2
""")
