# Local Voice Setup

This setup runs the open-source LiveKit server and the SalesPilot voice
foundation locally. It does not require LiveKit Cloud, SIP, PSTN, STT, TTS or
an LLM provider. LiveKit API secrets stay in the backend and voice worker.

## Environment

Copy the Docker environment template:

```powershell
Copy-Item infra/docker/.env.example infra/docker/.env
```

```bash
cp infra/docker/.env.example infra/docker/.env
```

The template uses only local development credentials:

| Variable | Default | Use |
| --- | --- | --- |
| `LIVEKIT_API_KEY` | `devkey` | LiveKit development API key |
| `LIVEKIT_API_SECRET` | `secret` | LiveKit development API secret |
| `LIVEKIT_AGENT_NAME` | `salespilot-voice-agent` | Explicit agent dispatch name |
| `LIVEKIT_TOKEN_TTL_SECONDS` | `600` | Participant token lifetime |
| `LIVEKIT_PUBLIC_URL` | `ws://localhost:7880` | WebSocket URL returned to the browser |
| `LIVEKIT_NODE_IP` | `127.0.0.1` | Media candidate address |

Never commit real secrets or expose `LIVEKIT_API_SECRET` to Next.js.

## Windows: Docker Desktop

1. Start Docker Desktop.
2. Copy `infra/docker/.env.example` to `infra/docker/.env`.
3. Start the stack:

```powershell
docker compose -f infra/docker/docker-compose.yml up --build
```

4. Apply database migrations:

```powershell
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
```

Open `http://localhost:3000/voice`. LiveKit uses localhost ports `7880`,
`7881` and UDP `7882`.

## Ubuntu

Install Docker Engine and the Docker Compose plugin, then copy the environment
template and start the same stack:

```bash
cp infra/docker/.env.example infra/docker/.env
docker compose -f infra/docker/docker-compose.yml up --build
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
```

## Native voice worker

The Docker stack already starts the worker. For native development:

```powershell
cd apps/voice-agent
Copy-Item .env.example .env
uv sync --frozen
uv run python -m app.agent dev
```

```bash
cd apps/voice-agent
cp .env.example .env
uv sync --frozen
uv run python -m app.agent dev
```

The worker must use `LIVEKIT_URL=ws://localhost:7880` when LiveKit runs on the
host.

## Backend API

The authenticated endpoints are:

- `POST /api/v1/voice/token` — requires a selected organization and
  `calls:takeover` permission.
- `GET /api/v1/voice/status` — requires a selected organization and
  `calls:read` permission.

Use a normal SalesPilot access token. The token response contains a short-lived
participant JWT and room name; it never contains the LiveKit API secret.

## Browser-to-agent test

1. Start the LiveKit, API, web and voice-agent services.
2. Register or sign in and select an organization.
3. Open `/voice`.
4. Confirm the status card reports configuration and server reachability.
5. Click **Connect microphone** and allow microphone access.
6. Wait a few seconds and confirm the AI agent appears in Participants.
7. In voice-agent logs, confirm `voice.audio.subscribed` appears.
8. Mute and unmute the microphone.
9. Disconnect and reconnect; each connection creates a new opaque room.

No audio is recorded or stored by Phase 6.

## Troubleshooting

- **Server unreachable:** Run
  `docker compose -f infra/docker/docker-compose.yml ps livekit` and inspect
  `docker compose -f infra/docker/docker-compose.yml logs livekit`.
- **Agent missing:** Inspect
  `docker compose -f infra/docker/docker-compose.yml logs voice-agent`.
  The agent name in worker logs must equal `LIVEKIT_AGENT_NAME`.
- **Microphone denied:** Allow microphone access for `localhost:3000`, close
  another application using the device, and retry.
- **Browser cannot connect:** Confirm `LIVEKIT_PUBLIC_URL=ws://localhost:7880`
  and LiveKit port `7880` is published to the host.
- **Docker Hub cannot pull LiveKit:** Build the pinned fallback:

```powershell
docker build -f infra/docker/livekit/Dockerfile.dev `
  -t salespilot-livekit:1.13.11-dev infra/docker/livekit
