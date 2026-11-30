"""Voice agent entry point.

Run the worker with:

    uv run python -m app.agent dev

The agent registers under LIVEKIT_AGENT_NAME. The API mints room tokens with an
explicit dispatch for that name when a browser creates a room.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import wave
from io import BytesIO

import numpy as np
from livekit import rtc
from livekit.agents import JobContext, WorkerOptions, cli

from app.conversation import ConversationGraph
from app.knowledge import build_knowledge_context, persist_call_transcript
from app.llm import build_llm_provider
from app.speech import (
    FasterWhisperProvider,
    PiperTTSProvider,
    is_speech_pcm,
)

logger = logging.getLogger("salespilot.voice-agent")


def _configure_logging() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


async def entrypoint(ctx: JobContext) -> None:
    """Handle one dispatched room until the participant or job disconnects."""
    logger.info(
        "voice.job.received",
        extra={"room": ctx.room.name, "job_id": getattr(ctx.job, "id", None)},
    )

    await ctx.connect()
    logger.info(
        "voice.room.connected",
        extra={"room": ctx.room.name, "local_identity": ctx.room.local_participant.identity},
    )

    audio_tracks: set[str] = set()
    stop_event = asyncio.Event()
    stt = FasterWhisperProvider(
        model_size=os.getenv("WHISPER_MODEL", "small"),
        device=os.getenv("WHISPER_DEVICE", "cpu"),
        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
        cache_dir=os.getenv("WHISPER_CACHE_DIR", "/models/whisper"),
    )
    en_model = os.getenv("PIPER_EN_MODEL", "/models/en_US-lessac-medium.onnx")
    hi_model = os.getenv("PIPER_HI_MODEL", "/models/hi_IN-priyanka-medium.onnx")
    tts = PiperTTSProvider(
        english_model=en_model,
        hindi_model=hi_model,
        speech_speed=float(os.getenv("PIPER_SPEED", "1.0")),
    )
    # Phase 8: one conversation graph per voice session (room), so histories
    # never leak across simultaneous calls and everything is cleared on exit.
    llm = build_llm_provider()
    thread_id = ctx.room.name
    # Phase 10: accumulate the customer's spoken turns so the whole transcript
    # can be persisted durably against the lead when the call ends.
    conversation_parts: list[tuple[str, str]] = []
    # Phase 9: RAG retrieval + durable memory, isolated per room, backed by
    # the API when configured (offline falls back to in-memory).
    retriever, memory_store = build_knowledge_context(customer_key=thread_id)
    conversation = ConversationGraph(
        llm,
        language="en",
        retriever=retriever,
        memory=memory_store,
    )
    track_tasks: set[asyncio.Task[None]] = set()
    tts_source: rtc.AudioSource | None = None
    tts_track: rtc.LocalAudioTrack | None = None
    tts_playing = False
    current_turn_task: asyncio.Task | None = None

    def tts_available() -> bool:
        """Piper voice files are only present once downloaded (Phase 7)."""
        return os.path.isfile(en_model) and os.path.isfile(hi_model)

    async def publish_assistant(text: str, language: str, sources: list | None = None) -> None:
        payload = {
            "type": "assistant.response",
            "text": text.strip(),
            "language": language,
            "session": thread_id,
            "sources": sources or [],
        }
        await ctx.room.local_participant.publish_data(
            json.dumps(payload),
            reliable=True,
            topic="salespilot.assistant",
        )

    async def cancel_current_turn() -> None:
        """Cancel an in-flight reply and stop any playing agent audio."""
        nonlocal current_turn_task
        task = current_turn_task
        current_turn_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("voice.turn.cancel_failed")
        await stop_tts()

    async def process_turn(text: str, detected_language: str) -> None:
        """Run the LangGraph turn, publish the reply and speak it if able."""
        await publish_status("thinking", language=detected_language)
        try:
            result = await conversation.run_turn(
                text,
                detected_language,
                thread_id=thread_id,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                "voice.llm.turn_failed",
                extra={"error": str(exc), "room": thread_id},
            )
            result = {}
        response = (result.get("response") or "").strip()
        language = result.get("language") or detected_language or "en"
        sources = result.get("sources") or []
        if not response:
            await publish_status("error", message="No reply could be generated.")
            return
        await publish_assistant(response, language, sources)
        await publish_status("speaking", language=language)
        if not tts_available():
            # Voice models are not downloaded yet: deliver the reply as text
            # on the assistant channel so the UI still shows the conversation.
            await publish_status("assistant_text_only", language=language)
            return
        await publish_tts(response, language)

    async def start_turn(text: str, detected_language: str) -> None:
        """Replace any previous reply with a new LangGraph turn."""
        nonlocal current_turn_task
        await cancel_current_turn()
        current_turn_task = asyncio.create_task(process_turn(text, detected_language))

    async def publish_status(status: str, **fields: object) -> None:
        payload = {"type": "speech.status", "status": status, **fields}
        await ctx.room.local_participant.publish_data(
            json.dumps(payload),
            reliable=True,
            topic="salespilot.status",
        )

    async def publish_transcript(
        text: str,
        language: str,
        confidence: float,
        latency_seconds: float,
    ) -> None:
        payload = {
            "type": "speech.transcript",
            "text": text,
            "language": language,
            "confidence": confidence,
            "latency_seconds": round(latency_seconds, 3),
        }
        await ctx.room.local_participant.publish_data(
            json.dumps(payload),
            reliable=True,
            topic="salespilot.transcript",
        )

    async def stop_tts() -> None:
        nonlocal tts_source, tts_track, tts_playing
        if tts_source is not None:
            tts_source.clear_queue()
        if tts_track is not None:
            try:
                await ctx.room.local_participant.unpublish_track(tts_track.sid)
            except Exception:
                pass
            tts_track = None
            tts_source = None
        tts_playing = False
        await publish_status("tts_stopped")

    async def publish_tts(text: str, language: str) -> None:
        nonlocal tts_source, tts_track, tts_playing
        if not text.strip():
            await publish_status("error", message="Text cannot be empty")
            return
        if language not in {"en", "hi"}:
            await publish_status("error", message="Choose English or Hindi")
            return
        await stop_tts()
        await publish_status("processing", stage="tts", language=language)
        try:
            wav_bytes = await asyncio.to_thread(tts.synthesize, text.strip(), language)
            with wave.open(BytesIO(wav_bytes), "rb") as wav_file:
                source_rate = wav_file.getframerate()
                channels = wav_file.getnchannels()
                samples = np.frombuffer(wav_file.readframes(wav_file.getnframes()), dtype="<i2")
            if channels == 2:
                samples = samples.reshape(-1, 2).mean(axis=1).astype(np.int16)

            output_rate = 24000
            if source_rate != output_rate:
                position = np.linspace(0, len(samples) - 1, int(len(samples) * output_rate / source_rate))
                samples = np.interp(position, np.arange(len(samples)), samples).astype(np.int16)

            tts_source = rtc.AudioSource(output_rate, 1, queue_size_ms=1000)
            tts_track = rtc.LocalAudioTrack.create_audio_track("salespilot-tts", tts_source)
            await ctx.room.local_participant.publish_track(tts_track)
            tts_playing = True
            await publish_status("tts_playing", language=language)

            frame_size = int(output_rate * 0.01)
            for offset in range(0, len(samples), frame_size):
                if not tts_playing:
                    break
                chunk = samples[offset : offset + frame_size]
                if len(chunk) < frame_size:
                    chunk = np.pad(chunk, (0, frame_size - len(chunk)))
                await tts_source.capture_frame(
                    rtc.AudioFrame(
                        chunk.tobytes(),
                        output_rate,
                        1,
                        frame_size,
                    )
                )
        except Exception as exc:
            logger.exception("voice.tts.failed", extra={"language": language})
            await publish_status("error", message=str(exc))
        finally:
            if tts_playing:
                await publish_status("tts_finished", language=language)
            tts_playing = False

    async def process_microphone_track(
        participant: rtc.RemoteParticipant,
        publication: rtc.RemoteTrackPublication,
    ) -> None:
        if publication.track is None:
            return
        stream = rtc.AudioStream.from_track(
            track=publication.track,
            sample_rate=16000,
            num_channels=1,
        )
        speech_frames: list[np.ndarray] = []
        speaking = False
        silence_seconds = 0.0
        try:
            async for event in stream:
                frame = event.frame
                pcm = np.frombuffer(frame.data, dtype="<i2")
                is_speech = is_speech_pcm(pcm)
                if is_speech:
                    silence_seconds = 0.0
                    if not speaking:
                        speaking = True
                        # Barge-in: interrupt agent audio and any in-flight reply
                        # as soon as the customer starts speaking again.
                        await cancel_current_turn()
                        await publish_status("listening", participant=participant.identity)
                    speech_frames.append(pcm.copy())
                elif speaking:
                    silence_seconds += frame.duration
                    speech_frames.append(pcm.copy())
                    if silence_seconds >= 0.7:
                        audio = np.concatenate(speech_frames).astype(np.float32) / 32768.0
                        speech_frames.clear()
                        speaking = False
                        silence_seconds = 0.0
                        if len(audio) >= int(16000 * 0.3):
                            await publish_status("processing", stage="stt")
                            result = await asyncio.to_thread(
                                stt.transcribe,
                                audio,
                                16000,
                            )
                            if result.text:
                                logger.info(
                                    "voice.turn.processed",
                                    extra={
                                        "room": ctx.room.name,
                                        "participant": participant.identity,
                                        "language": result.language,
                                        "latency_seconds": round(
                                            result.latency_seconds, 3
                                        ),
                                        "text_chars": len(result.text),
                                    },
                                )
                                await publish_transcript(
                                    result.text,
                                    result.language,
                                    result.confidence,
                                    result.latency_seconds,
                                )
                                conversation_parts.append((result.text, result.language))
                                await start_turn(result.text, result.language)
                            else:
                                await publish_status(
                                    "empty_audio",
                                    message="No clear speech was recognized",
                                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(
                "voice.microphone.processing_failed",
                extra={"participant": participant.identity},
            )
            await publish_status("error", message="Microphone audio processing failed")
        finally:
            await stream.aclose()

    def start_microphone_processing(
        participant: rtc.RemoteParticipant,
        publication: rtc.RemoteTrackPublication,
    ) -> None:
        if publication.track is None:
            return
        task = asyncio.create_task(process_microphone_track(participant, publication))
        track_tasks.add(task)
        task.add_done_callback(track_tasks.discard)

    def on_data_received(packet: rtc.DataPacket) -> None:
        if packet.topic not in {"salespilot.tts.request", "salespilot.tts.stop"}:
            return
        if packet.topic == "salespilot.tts.stop":
            asyncio.create_task(stop_tts())
            return
        try:
            request = json.loads(packet.data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            asyncio.create_task(
                publish_status("error", message="Invalid TTS request")
            )
            return
        text = str(request.get("text", "")).strip()
        language = str(request.get("language", "en")).lower()
        asyncio.create_task(publish_tts(text, language))

    def on_participant_connected(participant: rtc.RemoteParticipant) -> None:
        logger.info(
            "voice.participant.joined",
            extra={
                "room": ctx.room.name,
                "participant": participant.identity,
                "name": participant.name,
                "kind": str(participant.kind),
            },
        )

    def on_participant_disconnected(participant: rtc.RemoteParticipant) -> None:
        logger.info(
            "voice.participant.left",
            extra={"room": ctx.room.name, "participant": participant.identity},
        )

    def on_track_subscribed(
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        participant: rtc.RemoteParticipant,
    ) -> None:
        if track.kind is not rtc.TrackKind.KIND_AUDIO:
            logger.info(
                "voice.track.ignored",
                extra={
                    "room": ctx.room.name,
                    "participant": participant.identity,
                    "track": publication.sid,
                    "kind": str(track.kind),
                },
            )
            return

        audio_tracks.add(publication.sid)
        logger.info(
            "voice.audio.subscribed",
            extra={
                "room": ctx.room.name,
                "participant": participant.identity,
                "track": publication.sid,
                "muted": publication.muted,
                "audio_track_count": len(audio_tracks),
            },
        )
        start_microphone_processing(participant, publication)

    def on_track_unsubscribed(
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        participant: rtc.RemoteParticipant,
    ) -> None:
        audio_tracks.discard(publication.sid)
        logger.info(
            "voice.track.unsubscribed",
            extra={
                "room": ctx.room.name,
                "participant": participant.identity,
                "track": publication.sid,
            },
        )

    def on_disconnected(*_: object) -> None:
        logger.info("voice.room.disconnected", extra={"room": ctx.room.name})
        stop_event.set()

    ctx.room.on("participant_connected", on_participant_connected)
    ctx.room.on("participant_disconnected", on_participant_disconnected)
    ctx.room.on("track_subscribed", on_track_subscribed)
    ctx.room.on("track_unsubscribed", on_track_unsubscribed)
    ctx.room.on("disconnected", on_disconnected)
    ctx.room.on("data_received", on_data_received)

    # Existing participants may have joined before this agent connected.
    for participant in ctx.room.remote_participants.values():
        logger.info(
            "voice.participant.present",
            extra={
                "room": ctx.room.name,
                "participant": participant.identity,
                "name": participant.name,
            },
        )
        for publication in participant.track_publications.values():
            if publication.track is None:
                continue
            if publication.track.kind is rtc.TrackKind.KIND_AUDIO:
                audio_tracks.add(publication.sid)
                logger.info(
                    "voice.audio.present",
                    extra={
                        "room": ctx.room.name,
                        "participant": participant.identity,
                        "track": publication.sid,
                    },
                )
                start_microphone_processing(participant, publication)

    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, stop_event.set)
        except (NotImplementedError, ValueError):
            # Windows does not support add_signal_handler for all signals; the
            # agents CLI still handles Ctrl+C and shutdown.
            pass

    if len(ctx.room.remote_participants) == 0:
        logger.info("voice.audio.waiting", extra={"room": ctx.room.name})

    await stop_event.wait()
    for task in track_tasks:
        task.cancel()
    if track_tasks:
        await asyncio.gather(*track_tasks, return_exceptions=True)
    if current_turn_task is not None:
        current_turn_task.cancel()
        await asyncio.gather(current_turn_task, return_exceptions=True)
        current_turn_task = None
    await stop_tts()
    # Phase 10: persist the full room transcript durably against the lead
    # (best-effort; a failed write only logs a warning).
    if conversation_parts:
        joined = "\n".join(text for text, _ in conversation_parts)
        language = conversation_parts[-1][1] or "en"
        await persist_call_transcript(joined, language)
    logger.info(
        "voice.job.finished",
        extra={"room": ctx.room.name, "audio_tracks_seen": len(audio_tracks)},
    )


if __name__ == "__main__":
    _configure_logging()
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=os.getenv("LIVEKIT_AGENT_NAME", "salespilot-voice-agent"),
        )
    )
