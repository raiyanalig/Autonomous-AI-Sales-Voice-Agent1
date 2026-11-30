"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { PageHeader } from "@/components/ui/page-header";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useApiResource } from "@/hooks/use-api-resource";
import { authErrorMessage } from "@/lib/auth/messages";
import { createVoiceToken, getVoiceStatus } from "@/lib/api/voice";
import type { Participant, Room } from "livekit-client";

type Phase =
  | "idle"
  | "requesting-mic"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnecting"
  | "error";

interface ParticipantView {
  identity: string;
  name: string;
  isLocal: boolean;
  isAgent: boolean;
  audioTracks: number;
  muted: boolean;
}

interface SpeechTranscript {
  text: string;
  language: string;
  confidence: number;
  latencySeconds: number;
}

interface ConversationEntry {
  role: "customer" | "agent";
  text: string;
  language: string;
}

const PHASE_LABELS: Record<Phase, string> = {
  idle: "Not connected",
  "requesting-mic": "Requesting microphone…",
  connecting: "Connecting…",
  connected: "Connected",
  reconnecting: "Reconnecting…",
  disconnecting: "Disconnecting…",
  error: "Connection error",
};

const PHASE_TONES: Record<
  Phase,
  "neutral" | "info" | "success" | "warning" | "danger"
> = {
  idle: "neutral",
  "requesting-mic": "info",
  connecting: "info",
  connected: "success",
  reconnecting: "warning",
  disconnecting: "warning",
  error: "danger",
};

function microphoneErrorMessage(error: unknown): string {
  const name =
    typeof error === "object" && error !== null && "name" in error
      ? String((error as { name?: unknown }).name)
      : "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Microphone permission was denied. Allow it in the browser and try again.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No microphone was found. Connect one and try again.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "The microphone is busy in another application. Close it and try again.";
  }
  return "The microphone could not be started.";
}

function participantViews(room: Room): ParticipantView[] {
  const all: Participant[] = [
    room.localParticipant,
    ...room.remoteParticipants.values(),
  ];
  return all.map((participant) => {
    const publications = [...participant.trackPublications.values()];
    const audio = publications.filter(
      (publication) => publication.track && String(publication.kind) === "audio",
    );
    return {
      identity: participant.identity,
      name: participant.name || participant.identity,
      isLocal: participant === room.localParticipant,
      isAgent: participant.isAgent,
      audioTracks: audio.length,
      muted: audio.length > 0 && audio.every((publication) => publication.isMuted),
    };
  });
}