```

Set `LIVEKIT_IMAGE=salespilot-livekit:1.13.11-dev` in
`infra/docker/.env`, then restart the stack.

## Phase 7 local speech processing

Phase 7 adds faster-whisper CPU speech recognition and Piper text-to-speech.
It does not use an LLM or paid provider.

| Variable | Default | Use |
| --- | --- | --- |
| `WHISPER_MODEL` | `small` | Faster-Whisper model size; `small` is a reasonable 16 GB RAM starting point |
| `WHISPER_DEVICE` | `cpu` | CPU by default |
| `WHISPER_COMPUTE_TYPE` | `int8` | CPU quantization |
| `PIPER_SPEED` | `1.0` | Piper speech speed |
| `PIPER_EN_MODEL` | `/models/en_US-lessac-medium.onnx` | English Piper model |
| `PIPER_HI_MODEL` | `/models/hi_IN-priyanka-medium.onnx` | Hindi Piper model |

Download the two Piper model pairs before using synthesis:

```powershell
cd apps/voice-agent
.\download-models.ps1
docker compose -f ../../infra/docker/docker-compose.yml cp models/. voice-agent:/models/
```

```bash
cd apps/voice-agent
./download-models.sh
docker compose -f ../../infra/docker/docker-compose.yml cp models/. voice-agent:/models/
```

Faster-Whisper downloads its selected model into the `voice_models` Docker
volume when it is first loaded. English and Hindi are detected automatically;
mixed-language turns are passed through the same multilingual model, but
code-switching accuracy is not guaranteed.

### Voice licences

Check the licence shown on each individual Piper voice model card before
redistribution or a production deployment:

- English Lessac medium:
  `https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0/en/en_US/lessac/medium`
- Hindi Priyanka medium:
  `https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0/hi/hi_IN/priyanka/medium`

The downloaded files remain in the local Docker volume and are not exposed to
the Next.js browser.

### Speech test

1. Rebuild and start `voice-agent`:  
   `docker compose -f infra/docker/docker-compose.yml up -d --build voice-agent`
2. Connect the browser microphone on `/voice`.
3. Speak clearly in English, Hindi or a simple mixed-language sentence.
4. Inspect the Recognized speech card for transcript, language, confidence and
   transcription latency.
5. Enter text, select English or Hindi, and choose Generate and play.
6. Choose Stop to interrupt generated speech.
7. Inspect worker logs for `voice.audio.subscribed`, `voice.turn.processed` and
   `voice.tts.*` events.

No transcript, audio or sample recording is written to disk by the application.

## Phase 8: local LLM conversation (LangGraph + Ollama)

Phase 8 keeps all speech processing local and adds a stateful conversation over
a locally-run LLM. No paid API, no RAG (that is Phase 9), and no persistent
memory.

The pipeline is now:

```
Customer audio -> LiveKit -> VAD/STT (Faster-Whisper)
   -> LangGraph state -- Ollama -> validated reply
   -> TTS (Piper) -> LiveKit audio -> Customer
```

### Provider modes

| Variable | Default | Use |
| --- | --- | --- |
| `OLLAMA_PROVIDER` | `mock` | `mock` (no Ollama needed) or `ollama` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama HTTP endpoint |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Small multilingual instruction model |
| `OLLAMA_TIMEOUT_SECONDS` | `30` | Per-turn model timeout |

`mock` mode is the default so the worker, tests and the UI all work without
Ollama. Set `OLLAMA_PROVIDER=ollama` once you have pulled a model. A good
starting point for 16 GB laptops is the small multilingual `qwen2.5:3b`:

```
ollama pull qwen2.5:3b
```

### Optional Docker Ollama

An `ollama` compose service is available behind the `llm` profile (off by
default so nothing is downloaded):

```
docker compose -f infra/docker/docker-compose.yml --profile llm up -d ollama
docker compose -f infra/docker/docker-compose.yml exec ollama ollama pull qwen2.5:3b
```

Then set `OLLAMA_PROVIDER=ollama` in `infra/docker/.env`. The voice-agent
reaches Ollama at `http://ollama:11434` inside the Docker network.

### Conversation behaviour

- One LangGraph session per voice room; histories are isolated between calls.
- The agent introduces itself, asks one discovery question at a time and does
  not repeat questions.
- It replies in English or Hindi, preserves the customer's language, and
  understands simple Hinglish.
- It never invents company pricing, features or policies because RAG is not
  wired up yet; for product-specific answers it offers a human representative.
- If the model is unreachable, the worker falls back to a safe apology and
  still delivers the fallback text to the frontend.

### Frontend

The `/voice` page now shows a **Conversation** card with customer transcripts
and AI replies in order, a **Language** badge, and statuses for `AI is
thinking`, `AI is speaking` and `AI replied (text only)` (text-only appears
when Piper voice models are not downloaded yet).
