---
name: deploy-sandbox
description: >-
  Deploys an already-built NAT agent as a policy-governed OpenShell sandbox on a
  local NeMo Platform, so the same agent image gets Landlock filesystem isolation
  and default-deny network egress (its model traffic can only reach the platform
  Inference Gateway) for free. Covers the proven package -> DeploymentConfig ->
  deploy (executor openshell-local) -> wait -> query -> egress-proof -> cleanup
  flow. Use when the user asks to deploy an agent as a sandbox, sandbox a
  deployment, run an agent under an egress/Landlock policy, or use the
  openshell-local executor. Trigger keywords - deploy sandbox, sandboxed agent,
  openshell deployment, openshell-local executor, sandbox policy, egress policy,
  landlock, governed deployment, network egress governance.
triggers:
  - deploy the agent as a sandbox
  - sandbox the deployment
  - deploy with openshell
  - openshell-local executor
  - run the agent under an egress policy
  - governed sandbox deployment
  - landlock the agent
not-for:
  - nemo-build-agent (use to scaffold + build the agent image first)
  - nemo-try-agent (use to query an already-deployed agent)
  - nemo-setup (use to install and start the platform first)
  - nemo-status (use for a read-only health dashboard)
compatibility: >-
  nemo-platform >= 0.1.0; requires the nemo-deployments plugin installed with the
  openshell extra (`openshell==0.0.83` from PyPI); a running OpenShell docker-driver
  gateway on :17670 (not :8080, which the platform owns); a NeMo Platform started
  bound to 0.0.0.0 with the `openshell-local` executor loaded via
  `--config packages/nmp_platform/config/local.yaml`; the agents plugin for the
  packaging step. Docker-driver specific (endpoint host `host.docker.internal`).
  Linux (glibc >= 2.39) or macOS. Proven live end-to-end under AIRCORE-889.
maturity: experimental
license: Apache-2.0
user-invocable: true
allowed-tools: [Bash, Read, Write, Edit]
---

# Deploy an agent as a governed OpenShell sandbox

Deploy an ordinary NAT agent through the standard NeMo deployments API, but with the executor set to `openshell-local` so the agent runs inside an OpenShell sandbox under an automatically generated SandboxPolicy: Landlock filesystem isolation, `run_as_user: sandbox`, and default-deny egress where the only outbound path is back to the platform Inference Gateway (IGW).

The headline: the same agent image, deployed unchanged, gets network-egress governance for free. Its model calls can only reach the platform; a call to anywhere else is blocked at the sandbox boundary.

The full worked runbook with narration beats lives at `plugins/nemo-deployments/examples/openshell/DEMO.md`. A readable reference for the policy the backend generates (and an override example) lives at `plugins/nemo-deployments/examples/openshell/local-sandbox-policy.yaml`. This skill is the concrete command path; read those two files for context and overrides.

## When to use

- The user has a built (or buildable) NAT agent and wants it deployed under sandbox isolation with governed egress.
- The user explicitly asks for the `openshell-local` executor, a SandboxPolicy, or Landlock/egress governance.

If the agent image does not exist yet, run `nemo-build-agent` first to scaffold and validate the NAT workflow, then return here to deploy it as a sandbox. This skill does not author agent YAML.

## Pre-flight

Verify these prerequisites before touching the deploy steps. Do not improvise around a missing one; stop and tell the user what is not running.

Commands below assume `nemo` and `openshell` are on your PATH. In a repo checkout they live in the workspace venv, so prefix with `.venv/bin/` (e.g. `.venv/bin/openshell`, `.venv/bin/nemo`).

