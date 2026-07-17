# OpenShell sandboxed deployment — end-to-end demo

This runbook walks the full **create → package → deploy → invoke** flow for an agent deployed as a **policy-governed OpenShell sandbox** on a local NeMo Platform. It doubles as the recording script for the AIRCORE-872 demo.

## What it shows

An ordinary NAT ReAct agent is deployed through the standard NeMo **deployments API**, but the executor is `openshell-local`, so the agent runs inside an OpenShell sandbox under a generated **SandboxPolicy**:

- **Landlock filesystem/process isolation** — the agent runs as the unprivileged `sandbox` user with a default-deny filesystem allowlist.
- **Default-deny egress** — the only outbound path the sandbox is granted is back to the NeMo platform (the Inference Gateway). Every LLM call the agent makes is forced through the platform; a call to anywhere else (e.g. `example.com`) is blocked at the sandbox boundary.

The headline: **the same agent image, deployed unchanged, gets network-egress governance for free** — its model traffic can only reach the platform.

---

## Installing the openshell SDK

The backend depends on the published `openshell` Python SDK. It is a normal PyPI dependency now (`openshell==0.0.83`), declared as the plugin's optional `[openshell]` extra and its dev dependency-group in `plugins/nemo-deployments/pyproject.toml`. A workspace `uv sync` resolves it from PyPI like any other dependency; no wheel download or `[tool.uv.sources]` pin is needed.

A bootstrapped workspace already has it (the plugin ships `openshell` in its dev group, so `make bootstrap-python` / `uv sync --all-packages` installs it). To pull just the backend extra into a standalone environment, scope it to the package:

```bash
uv sync --package nemo-deployments-plugin --extra openshell
```

Notes:

- The published wheels are `py3-none` (pure Python plus bundled proto stubs), so they run on any Python `>=3.11,<3.14`. The Linux wheels are `manylinux_2_39`, which requires host glibc `>=2.39`.
- To try the SDK in a throwaway env: `uv pip install openshell==0.0.83`.

---

## Prerequisites

You need three things running or available. See `SETUP.md` at the repo root for the platform, and the OpenShell repo for the gateway.

