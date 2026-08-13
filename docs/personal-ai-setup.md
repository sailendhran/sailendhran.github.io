# Qwen3.5-122B on DGX Spark — Docker stack + Tailscale mobile access

Local inference stack reachable from your phone, with nothing exposed to the public internet.

**Architecture**

```
Phone (Tailscale app)
      │  WireGuard tunnel
      ▼
DGX tailscale0  100.x.x.x:8080
      │
      ▼
┌─────────────────────────────────────────┐
│  docker network: llm                     │
│                                          │
│   open-webui  ──▶  vllm-qwen :8000       │
│       │                                  │
│       └────────▶  searxng   :8080        │
└─────────────────────────────────────────┘
```

Only `open-webui` publishes a port, and only onto the Tailscale interface. `vllm-qwen` and `searxng` have no published ports at all — they're reachable solely by container name from inside the `llm` network. That's stronger than binding to loopback.

---

## Phase 0 — Docker network

Container-name DNS resolution (`http://vllm-qwen:8000`) only works on user-defined networks. The default bridge has no DNS, which is the cause of `Could not resolve host: searxng`.

```bash
docker network create llm
```

Every container below must have `--network llm` in its `docker run` line. Attaching after the fact with `docker network connect llm <name>` works and survives restarts, but **not** removal and recreation — so put it in the run command.

---

## Phase 1 — API key

```bash
openssl rand -hex 32 > ~/.config/vllm-api-key
chmod 600 ~/.config/vllm-api-key
```

Append it to your existing env file (which should already be `chmod 600` — check):

```bash
echo "VLLM_API_KEY=$(cat ~/.config/vllm-api-key)" >> ~/.config/hf.env
chmod 600 ~/.config/hf.env
```

vLLM reads `VLLM_API_KEY` from the environment, so no `--api-key` flag is needed on the command line.

---

## Phase 2 — vLLM

```bash
docker run -d --name vllm-qwen \
  --network llm \
  --gpus all --ipc=host --shm-size=16g \
  --env-file ~/.config/hf.env \
  -v ~/.cache/huggingface:/root/.cache/huggingface \
  --restart unless-stopped \
  --health-cmd "curl -f http://localhost:8000/health || exit 1" \
  --health-interval 30s \
  --health-start-period 600s \
  nvcr.io/nvidia/vllm:26.06-py3 \
  vllm serve RedHatAI/Qwen3.5-122B-A10B-NVFP4 \
    --host 0.0.0.0 --port 8000 \
    --served-model-name qwen3.5-122b \
    --gpu-memory-utilization 0.72 \
    --max-model-len 32768 \
    --max-num-seqs 4 \
    --reasoning-parser qwen3 \
    --enable-auto-tool-choice \
    --tool-call-parser qwen3_coder \
    --trust-remote-code
```

Changes from the original run command:

| Change | Why |
|---|---|
| `--network llm` | Container-name DNS |
| **no `-p 8000:8000`** | Nothing published to the host at all |
| `--restart unless-stopped` | Survives reboots (replaces systemd) |
| `--health-cmd` | `docker ps` shows *loaded*, not just *running* |
| `--health-start-period 600s` | A 122B NVFP4 load takes minutes; without this it flaps unhealthy on startup |

`--host 0.0.0.0` stays as-is. That's the bind inside the container's own network namespace — changing it to `127.0.0.1` would make the container unreachable from its peers. Exposure is controlled by the absence of `-p`, not by this flag.

`--enable-auto-tool-choice` with `--tool-call-parser qwen3_coder` is what makes web search work later. Without it the model can't emit tool calls the server will parse.

Wait for the load, then verify:

```bash
docker ps                                  # STATUS should reach (healthy)
docker logs -f vllm-qwen                   # watch for the startup complete line
```

---

## Phase 3 — SearXNG

Self-hosted metasearch. No API keys, no query data leaving the box.

```bash
mkdir -p ~/searxng
cat > ~/searxng/settings.yml <<'EOF'
use_default_settings: true
server:
  secret_key: "REPLACE_ME"
  limiter: false
  bind_address: "0.0.0.0"
  port: 8080
search:
  safe_search: 0
  autocomplete: ""
  default_lang: "en"
  formats:
    - html
    - json
EOF
sed -i "s|REPLACE_ME|$(openssl rand -hex 32)|" ~/searxng/settings.yml

docker run -d --name searxng \
  --network llm \
  -v ~/searxng:/etc/searxng:rw \
  --restart unless-stopped \
  searxng/searxng:latest
```

Two settings in that file matter more than they look:

- **`formats: [html, json]`** — JSON output is off by default, and Open WebUI's queries get rejected with `403 Forbidden` without it. This is the single most common failure in this setup.
- **`limiter: false`** — otherwise SearXNG rate-limits your own assistant. Safe here because nothing outside the `llm` network can reach it.

---

## Phase 4 — Open WebUI

```bash
docker run -d --name open-webui \
  --network llm \
  -p 100.101.102.103:8080:8080 \
  -e OPENAI_API_BASE_URL=http://vllm-qwen:8000/v1 \
  -e OPENAI_API_KEY=$(cat ~/.config/vllm-api-key) \
  -e ENABLE_SIGNUP=false \
  -v openwebui:/app/backend/data \
  --restart unless-stopped \
  ghcr.io/open-webui/open-webui:main
```

Substitute your own Tailscale IP from `tailscale ip -4`.

The `-p 100.101.102.103:8080:8080` binds **only** to the Tailscale interface. A bare `-p 8080:8080` would publish on every interface including your public IP — and Docker writes its rules into the `DOCKER-USER` chain on FORWARD, which UFW (operating on INPUT) never sees. A locked-down `ufw status` will not save you here. **The publish flag is the control.**