1. **OpenShell gateway reachable on `:17670`** (docker driver, plaintext). `:17670`
   is OpenShell's documented docker default. It must NOT be `:8080`: that belongs to
   the NeMo platform (the gateway container image and the CLI's `openshell gateway
   add http://127.0.0.1:8080` example both steer onto `:8080` — the collision trap).
   Bring one up with the compose file shipped alongside the runbook
   (`plugins/nemo-deployments/examples/openshell/docker-compose.yml` + `gateway.toml`;
   docker driver + plaintext + `:17670`, adapted from OpenShell's own compose): `docker
   compose -f plugins/nemo-deployments/examples/openshell/docker-compose.yml up -d`.
   See DEMO.md Prerequisite 1 for the walk-through. Register it and confirm the
   endpoint column reads `:17670`, not `:8080`:

   ```bash
   openshell gateway add http://127.0.0.1:17670 --local --name docker-dev
   openshell gateway list          # * docker-dev  http://127.0.0.1:17670  ... plaintext
   openshell sandbox list          # reaches the gateway (e.g. "No sandboxes found.")
   ```

2. **NeMo Platform up, bound to 0.0.0.0, started with the executor config.** The
   `openshell-local` executor lives in `packages/nmp_platform/config/local.yaml`,
   which is NOT the config `nemo services run` loads by default, so it must be
   passed with `--config`. Start (or restart) it as:

   ```bash
   export NMP_BASE_URL=http://localhost:8080
   nemo services run --host 0.0.0.0 --port 8080 \
     --config packages/nmp_platform/config/local.yaml
   curl -sf http://localhost:8080/health/ready      # {"status":"ready"}
   ```

   If the platform is down, route to `nemo-setup`. Binding `0.0.0.0` matters: bound
   to `127.0.0.1` the sandbox cannot reach the IGW at `host.docker.internal`. If it
   is up but was started without `--config`, the executor is absent and Step 3 fails
   with an unknown-executor error; restart with the `--config` flag above. The
   executor block that must be present in that file:

   ```yaml
   deployments:
     executors:
       - name: openshell-local
         backend: openshell
         config:
           gateway_endpoint: http://127.0.0.1:17670
           serve_workdir: /home/sandbox           # sandbox-writable CWD for `nat serve`
           platform_egress:                        # the ONLY egress the sandbox gets
             host: host.docker.internal
             port: 8080
     # No default_executor: sandbox is opt-in; Step 3 names the executor.
   ```

3. **Packaging and backend dependencies present.** Step 1 (`nemo agents package`) needs `python-on-whales` (the agents plugin `container` extra), and the OpenShell backend needs the `openshell` SDK (the deployments plugin ships it in its dev group, so a bootstrapped workspace already has it):

   ```bash
   .venv/bin/python -c "import python_on_whales, openshell" && echo DEPS_OK || echo DEPS_MISSING
   ```

   If `DEPS_MISSING`, install the workspace extras (additive): `uv sync --frozen --all-packages --all-extras`. Base `make bootstrap-python` (`uv sync --frozen --all-packages`) installs `openshell` but not the `container` extra, so packaging needs this one extra step.

Convenience variable for the curl steps:

```bash
BASE=http://localhost:8080/apis/deployments/v2/workspaces/default
```

## Step 1: Package the agent as a sandbox image

Use a NAT workflow YAML whose LLM resolves through the IGW from inside the sandbox. If you do not already have one, start from the in-repo example `plugins/nemo-agents/examples/react-agent/react-agent.yml`. Copy it into its own clean directory, named `config.yaml`, and edit the copy (not the repo file):

```bash
mkdir -p /tmp/igw-agent
cp plugins/nemo-agents/examples/react-agent/react-agent.yml /tmp/igw-agent/config.yaml
```

The clean directory and the `config.yaml` name both matter (verified the hard way): `nemo agents package` uses the agent file's **parent directory as the Docker build context**, so a shared dir like bare `/tmp` can hold a file that breaks `docker buildx` (`failed to unmarshal ... invalid UTF-8`); and it bakes the file into the image at **`/workspace/<basename>`**, so naming it `config.yaml` makes it land at `/workspace/config.yaml` — the exact path Step 2's serve command loads. A name mismatch is invisible: the deployment still reaches `READY`, but `nat serve` never finds its config and every invoke returns `502`.

Then set the copy's `llms.llm` block so the model resolves through IGW from inside the sandbox. `model_name` MUST be a model that actually exists on this platform's IGW: a `model_name` the gateway cannot resolve makes `nat serve` exit inside the sandbox, so the deployment still reaches `READY` but the endpoint returns `502` at invoke time. Switchyard model names drift between platforms, so confirm first and substitute one that exists:

```bash
.venv/bin/nemo models list --all-pages | grep -iE 'switchyard|gpt-4o-mini'
```

```yaml
llms:
  llm:
    _type: openai
    base_url: http://host.docker.internal:8080/apis/inference-gateway/v2/workspaces/default/openai/-/v1
    api_key: not-used                         # IGW handles auth
    model_name: azure-openai-gpt-4o-mini      # example only; use a model the check above lists. A gpt-4o-mini-class model gives clean ReAct tool-calling; avoid verbose reasoning models
    temperature: 0.0
```

Build the image with the OpenShell runtime profile (adds the `sandbox` user and required packages):

```bash
nemo agents package \
  --agent  /tmp/igw-agent/config.yaml \
  --nat-version 1.8.0 \
  --sandbox-runtime openshell \
  --tag    nemo-agent-igw:test
```

The config is baked into the image at `/workspace/config.yaml` (because the copy was named `config.yaml`), which is exactly what Step 2's serve command loads. Injecting the config at deploy time via `DeploymentConfig.config_files` is a tracked follow-up.

Verification: `docker image inspect nemo-agent-igw:test >/dev/null 2>&1 && echo IMAGE_OK || echo IMAGE_MISSING`. If `IMAGE_MISSING`, the build failed; surface the `nemo agents package` output and stop.

## Step 2: Create the DeploymentConfig

Describe the container: image, the `nat serve` command the backend runs inside the sandbox, and the port.

```bash
curl -sf -X POST "$BASE/deployment-configs" -H 'content-type: application/json' -d '{
  "name": "igw-agent-cfg",
  "containers": [{
    "name": "agent",
    "image": "nemo-agent-igw:test",
    "command": ["/workspace/.venv/bin/nat","serve","--config_file","/workspace/config.yaml","--host","0.0.0.0","--port","9000"],
    "ports": [{"containerPort": 9000, "name": "http"}]
  }]
}' | jq .
```

## Step 3: Deploy (executor = openshell-local)

Sandbox is opt-in: name the executor explicitly (`"executor": "openshell-local"`).
There is deliberately no default sandbox executor, so ordinary deployments and the
e2e harness keep their normal docker/k8s path.

```bash
curl -sf -X POST "$BASE/deployments" -H 'content-type: application/json' -d '{
  "name": "igw-agent",
  "deployment_config": "igw-agent-cfg",
  "executor": "openshell-local"
}' | jq .
```

Behind the scenes the `OpenShellDeploymentBackend` generates a default-deny SandboxPolicy (read-only `/opt` for the interpreter; read-write `/home/sandbox`, `/tmp`, `/dev/shm` for the Dask runtime `nat serve` spins up; `run_as_user: sandbox`; a single egress rule to the IGW), creates the sandbox from the image, applies the policy, runs the serve command in the sandbox-writable `serve_workdir` (`/home/sandbox`), and exposes the service through the gateway. A mandatory platform-egress rule is always injected, so a hand-written override policy can never sever the sandbox's path back to the platform.

## Step 4: Wait for READY and read the endpoint

The reconciler drives `PENDING -> STARTING -> READY`, typically well under a minute.

```bash
for i in $(seq 1 30); do
  status=$(curl -sf "$BASE/deployments/igw-agent" | jq -r '.status')
  echo "$status"
  [ "$status" = "READY" ] && break
  [ "$status" = "FAILED" ] && { echo "DEPLOY_FAILED"; break; }
  sleep 3