1. **OpenShell gateway on `:17670`** (docker driver, plaintext). `:17670` is
   OpenShell's documented docker default. It must NOT be `:8080`: that belongs to
   the NeMo platform. Two things steer you onto `:8080` and cause the collision, so
   avoid both: OpenShell's gateway container image defaults its CMD to `--port 8080`
   (the `deploy/docker` compose file publishes `:8080` unchanged), and the CLI's
   throwaway `openshell gateway add http://127.0.0.1:8080` example.

   Bring one up with the compose file shipped next to this runbook
   (`docker-compose.yml` + `gateway.toml` in this directory), pinned to the docker
   driver, plaintext, on `:17670`. It is adapted from OpenShell's
   `deploy/docker/docker-compose.yml` (the gateway auto-extracts the sandbox
   supervisor on first start), with three changes proven necessary here: the port
   is set via an explicit `command` override (compose's `command: []` does NOT
   clear the image's baked `--port 8080`), the port is published on all host
   interfaces (so sandbox containers can reach the gateway at the bridge IP, not
   just loopback), and `gateway.toml` carries the JWT keys docker sandboxes
   require. Generate those keys once, then start it:

   ```bash
   # one-time: generate the JWT signing keys the docker driver needs to mint
   # sandbox tokens (writes /var/lib/openshell/tls/jwt/*). Re-run only if the
   # /var/lib/openshell state dir is wiped.
   docker run --rm --user 0 -v /var/lib/openshell:/var/lib/openshell \
     ghcr.io/nvidia/openshell/gateway:latest generate-certs \
     --output-dir /var/lib/openshell/tls \
     --server-san 127.0.0.1 --server-san localhost --server-san host.openshell.internal

   docker compose -f plugins/nemo-deployments/examples/openshell/docker-compose.yml up -d
   openshell gateway add http://127.0.0.1:17670 --local --name docker-dev
   ```

   Then confirm the CLI reaches it (the endpoint column must read `:17670`, not
   `:8080`):

   ```bash
   openshell gateway list          # * docker-dev  http://127.0.0.1:17670  ... plaintext
   openshell sandbox list          # reaches the gateway (e.g. "No sandboxes found.")
   ```

   Tear the gateway down after the demo with `docker compose -f
   plugins/nemo-deployments/examples/openshell/docker-compose.yml down`.

   > Validated on this Linux box up to a live sandbox: `openshell sandbox create
   > --from base` succeeds, its supervisor connects, and `host.docker.internal`
   > resolves to the host (the `platform_egress` path in Step 2). The full NeMo
   > deploy (Steps 1-6) additionally needs the platform running on the config in
   > Step 2; run it end to end once before recording. Docker Desktop
   > (macOS/Windows) provides `host.docker.internal` automatically; on Linux the
   > docker driver injects it into sandboxes (confirmed here).

2. **NeMo platform started with the `openshell-local` executor loaded.** The
   executor lives in `packages/nmp_platform/config/local.yaml`, which is NOT the
   config `nemo services run` loads by default (that bundled default has no
   `deployments:` block at all). You MUST pass it with `--config`, or the executor
   never registers and every deploy below fails with an unknown-executor error.
   The registered block:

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
             binaries: [/workspace/.venv/bin/python3.13]
     # No default_executor: sandbox is opt-in; the deploy in Step 3 names it.
   ```

   Start the platform bound to `0.0.0.0` (so the sandbox can reach the IGW at the
   host; `host.docker.internal` resolves to the docker bridge gateway, e.g.
   `172.18.0.1`) and pointed at that config:

   ```bash
   export NMP_BASE_URL=http://localhost:8080
   nemo services run --host 0.0.0.0 --port 8080 \
     --config packages/nmp_platform/config/local.yaml
   curl -sf http://localhost:8080/health/ready      # {"status":"ready"}
   ```

3. **A sandbox-compatible agent image** (built in Step 1 below). Packaging (Step 1) needs the agents plugin `container` extra (`python-on-whales`); if `nemo agents package` complains it is missing, `uv sync --frozen --all-packages --all-extras`.

Convenience for the curl steps:

```bash
BASE=http://localhost:8080/apis/deployments/v2/workspaces/default
```

---

## Step 1 — Package the agent as a sandbox image

Point the agent's LLM at the **Inference Gateway** (the URL the sandbox will use) and build with the OpenShell sandbox runtime profile. Copy the in-repo example into its own clean directory **named `config.yaml`** and edit the copy (do not touch the repo file):

```bash
mkdir -p /tmp/igw-agent
cp plugins/nemo-agents/examples/react-agent/react-agent.yml /tmp/igw-agent/config.yaml
```

The clean dir and the `config.yaml` name both matter: `nemo agents package` uses the file's **parent dir as the Docker build context** (bare `/tmp` can hold a file that breaks `docker buildx`) and bakes the file to **`/workspace/<basename>`**, so `config.yaml` lands at `/workspace/config.yaml` (the path Step 2's serve command loads). A mismatch is invisible: the deploy reaches `READY` but every invoke `502`s.

Set the copy's LLM block so the model resolves through IGW from inside the sandbox. `model_name` must be a model that exists on your IGW (`nemo models list`); switchyard names drift between platforms and a missing one makes `nat serve` exit:

```yaml
llms:
  llm:
    _type: openai
    base_url: http://host.docker.internal:8080/apis/inference-gateway/v2/workspaces/default/openai/-/v1
    api_key: not-used                         # IGW handles auth
    model_name: azure-openai-gpt-4o-mini      # example; use a model `nemo models list` shows. gpt-4o-mini-class = clean ReAct tool-calling
    temperature: 0.0
```

Build the image with the OpenShell runtime profile (adds the `sandbox` user, etc.):

```bash
nemo agents package \
  --agent  /tmp/igw-agent/config.yaml \
  --nat-version 1.8.0 \
  --sandbox-runtime openshell \
  --tag    nemo-agent-igw:test
```

The `--sandbox-runtime openshell` flag (AIRCORE-888) renders a provider-neutral sandbox profile into the image build. The config is baked to `/workspace/config.yaml` (because the copy is named `config.yaml`), which is exactly what Step 2's serve command loads. Deploy-time config injection via `DeploymentConfig.config_files` is a tracked follow-up.

---

## Step 2 — Create the DeploymentConfig

Describe the container: the image, the `nat serve` command, and the port. The serve command is what the backend runs inside the sandbox.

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

---

## Step 3 — Deploy (executor = openshell-local)

Create the Deployment. Sandbox is opt-in, so you must name the executor: there is
no default sandbox executor (that is deliberate, so ordinary deployments and the
e2e harness keep their normal docker/k8s path).

```bash
curl -sf -X POST "$BASE/deployments" -H 'content-type: application/json' -d '{
  "name": "igw-agent",
  "deployment_config": "igw-agent-cfg",
  "executor": "openshell-local"
}' | jq .
```

Behind the scenes the `OpenShellDeploymentBackend`:

1. **Generates a SandboxPolicy** (AIRCORE-891): default-deny filesystem (`read_only: /opt` for the interpreter; `read_write: /home/sandbox, /tmp, /dev/shm` for the Dask runtime `nat serve` spins up), `run_as_user: sandbox`, and a single egress rule to `platform_egress` (the IGW). A mandatory `nemo_platform` egress rule is always injected, so a hand-written policy can never sever the sandbox's path back to the platform.
2. **Creates the sandbox** from the image and applies the policy.
3. **Runs the serve command** in the sandbox-writable `serve_workdir` (`/home/sandbox` — the image legitimately owns `/workspace` as its `agent` user, which the `sandbox` user cannot write).
4. **Exposes the service** through the gateway and reports the URL.

---

## Step 4 — Wait for READY and read the endpoint

The reconciler drives `PENDING → STARTING → READY` (typically well under a minute).

```bash
# poll status
curl -sf "$BASE/deployments/igw-agent" | jq -r '.status'