`ENABLE_SIGNUP=false` stops anyone who does reach it from self-registering an account.

Caveat: the Tailscale interface must exist before Docker starts, or this bind fails on reboot. If you hit that, wrap the container in a systemd unit with `After=tailscaled.service`.

---

## Phase 5 — Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --ssh --hostname=dgx-spark
```

Follow the auth URL and approve the machine. `--ssh` brokers SSH sessions with tailnet identity, so you can close port 22 to the public internet and still connect from Blink or Termius.

```bash
tailscale ip -4        # the 100.x.x.x for the Open WebUI publish flag
tailscale status       # confirms peers
```

In the admin console at login.tailscale.com:

- **DNS → enable MagicDNS** — gives you `dgx-spark.tailXXXX.ts.net` instead of the raw IP.
- **Machines → dgx-spark → disable key expiry** — otherwise the node silently drops off the tailnet every 180 days, mid overnight agent run.

Install Tailscale on the phone, sign in with the same account.

---

## Phase 6 — Enable web search

Weights can't reach the internet. Outbound connectivity was never the blocker — `ufw default allow outgoing` and Docker's default egress already cover it. What's needed is a *tool* that fetches results and puts them in context.

Test the path before touching the UI:

```bash
docker exec open-webui curl -s "http://searxng:8080/search?q=test&format=json" | head -c 200
```

JSON means good. `403` means the `formats` block didn't take. `Could not resolve host` means a container isn't on the `llm` network.

Then in Open WebUI → **Admin Settings → Web Search**:

| Setting | Value |
|---|---|
| Enable Web Search | on |
| Web Search Engine | `searxng` |
| Searxng Query URL | `http://searxng:8080/search?q=<query>` |
| **Bypass Web Loader** | **on** |
| Search Result Count | 3–5 |

Keep the literal `<query>` placeholder in the URL — Open WebUI substitutes it.

**Bypass Web Loader is not optional on 2026 builds.** Without it, results come back from SearXNG but never reach the model on a tool call, and the failure is silent — the model just answers from weights as though nothing happened.

Use it by enabling the web search toggle in the chat input, or asking for something clearly post-cutoff and watching for the tool call in the response.

Keep the result count modest. At `--max-model-len 32768` with `--max-num-seqs 4`, five full page loads will eat your context before the model gets to reason.

---

## Phase 7 — UFW

Useful for SSH and anything non-Docker. It is **not** what protects these containers — the publish flags are.

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on tailscale0
sudo ufw allow 41641/udp                                  # Tailscale direct connections
sudo ufw allow from 192.168.1.0/24 to any port 22 proto tcp   # keep until Tailscale SSH is proven
sudo ufw enable
```

**Don't enable UFW until you have a confirmed second way in.** Test Tailscale SSH from the phone first, or stay on a physical console.

Once proven:

```bash
sudo ufw delete allow from 192.168.1.0/24 to any port 22 proto tcp
```

---

## Verification

```bash
docker network inspect llm -f '{{range .Containers}}{{.Name}} {{end}}'
# expect: vllm-qwen open-webui searxng

ss -tlnp | grep 8080        # 100.x.x.x only — NOT 0.0.0.0
ss -tlnp | grep 8000        # expect nothing
docker ps                   # vllm-qwen (healthy)
```

External check: phone on cellular, **Tailscale off**, confirm the VPN icon is gone from the status bar, then try `http://YOUR_PUBLIC_IP:8080`. Should time out.

Note that many NZ mobile and residential plans sit behind CGNAT, in which case inbound never reaches you regardless of what's listening. A timeout is therefore weak evidence — trust the `ss` output over the connectivity test.

---

## Appendix — docker-compose equivalent

Three containers with this many flags is past the point where compose pays for itself. Version this in git.

`~/llm-stack/docker-compose.yml`:

```yaml
services:
  vllm-qwen:
    image: nvcr.io/nvidia/vllm:26.06-py3
    container_name: vllm-qwen
    restart: unless-stopped
    env_file: ~/.config/hf.env
    ipc: host
    shm_size: 16g
    volumes:
      - ~/.cache/huggingface:/root/.cache/huggingface
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
    command: >
      vllm serve RedHatAI/Qwen3.5-122B-A10B-NVFP4
      --host 0.0.0.0 --port 8000
      --served-model-name qwen3.5-122b
      --gpu-memory-utilization 0.72
      --max-model-len 32768
      --max-num-seqs 4
      --reasoning-parser qwen3
      --enable-auto-tool-choice
      --tool-call-parser qwen3_coder
      --trust-remote-code
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      start_period: 600s

  searxng:
    image: searxng/searxng:latest
    container_name: searxng
    restart: unless-stopped
    volumes:
      - ~/searxng:/etc/searxng:rw

  open-webui:
    image: ghcr.io/open-webui/open-webui:main
    container_name: open-webui
    restart: unless-stopped
    ports:
      - "100.101.102.103:8080:8080"
    environment:
      - OPENAI_API_BASE_URL=http://vllm-qwen:8000/v1
      - OPENAI_API_KEY=${VLLM_API_KEY}
      - ENABLE_SIGNUP=false
    volumes:
      - openwebui:/app/backend/data
    depends_on:
      vllm-qwen:
        condition: service_healthy

volumes:
  openwebui:

networks:
  default:
    name: llm
    external: true
```

`docker compose up -d`. The `depends_on` with `condition: service_healthy` means Open WebUI won't start until the model has actually finished loading — which is why the healthcheck was worth adding.