export default function VoicePage() {
  const { getAccessToken } = useAuth();
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [roomName, setRoomName] = useState<string | null>(null);
  const [micEnabled, setMicEnabled] = useState(false);
  const [participants, setParticipants] = useState<ParticipantView[]>([]);
  const [transcripts, setTranscripts] = useState<SpeechTranscript[]>([]);
  const [conversation, setConversation] = useState<ConversationEntry[]>([]);
  const [currentLanguage, setCurrentLanguage] = useState("auto");
  const [ttsText, setTtsText] = useState("");
  const [ttsLanguage, setTtsLanguage] = useState<"en" | "hi">("en");
  const [speechStatus, setSpeechStatus] = useState("Waiting");
  const roomRef = useRef<Room | null>(null);

  const statusLoader = useCallback(
    async (token: string) => (await getVoiceStatus(token)).data,
    [],
  );
  const {
    data: serverStatus,
    loading: statusLoading,
    error: statusError,
    reload: reloadStatus,
  } = useApiResource(statusLoader);

  const refreshParticipants = useCallback((room: Room) => {
    setParticipants(participantViews(room));
  }, []);

  const cleanupRoom = useCallback(async (room: Room) => {
    for (const publication of room.localParticipant.trackPublications.values()) {
      publication.track?.stop();
      publication.track?.detach();
    }
    room.removeAllListeners();
    await room.disconnect();
  }, []);

  useEffect(() => {
    return () => {
      const room = roomRef.current;
      roomRef.current = null;
      if (room) {
        for (const publication of room.localParticipant.trackPublications.values()) {
          publication.track?.stop();
          publication.track?.detach();
        }
        room.removeAllListeners();
        void room.disconnect();
      }
    };
  }, []);

  async function connect() {
    const accessToken = getAccessToken();
    if (!accessToken) {
      setError("Your session has expired. Please sign in again.");
      return;
    }
    setError(null);
    setPhase("requesting-mic");

    if (!navigator.mediaDevices?.getUserMedia) {
      setPhase("error");
      setError("This browser does not support microphone capture.");
      return;
    }

    try {
      // Ask for permission before creating a room, so the agent is not
      // dispatched to a session without any audio.
      const permissionStream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });
      permissionStream.getTracks().forEach((track) => track.stop());
    } catch (caught) {
      setPhase("error");
      setError(microphoneErrorMessage(caught));
      return;
    }

    setPhase("connecting");
    try {
      const { data } = await createVoiceToken(accessToken);
      const { Room: LiveKitRoom, RoomEvent } = await import("livekit-client");

      const room = new LiveKitRoom({
        adaptiveStream: false,
        dynacast: false,
        audioCaptureDefaults: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      roomRef.current = room;

      room
        .on(RoomEvent.Connected, () => {
          setPhase("connected");
          refreshParticipants(room);
        })
        .on(RoomEvent.Disconnected, () => {
          roomRef.current = null;
          setParticipants([]);
          setRoomName(null);
          setMicEnabled(false);
          setPhase("idle");
        })
        .on(RoomEvent.Reconnecting, () => setPhase("reconnecting"))
        .on(RoomEvent.Reconnected, () => {
          setPhase("connected");
          refreshParticipants(room);
        })
        .on(RoomEvent.ParticipantConnected, () => refreshParticipants(room))
        .on(RoomEvent.ParticipantDisconnected, () => refreshParticipants(room))
        .on(RoomEvent.TrackSubscribed, () => refreshParticipants(room))
        .on(RoomEvent.TrackUnsubscribed, () => refreshParticipants(room))
        .on(RoomEvent.TrackMuted, () => refreshParticipants(room))
        .on(RoomEvent.TrackUnmuted, () => refreshParticipants(room))
        .on(RoomEvent.LocalTrackPublished, () => refreshParticipants(room))
        .on(RoomEvent.LocalTrackUnpublished, () => refreshParticipants(room))
        .on(RoomEvent.DataReceived, (payload, _participant, _kind, topic) => {
          try {
            const message = JSON.parse(new TextDecoder().decode(payload)) as {
              type?: string;
              text?: string;
              language?: string;
              confidence?: number;
              latency_seconds?: number;
              status?: string;
              message?: string;
            };
            if (topic === "salespilot.transcript" && message.text) {
              setTranscripts((current) => [
                ...current.slice(-19),
                {
                  text: message.text ?? "",
                  language: message.language ?? "unknown",
                  confidence: message.confidence ?? 0,
                  latencySeconds: message.latency_seconds ?? 0,
                },
              ]);
              setSpeechStatus("Transcript ready");
              setConversation((current) => [
                ...current.slice(-49),
                {
                  role: "customer",
                  text: message.text ?? "",
                  language: message.language ?? "unknown",
                },
              ]);
              if (message.language) setCurrentLanguage(message.language);
            }
            if (topic === "salespilot.assistant" && message.text) {
              setConversation((current) => [
                ...current.slice(-49),
                {
                  role: "agent",
                  text: message.text ?? "",
                  language: message.language ?? "unknown",
                },
              ]);
              setSpeechStatus("AI replied");
              if (message.language) setCurrentLanguage(message.language);
            }
            if (topic === "salespilot.status") {
              if (message.status === "error" && message.message) {
                setError(message.message);
                setSpeechStatus("Processing error");
              } else if (message.status === "listening") {
                setSpeechStatus("Listening");
              } else if (message.status === "processing") {
                setSpeechStatus("Processing speech");
              } else if (message.status === "empty_audio") {
                setSpeechStatus("No clear speech");
                setError(message.message ?? "No clear speech was recognized.");
              } else if (message.status === "tts_playing") {
                setSpeechStatus("Playing generated speech");
              } else if (message.status === "tts_finished") {
                setSpeechStatus("Speech playback finished");
              } else if (message.status === "tts_stopped") {
                setSpeechStatus("Generated speech stopped");
              } else if (message.status === "thinking") {
                setSpeechStatus("AI is thinking");
              } else if (message.status === "speaking") {
                setSpeechStatus("AI is speaking");
              } else if (message.status === "assistant_text_only") {
                setSpeechStatus("AI replied (text only)");
              }
            }
          } catch {
            setError("The local speech worker sent an invalid status message.");
          }
        })
        .on(RoomEvent.MediaDevicesError, (caught) => {
          setError(microphoneErrorMessage(caught));
        });

      setRoomName(data.room_name);
      await room.connect(data.url, data.token);
      refreshParticipants(room);

      try {
        await room.localParticipant.setMicrophoneEnabled(true);
        setMicEnabled(true);
      } catch (caught) {
        setError(microphoneErrorMessage(caught));
      }
      refreshParticipants(room);
    } catch (caught) {
      const room = roomRef.current;
      roomRef.current = null;
      if (room) {
        await cleanupRoom(room);
      }
      setParticipants([]);
      setRoomName(null);
      setMicEnabled(false);
      setPhase("error");
      setError(authErrorMessage(caught));
    }
  }

  async function disconnect() {
    const room = roomRef.current;
    if (!room) {
      return;
    }
    setPhase("disconnecting");
    setError(null);
    roomRef.current = null;
    await cleanupRoom(room);
    setParticipants([]);
    setRoomName(null);
    setMicEnabled(false);
    setPhase("idle");
  }

  async function toggleMicrophone() {
    const room = roomRef.current;
    if (!room || phase !== "connected") {
      return;
    }
    try {
      const next = !micEnabled;
      await room.localParticipant.setMicrophoneEnabled(next);
      setMicEnabled(next);
      setError(null);
      refreshParticipants(room);
    } catch (caught) {
      setError(microphoneErrorMessage(caught));
    }
  }

  async function synthesizeSpeech() {
    const room = roomRef.current;
    if (!room || !ttsText.trim()) {
      setError("Enter text to generate speech.");
      return;
    }
    setError(null);
    setSpeechStatus("Processing");
    await room.localParticipant.publishData(
      new TextEncoder().encode(
        JSON.stringify({ text: ttsText.trim(), language: ttsLanguage }),
      ),
      { reliable: true, topic: "salespilot.tts.request" },
    );
  }

  async function stopSpeech() {
    const room = roomRef.current;
    if (!room) {
      return;
    }
    await room.localParticipant.publishData(
      new TextEncoder().encode(JSON.stringify({ stop: true })),
      { reliable: true, topic: "salespilot.tts.stop" },
    );
  }

  const connecting =
    phase === "connecting" ||
    phase === "requesting-mic" ||
    phase === "disconnecting";
  const configured = serverStatus?.configured ?? true;
  const agentPresent = participants.some((participant) => participant.isAgent);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Voice test"
        description="Connect this browser to a real self-hosted LiveKit room, publish microphone audio and confirm that the Python agent joins and subscribes to your audio. No audio is recorded, stored or sent to an AI provider."
        actions={<Badge tone="brand">Local LiveKit</Badge>}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>LiveKit server</CardTitle>
              <CardDescription>
                Reported by the API. Secrets never reach the browser.
              </CardDescription>
            </div>
            <Button variant="secondary" size="sm" onClick={() => void reloadStatus()}>
              Refresh
            </Button>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {statusLoading && !serverStatus ? (
              <p className="text-ink-muted">Checking the voice server…</p>
            ) : null}
            {statusError ? <ErrorDisplay message={statusError} /> : null}
            {serverStatus ? (
              <>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-subtle">Configuration</span>
                  <StatusIndicator
                    tone={serverStatus.configured ? "success" : "danger"}
                  >
                    {serverStatus.configured ? "Configured" : "Missing keys"}
                  </StatusIndicator>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-subtle">Server reachable</span>
                  <StatusIndicator
                    tone={serverStatus.reachable ? "success" : "warning"}
                  >
                    {serverStatus.reachable ? "Yes" : "Not yet"}
                  </StatusIndicator>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-subtle">WebSocket URL</span>
                  <code className="text-xs text-ink">{serverStatus.url}</code>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-subtle">Agent dispatch name</span>
                  <code className="text-xs text-ink">{serverStatus.agent_name}</code>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-subtle">Active rooms</span>
                  <span className="text-ink">
                    {serverStatus.active_rooms ?? "—"}
                  </span>
                </div>
                {!serverStatus.reachable ? (
                  <p className="rounded-control border border-warning-soft bg-warning-soft px-3 py-2 text-xs text-warning">
                    Start the LiveKit service and the voice agent before
                    connecting. See docs/development/voice-setup.md.
                  </p>
                ) : null}
              </>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Browser room</CardTitle>
              <CardDescription>
                One participant token, one random room, audio publishing only.
              </CardDescription>
            </div>
            <Badge tone={PHASE_TONES[phase]}>{PHASE_LABELS[phase]}</Badge>
          </CardHeader>
          <CardContent className="space-y-4">
            {error ? <ErrorDisplay message={error} /> : null}

            <div className="space-y-2 text-sm">
              <div className="flex items-center justify-between gap-3">
                <span className="text-ink-subtle">Room</span>
                <code className="text-xs text-ink">
                  {roomName ?? "Created when you connect"}
                </code>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-ink-subtle">Microphone</span>
                <Badge tone={micEnabled ? "success" : "neutral"}>
                  {micEnabled ? "Live" : "Muted / off"}
                </Badge>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-ink-subtle">Agent in room</span>
                <Badge tone={agentPresent ? "success" : "neutral"}>
                  {agentPresent ? "Joined" : "Not yet"}
                </Badge>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {phase === "idle" || phase === "error" ? (
                <Button
                  onClick={() => void connect()}
                  disabled={connecting || !configured}
                >
                  Connect microphone
                </Button>
              ) : null}
              {phase === "connected" || phase === "reconnecting" ? (
                <>
                  <Button
                    variant="secondary"
                    onClick={() => void toggleMicrophone()}
                  >
                    {micEnabled ? "Mute microphone" : "Unmute microphone"}
                  </Button>
                  <Button
                    variant="ghost"
                    onClick={() => void disconnect()}
                  >
                    Disconnect
                  </Button>
                </>
              ) : null}
              {connecting ? (
                <Button disabled>
                  {phase === "disconnecting" ? "Disconnecting…" : "Connecting…"}
                </Button>
              ) : null}
            </div>

            <p className="text-xs leading-relaxed text-ink-subtle">
              Audio stays peer-to-peer with the local LiveKit server. Closing
              this page disconnects and stops the microphone track.
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Recognized speech</CardTitle>
              <CardDescription>
                Local faster-whisper transcription and detected language.
              </CardDescription>
            </div>
            <Badge tone="info">{speechStatus}</Badge>
          </CardHeader>
          <CardContent>
            {transcripts.length === 0 ? (
              <p className="text-sm text-ink-muted">
                Speak after connecting. Final English, Hindi or mixed-language turns will appear here.
              </p>
            ) : (
              <ol className="space-y-3">
                {transcripts.map((item, index) => (
                  <li key={`${item.text}-${index}`} className="rounded-control border border-line p-3">
                    <p className="text-sm text-ink">{item.text}</p>
                    <p className="mt-1 text-xs text-ink-subtle">
                      {item.language === "hi" ? "Hindi" : item.language === "en" ? "English" : "Unknown"}
                      {" · "}confidence {(item.confidence * 100).toFixed(0)}%
                      {" · "}{item.latencySeconds.toFixed(2)} s
                    </p>
                  </li>
                ))}
              </ol>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Local text to speech</CardTitle>
              <CardDescription>
                Generate and publish audio with the local Piper voice worker.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="block text-sm text-ink-subtle" htmlFor="tts-text">
              Text
            </label>
            <textarea
              id="tts-text"
              value={ttsText}
              onChange={(event) => setTtsText(event.target.value)}
              rows={4}
              className="w-full rounded-control border border-line bg-surface px-3 py-2 text-sm text-ink"
              placeholder="Type English or Hindi text"
            />
            <div className="flex flex-wrap items-center gap-2">
              <label className="text-sm text-ink-subtle" htmlFor="tts-language">
                Voice
              </label>
              <select
                id="tts-language"
                value={ttsLanguage}
                onChange={(event) =>
                  setTtsLanguage(event.target.value === "hi" ? "hi" : "en")
                }
                className="rounded-control border border-line bg-surface px-3 py-2 text-sm text-ink"
              >
                <option value="en">English</option>
                <option value="hi">Hindi</option>
              </select>
              <Button
                size="sm"
                onClick={() => void synthesizeSpeech()}
                disabled={phase !== "connected" || !ttsText.trim()}
              >
                Generate and play
              </Button>
              <Button variant="secondary" size="sm" onClick={() => void stopSpeech()} disabled={phase !== "connected"}>
                Stop
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Conversation</CardTitle>
            <CardDescription>
              Customer transcript and AI responses, delivered over the LiveKit
              data channel by the local LangGraph + Ollama worker.
            </CardDescription>
          </div>
          <Badge tone="info">
            Language:{" "}
            {currentLanguage === "hi"
              ? "Hindi"
              : currentLanguage === "en"
                ? "English"
                : "Auto / not set"}
          </Badge>
        </CardHeader>
        <CardContent>
          {conversation.length === 0 ? (
            <p className="text-sm text-ink-muted">
              Speak after connecting. Customer speech and AI replies will appear
              here in conversation order.
            </p>
          ) : (
            <ol className="space-y-3">
              {conversation.map((entry, index) => (
                <li
                  key={`${entry.role}-${index}-${entry.text}`}
                  className="rounded-control border border-line p-3"
                >
                  <div className="mb-1 flex items-center gap-2 text-xs">
                    <Badge tone={entry.role === "agent" ? "brand" : "info"}>
                      {entry.role === "agent" ? "AI" : "Customer"}
                    </Badge>
                    <span className="text-ink-subtle">
                      {entry.language === "hi"
                        ? "Hindi"
                        : entry.language === "en"
                          ? "English"
                          : entry.language}
                    </span>
                  </div>
                  <p className="text-sm text-ink">{entry.text}</p>
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Participants</CardTitle>
            <CardDescription>
              Local browser and remote participants, including the dispatched
              voice agent.
            </CardDescription>
          </div>
          <Badge tone="neutral">{participants.length} in room</Badge>
        </CardHeader>
        <CardContent>
          {participants.length === 0 ? (
            <p className="text-sm text-ink-muted">
              Connect with microphone access to see participants here.
            </p>
          ) : (
            <ul className="divide-y divide-line">
              {participants.map((participant) => (
                <li
                  key={participant.identity}
                  className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
                >
                  <div className="min-w-0">
                    <p className="truncate font-medium text-ink">
                      {participant.name}
                    </p>
                    <p className="truncate text-xs text-ink-subtle">
                      {participant.identity}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {participant.isLocal ? <Badge tone="info">You</Badge> : null}
                    {participant.isAgent ? (
                      <Badge tone="brand">AI agent</Badge>
                    ) : null}
                    <Badge tone={participant.audioTracks > 0 ? "success" : "neutral"}>
                      {participant.audioTracks > 0
                        ? `${participant.audioTracks} audio track${participant.audioTracks === 1 ? "" : "s"}`
                        : "No audio"}
                    </Badge>
                    {participant.audioTracks > 0 ? (
                      <Badge tone={participant.muted ? "warning" : "success"}>
                        {participant.muted ? "Muted" : "Mic live"}
                      </Badge>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Expected test flow</CardTitle>
        </CardHeader>
        <CardContent>
          <ol className="list-decimal space-y-1 pl-5 text-sm text-ink-muted">
            <li>Start LiveKit, the API and the voice agent.</li>
            <li>Click “Connect microphone” and allow browser access.</li>
            <li>
              Confirm the agent appears within a few seconds and its log shows
              <code className="mx-1 text-xs text-ink">voice.audio.subscribed</code>.
            </li>
            <li>Mute and unmute, then disconnect and reconnect.</li>
          </ol>
        </CardContent>
      </Card>
    </div>
  );
}
