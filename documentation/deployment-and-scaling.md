# SalesPilot AI — Deployment, Scalability & Cost Estimation

## 1. AWS VPS Deployment Instructions (EC2 + Docker Compose)

### Prerequisites
- Ubuntu 24.04 LTS EC2 instance (minimum `t3.small` / 2 vCPU, 2 GB RAM for MVP; `t3.medium` recommended).
- Security Group inbound rules: `22/TCP` (SSH restricted to admin IP), `80/TCP` (HTTP redirect), `443/TCP` (HTTPS).
- Note on Browser Microphone Permissions: Browsers require HTTPS (`https://`) to grant `navigator.mediaDevices.getUserMedia` outside `localhost`. Terminate TLS in front of the `frontend` Nginx container using Caddy, Certbot + host Nginx, or an AWS Application Load Balancer (ALB).

### Deploy Steps
1. Install Docker Engine & Compose plugin:
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2
   sudo usermod -aG docker $USER
   ```
2. Clone repository and create `.env` from `.env.example` (never commit `.env`):
   ```bash
   cp .env.example .env
   ```
   Configure strong values and real provider keys in `.env`:
   - `ENVIRONMENT=production`, `DEBUG=false`
   - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
   - `CORS_ORIGINS=https://your-domain.com`
   - `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`
   - `STT_PROVIDER=deepgram` (or `whisper`), `DEEPGRAM_API_KEY=...`
   - `TTS_PROVIDER=elevenlabs`, `ELEVENLABS_API_KEY=...`
   Note: API credentials remain strictly inside the `backend` container environment and are never passed into the `frontend` Docker build (`VITE_API_BASE_URL=""`).
3. Validate configuration, build, and start containers:
   ```bash
   docker compose config
   docker compose up -d --build
   ```
4. Verify health checks:
   ```bash
   docker compose ps
   curl -fsS http://127.0.0.1/api/v1/health/ready
   ```

---

## 2. Scalability Architecture for 100,000 Registered Users

> **Load Testing Note:** Actual load testing has not been performed in this workspace; the capacity numbers and costs below are architectural estimates.

### Registered vs. Concurrent Active Users
Assuming a B2B SaaS workload across 100,000 registered user accounts (~5,000–10,000 tenant organizations):
- **Daily Active Users (DAU):** ~10,000–15,000 (10–15%)
- **Peak Concurrent Dashboard/CRM Users:** ~500–1,500 simultaneous HTTP clients
- **Peak Concurrent Voice Turns:** ~50–150 active voice turns/minute (1 turn = ~5–15s customer audio -> STT -> LLM/RAG -> TTS)

### Target Production Architecture
1. **Load Balancing & Edge TLS:** AWS ALB / Cloudflare in front of auto-scaling stateless FastAPI/Uvicorn pods (`2–4` workers per node, horizontal scaling based on CPU / p95 latency) plus CloudFront + S3 for static React bundles.
2. **Database & Connection Pooling:** Managed RDS PostgreSQL (`pgvector` enabled) with Read Replica for dashboard/analytics queries, fronted by **PgBouncer** (transaction pooling) so horizontal backend workers do not exhaust PostgreSQL `max_connections` (`DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=10` per app worker).
3. **Redis Caching & Rate Limiting:** Managed ElastiCache Redis for:
   - Shared TTS audio byte cache across stateless backend instances (replaces single-process in-memory `TTSAudioCache`),
   - Dashboard overview micro-caching (15–30s TTL),
   - Per-tenant / per-IP sliding-window API rate limiting to protect upstream Gemini, Deepgram, and ElevenLabs quotas.
4. **Asynchronous Background Workers:** Celery / ARQ + Redis queue for heavy document chunking/embedding ingestion (large PDFs), batch memory extraction, and post-call summary generation off the request path.
5. **Object Storage:** Amazon S3 (private encrypted buckets with presigned URLs) for uploaded PDFs/TXT documents and optional compliance audio recordings, keeping binary blobs out of PostgreSQL.
6. **Observability:** Structured JSON logs (`X-Request-ID` propagation already active) shipped to CloudWatch / OpenTelemetry + Prometheus metrics (p95 STT/LLM/TTS stage latency, 4xx/5xx error rate, queue depth).

---

## 3. Estimated Monthly Infrastructure & AI API Costs

| Usage Tier | Assumed Monthly Volume | Infrastructure (Compute, RDS + pgvector, Redis, S3, ALB) | LLM (Gemini 2.5 Flash + Embeddings) | STT (Deepgram Nova-2 @ ~$0.0043/min) | TTS (ElevenLabs Multilingual v2) | Estimated Total / Month |
|---|---|---:|---:|---:|---:|---:|
| **Low (Pilot / Early)** | 1,000 active callers, 10,000 voice turns (~2 min/call -> 20,000 min/mo), ~3M TTS chars | ~$120 (Single EC2 `t3.medium` / small RDS + S3) | ~$15 | ~$86 | ~$99 (Pro/Scale tier) | **~$320 / mo** |
| **Medium (Growth)** | 15,000 active callers, 150,000 turns (~150,000 audio min/mo), ~30M TTS chars (with TTS caching) | ~$650 (Multi-AZ RDS + Redis + 3x ECS/EC2 nodes + ALB) | ~$120 | ~$645 | ~$990 | **~$2,405 / mo** |
| **High (100k Scale)** | 50,000 active callers, 1,000,000 turns (~1,000,000 audio min/mo), ~150M TTS chars (after ~30% cache hit savings) | ~$2,100 (Scaled RDS + Read Replica + PgBouncer + Redis Cluster + Autoscaling + S3/ALB) | ~$800 | ~$4,300 | ~$4,500–$8,000 (Enterprise volume pricing) | **~$11,700–$15,200 / mo** |

### Cost-Optimization Levers
- **TTS Caching (implemented):** Caching synthesized audio for repeated greetings, FAQs, and confirmation prompts directly cuts ElevenLabs character spend by 20–35%.
- **Short Conversational Prompts & Model Routing:** Use Gemini Flash for turn-by-turn agent execution and reserve heavier reasoning only where needed.
- **Volume Contracts:** Above 500k audio minutes/month, Deepgram and ElevenLabs enterprise commitments typically reduce per-minute/per-character unit rates.