done
URL=$(curl -sf "$BASE/deployments/igw-agent" | jq -r '.endpoints[0].url')
echo "$URL"      # e.g. http://<sandbox>--<svc>.openshell.localhost:17670/
```

If the status reaches `FAILED` or never leaves `PENDING`/`STARTING`, jump to the recovery table below. Do not proceed to invoke until `READY`.

## Step 5: Invoke the agent

Ask a question that forces the tool plus an LLM call. The LLM traffic egresses only to the platform IGW.

```bash
curl -sf -X POST "${URL}generate" -H 'content-type: application/json' \
  -d '{"input_message":"What is the current date and time? Use your current_datetime tool"}' | jq .
# -> {"value":"The current date and time is 2026-... +0000."}
```

Other routes the served workflow exposes: `POST /v1/chat/completions`, `/chat`, `/v1/workflow`, and `/generate/stream`.

Verification: the response must contain a non-empty `value` (proven live: `{"value":"The current date and time is 2026-... +0000."}`). A `502 Service endpoint is not reachable` means `nat serve` is not up inside the sandbox — usually the baked config path does not match `--config_file` (Step 1/Step 2) or the `model_name` is one the IGW cannot resolve (Step 1). An empty or error `value` means the LLM call was blocked or the model misbehaved. Either way, check the recovery table.

## Step 6 (optional): Prove the egress policy

The security punchline. Show the sandbox can reach the platform but nothing else:

```bash
# the sandbox name is nmp-<hash>; derive it from the endpoint URL (or read `openshell sandbox list`)
SBX=$(curl -sf "$BASE/deployments/igw-agent" | jq -r '.endpoints[0].url' | sed -E 's#^https?://##; s#--.*##')
openshell sandbox exec --name "$SBX" -- curl -s -m 5 https://example.com   # BLOCKED (policy default-deny)
# meanwhile Step 5's LLM call went to host.docker.internal:8080 (allowed)
```

## Step 7: Clean up

```bash
curl -sf -X DELETE "$BASE/deployments/igw-agent"          # tears down the sandbox
curl -sf -X DELETE "$BASE/deployment-configs/igw-agent-cfg"
```

## Gotchas (all verified against a live gateway)

- **The connecting binary must be on the egress allowlist, not curl.** The agent's LLM call is made by the venv/uv Python, so the generated policy lists that interpreter path in the IGW egress rule. A hand-written override that only lists curl will silently block `nat`.
- **Serve workdir must be sandbox-writable.** The image owns `/workspace` as its `agent` user, which the `sandbox` user cannot write. `serve_workdir` is `/home/sandbox`; the policy grants read-write on `/home/sandbox`, `/tmp`, and `/dev/shm` (Dask needs POSIX semaphores under `/dev/shm`).
- **Model choice matters for ReAct, and the model must exist on the IGW.** Use a `model_name` your `nemo models list` actually shows; switchyard names drift between platforms and a missing one makes `nat serve` exit (endpoint 502). A gpt-4o-mini-class model gives clean tool-calling; verbose reasoning models can emit empty content that breaks the ReAct loop.
- **The `react-agent.yml` example carries extras the sandbox path does not want.** Its `wiki_search` tool egresses to Wikipedia, which the sandbox policy blocks (verified: external egress returns no connection while the IGW is reachable), and its `general.telemetry` `nemo_files` tracer expects platform-injected `workspace`/`agent_name` that the bake-and-serve path does not provide. A datetime-only query (`current_datetime`) works cleanly; if serve or a query misbehaves, trim the `wiki` tool and the telemetry block from your copy.
- **Platform must bind 0.0.0.0.** Bound to `127.0.0.1`, `host.docker.internal` (the docker bridge gateway, e.g. `172.18.0.1`) is unreachable from the sandbox and every LLM call fails.
- **`sandbox exec` rejects newlines in args.** To push a file into a sandbox by hand, base64-encode it (`echo <b64> | base64 -d > f`) or use `sandbox create --upload <file>`.
- **Endpoint host is docker-driver specific.** The exposed `host.docker.internal` URL assumes the docker driver.

## If verification fails

| Symptom | Cause | Recovery |
| --- | --- | --- |
| `openshell gateway list` / `sandbox list` cannot reach the gateway | Gateway not running | Start the docker-driver gateway (Pre-flight step 1 / OpenShell's container-gateway doc); re-check |
| `health/ready` not `ready` | Platform down | Route to `nemo-setup`, return when ready |
| Deploy `FAILED` with an unknown/unregistered executor error | Platform started without the executor config | Restart with `nemo services run --host 0.0.0.0 --port 8080 --config packages/nmp_platform/config/local.yaml` (the default config has no `deployments:` block) |
| `openshell gateway list` shows the endpoint on `:8080` | Gateway collides with the platform port | Recreate the gateway on `:17670` (docker driver, plaintext) per Pre-flight step 1; `:8080` belongs to the platform |
| Deploy stuck `PENDING`/`STARTING` | Image missing sandbox user, or serve command wrong | `openshell sandbox list`; inspect the sandbox; confirm Step 1 used `--sandbox-runtime openshell` |
| Deploy `FAILED` | Policy or gateway rejected the sandbox | Check platform logs (`nemo services logs -n 100`) and the deployments reconciler output |
| Invoke returns `502 Service endpoint is not reachable` | `nat serve` never bound `:9000` inside the sandbox: baked config path ≠ `--config_file`, or a `model_name` the IGW cannot resolve | `READY` means the sandbox is up, not that serve is listening. Confirm the config is where serve looks: `openshell sandbox exec --name <nmp-…> -- ls /workspace` (expect `config.yaml`). Verify `model_name` exists (`nemo models list`). Probe serve: `openshell sandbox exec --name <nmp-…> -- curl -s -o /dev/null -w '%{http_code}' localhost:9000/` |
| Invoke returns empty/error `value` | LLM call blocked or model misbehaved | Confirm platform bound `0.0.0.0`; confirm the venv python is on the egress allowlist; try a gpt-4o-mini-class model |
| `example.com` reachable in Step 6 | Egress policy not applied | Confirm executor is `openshell-local` and the generated policy is attached to the sandbox |
| `ModuleNotFoundError: openshell` at deploy, or `python-on-whales` missing at package | workspace extras not installed | `uv sync --frozen --all-packages --all-extras` |

Do not claim the deployment succeeded until Step 5 prints a non-empty `value`.

## Related skills

- `nemo-build-agent` — scaffold, validate, and build the NAT agent image before deploying it here.
- `nemo-try-agent` — query an already-deployed agent.
- `nemo-status` — read-only health dashboard for platform, agents, providers, and models.
- `inference` — register providers and virtual models the agent's IGW model name resolves to.

## Known limitations

- The NAT config is baked into the image; `config_files` injection at deploy time is a follow-up.
- The exposed endpoint host (`host.docker.internal`) is docker-driver specific.
- Proven live end-to-end under AIRCORE-889, and re-validated green on 2026-07-16 (package -> deploy -> READY -> invoke returned a real `value`, egress to `example.com` blocked while the IGW stayed reachable) after the config-path and model fixes. That validation used a plaintext docker gateway; the container-gateway `:17670` bring-up in Pre-flight step 1 is the documented equivalent — confirm it once in your environment before recording. The flow depends on the `openshell-local` executor wiring landing in your platform config (loaded via `--config`).