# grab the exposed endpoint once READY
URL=$(curl -sf "$BASE/deployments/igw-agent" | jq -r '.endpoints[0].url')
echo "$URL"      # e.g. http://<sandbox>--<svc>.openshell.localhost:17670/
```

---

## Step 5 — Invoke the agent

Ask a question that forces the tool plus an LLM call. The LLM traffic egresses **only** to the platform IGW.

```bash
curl -sf -X POST "${URL}generate" -H 'content-type: application/json' \
  -d '{"input_message":"What is the current date and time? Use your current_datetime tool"}' | jq .
# -> {"value":"The current date and time is 2026-... +0000."}
```

Other routes the served workflow exposes: `POST /v1/chat/completions`, `/chat`, `/v1/workflow`, and `/generate/stream`.

### (Optional) Prove the egress policy

Show that the sandbox can reach the platform but nothing else — the security punchline:

```bash
# sandbox name is nmp-<hash>; derive it from the endpoint URL (or read `openshell sandbox list`)
SBX=$(curl -sf "$BASE/deployments/igw-agent" | jq -r '.endpoints[0].url' | sed -E 's#^https?://##; s#--.*##')
openshell sandbox exec --name "$SBX" -- curl -s -m 5 https://example.com   # BLOCKED (policy default-deny)
# meanwhile Step 5's LLM call went to host.docker.internal:8080 (allowed)
```

---

## Step 6 — Clean up

```bash
curl -sf -X DELETE "$BASE/deployments/igw-agent"          # tears down the sandbox
curl -sf -X DELETE "$BASE/deployment-configs/igw-agent-cfg"
```

---

## Recording notes / narration beats

1. "This is a normal NAT ReAct agent — nothing sandbox-specific in the agent code."
2. Step 1: "We build it with `--sandbox-runtime openshell`. Same agent, sandbox-ready image."
3. Step 3: "We deploy through the standard deployments API — the only difference is the executor is `openshell-local`. The backend generates a Landlock plus egress policy automatically."
4. Step 5: "It answers correctly — its LLM call went through the platform gateway."
5. Optional egress step: "But if the agent tries to phone home anywhere else, the sandbox blocks it. Egress is governed by policy, not by trust."

## Known limitations (demo build)

- The NAT config is **baked into the image**; `config_files` injection at deploy time is a follow-up.
- The exposed endpoint host (`host.docker.internal`) is **docker-driver specific**.
