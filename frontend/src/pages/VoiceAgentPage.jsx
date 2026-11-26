import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  Bot,
  CheckCircle2,
  FileAudio,
  Globe,
  Loader2,
  Mic,
  MicOff,
  PhoneOff,
  Play,
  RotateCcw,
  Sparkles,
  Square,
  User,
  UserCheck,
  UserPlus,
  Volume2,
  Wrench,
} from 'lucide-react';
import {
  completeConversation,
  createCustomer,
  getVoiceCapabilities,
  listCustomers,
  sendAgentChat,
  synthesizeSpeech,
  transcribeAudio,
} from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

const LANGUAGE_CHOICES = [
  { code: 'auto', label: 'Auto-Detect (EN / HI / PA)' },
  { code: 'en', label: 'English (en)' },
  { code: 'hi', label: 'Hindi — हिन्दी (hi)' },
  { code: 'pa', label: 'Punjabi — ਪੰਜਾਬੀ (pa)' },
];

function getSupportedRecorderMimeType() {
  if (typeof MediaRecorder === 'undefined') return '';
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/mp4',
  ];
  for (const mime of candidates) {
    if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(mime)) {
      return mime;
    }
  }
  return '';
}

function makeTurnId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `turn-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function describeMicError(err) {
  const name = err?.name || '';
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return 'Microphone permission was denied. Allow microphone access in browser site settings and try again.';
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return 'No microphone device was detected. Connect a microphone or upload an audio file to test.';
  }
  if (name === 'NotReadableError') {
    return 'Microphone is currently in use by another application.';
  }
  return err?.message || 'Unable to access the browser microphone.';
}

export function VoiceAgentPage() {
  const [capabilities, setCapabilities] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState('');
  const [showNewCustomer, setShowNewCustomer] = useState(false);
  const [newCustomer, setNewCustomer] = useState({ full_name: '', email: '', company_name: '' });
  const [creatingCustomer, setCreatingCustomer] = useState(false);

  const [language, setLanguage] = useState('auto');
  const [sessionActive, setSessionActive] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [callSummary, setCallSummary] = useState(null);

  const [micPermission, setMicPermission] = useState('prompt'); // prompt | granted | denied | unsupported
  const [stage, setStage] = useState('idle'); // idle | recording | transcribing | thinking | synthesizing | playing | stopping
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [audioLevel, setAudioLevel] = useState(0);
  const [liveTranscript, setLiveTranscript] = useState('');

  const [messages, setMessages] = useState([]);
  const [stageError, setStageError] = useState(null); // { stage: 'mic'|'stt'|'llm'|'tts'|'summary', message, payload }
  const [isEnding, setIsEnding] = useState(false);

  const streamRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const levelRafRef = useRef(null);
  const timerRef = useRef(null);
  const audioUrlsRef = useRef([]);
  const activeAudioRef = useRef(null);
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);

  const loadInitialData = useCallback(async () => {
    try {
      const [caps, custData] = await Promise.all([getVoiceCapabilities(), listCustomers()]);
      setCapabilities(caps);
      const list = custData.customers || [];
      setCustomers(list);
      if (list.length > 0 && !selectedCustomerId) {
        setSelectedCustomerId(list[0].id);
      }
    } catch {
      // Handled gracefully if backend is momentarily offline
    }
  }, [selectedCustomerId]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, stage, callSummary]);

  const stopMeteringAndTimer = useCallback(() => {
    if (levelRafRef.current) {
      cancelAnimationFrame(levelRafRef.current);
      levelRafRef.current = null;
    }
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setAudioLevel(0);
  }, []);

  const releaseMicResources = useCallback(() => {
    stopMeteringAndTimer();
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      try {
        recorderRef.current.stop();
      } catch {
        // Ignore stop errors on cleanup
      }
    }
    recorderRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
      analyserRef.current = null;
    }
  }, [stopMeteringAndTimer]);

  useEffect(() => {
    return () => {
      releaseMicResources();
      if (activeAudioRef.current) {
        activeAudioRef.current.pause();
      }
      audioUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [releaseMicResources]);

  function registerAudioBlob(blob) {
    const url = URL.createObjectURL(blob);
    audioUrlsRef.current.push(url);
    return url;
  }

  async function playAudioUrl(url) {
    try {
      if (activeAudioRef.current) {
        activeAudioRef.current.pause();
      }
      const audio = new Audio(url);
      activeAudioRef.current = audio;
      setStage('playing');
      audio.onended = () => setStage('idle');
      audio.onerror = () => setStage('idle');
      await audio.play();
    } catch {
      // Browser autoplay restriction; user can click the message Play button
      setStage('idle');
    }
  }

  async function requestMicrophoneStream() {
    if (!navigator?.mediaDevices?.getUserMedia) {
      setMicPermission('unsupported');
      throw new Error('This browser does not support microphone capture (navigator.mediaDevices.getUserMedia).');
    }
    if (streamRef.current && streamRef.current.active) {
      return streamRef.current;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      setMicPermission('granted');
      return stream;
    } catch (err) {
      setMicPermission('denied');
      throw new Error(describeMicError(err));
    }
  }

  async function handleStartConversation() {
    setStageError(null);
    setCallSummary(null);
    setMessages([]);
    setConversationId(null);
    setLiveTranscript('');

    try {
      await requestMicrophoneStream();
      setSessionActive(true);
    } catch (err) {
      setStageError({
        stage: 'mic',
        message: err.message,
        payload: null,
      });
    }
  }

  function startAudioLevelMeter(stream) {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!audioCtxRef.current || audioCtxRef.current.state === 'closed') {
        audioCtxRef.current = new AudioCtx();
      }
      const source = audioCtxRef.current.createMediaStreamSource(stream);
      const analyser = audioCtxRef.current.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyserRef.current = analyser;
      const dataArray = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteTimeDomainData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i += 1) {
          const val = (dataArray[i] - 128) / 128;
          sum += val * val;
        }
        const rms = Math.sqrt(sum / dataArray.length);
        setAudioLevel(Math.min(100, Math.round(rms * 320)));
        levelRafRef.current = requestAnimationFrame(tick);
      };
      levelRafRef.current = requestAnimationFrame(tick);
    } catch {
      // Optional visual meter; ignore if unavailable
    }
  }

  async function handleStartRecording() {
    if (stage !== 'idle') return;
    setStageError(null);
    setLiveTranscript('');

    try {
      const stream = await requestMicrophoneStream();
      setSessionActive(true);

      const mimeType = getSupportedRecorderMimeType();
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        stopMeteringAndTimer();
        const actualMime = recorder.mimeType || mimeType || 'audio/webm';
        const ext = actualMime.includes('wav')
          ? 'wav'
          : actualMime.includes('ogg')
          ? 'ogg'
          : actualMime.includes('mp4')
          ? 'mp4'
          : 'webm';
        const blob = new Blob(chunksRef.current, { type: actualMime });
        if (blob.size > 0) {
          await runPipelineFromAudio({ audioBlob: blob, filename: `recording.${ext}` });
        } else {
          setStage('idle');
          setStageError({
            stage: 'stt',
            message: 'Recorded audio was empty. Please speak into the microphone and try again.',
            payload: null,
          });
        }
      };

      recorder.start(250);
      recorderRef.current = recorder;
      setRecordingSeconds(0);
      setStage('recording');
      startAudioLevelMeter(stream);
      timerRef.current = setInterval(() => {
        setRecordingSeconds((s) => s + 1);
      }, 1000);
    } catch (err) {
      setStage('idle');
      setStageError({
        stage: 'mic',
        message: err.message,
        payload: null,
      });
    }
  }

  function handleStopRecordingAndSend() {
    if (recorderRef.current && recorderRef.current.state === 'recording') {
      recorderRef.current.stop();
    }
  }

  async function runPipelineFromAudio({ audioBlob, filename }) {
    setStageError(null);
    setStage('transcribing');

    let sttRes;
    try {
      sttRes = await transcribeAudio({
        audioBlob,
        filename,
        language,
      });
    } catch (err) {
      setStage('idle');
      setStageError({
        stage: 'stt',
        message: `STT error: ${err.message}`,
        payload: { audioBlob, filename },
      });
      return;
    }

    const turnId = makeTurnId();
    const resolvedLang = language === 'auto' ? sttRes.detected_language : language;
    setLiveTranscript(sttRes.text);

    setMessages((prev) => [
      ...prev,
      {
        id: `user-${turnId}`,
        role: 'user',
        content: sttRes.text,
        language: sttRes.detected_language,
        languageName: sttRes.language_name,
        sttProvider: sttRes.provider,
        isMock: sttRes.is_mock,
      },
    ]);

    await runAgentAndSynthesis({
      transcript: sttRes.text,
      turnLanguage: resolvedLang,
      turnId,
    });
  }

  async function runAgentAndSynthesis({ transcript, turnLanguage, turnId }) {
    setStageError(null);
    setStage('thinking');

    let agentRes;
    try {
      agentRes = await sendAgentChat({
        conversationId,
        customerId: conversationId ? null : selectedCustomerId || null,
        message: transcript,
        language: turnLanguage,
        turnId,
        channel: 'VOICE',
      });
      setConversationId(agentRes.conversation_id);
      if (!selectedCustomerId && agentRes.customer_id) {
        setSelectedCustomerId(agentRes.customer_id);
      }
    } catch (err) {
      const serverConvId = err?.details?.details?.conversation_id;
      if (serverConvId && !conversationId) {
        setConversationId(serverConvId);
      }
      setStage('idle');
      setStageError({
        stage: 'llm',
        message: `AI Agent error: ${err.message}`,
        payload: { transcript, turnLanguage, turnId },
      });
      return;
    }

    const assistantMsgId = `assistant-${turnId}`;
    setMessages((prev) => [
      ...prev,
      {
        id: assistantMsgId,
        role: 'assistant',
        content: agentRes.response,
        language: agentRes.language,
        languageName: agentRes.language_name,
        provider: agentRes.provider,
        model: agentRes.model,
        sources: agentRes.sources || [],
        executedTools: agentRes.executed_tools || [],
        leadQualification: agentRes.lead_qualification,
        sentimentAnalysis: agentRes.sentiment_analysis,
        escalatedToHuman: Boolean(agentRes.escalated_to_human),
        memoryUsed: Boolean(agentRes.memory_used),
        audioUrl: null,
        ttsCache: null,
        isMock: Boolean(agentRes.is_mock),
      },
    ]);

    await runSynthesisForMessage({
      messageId: assistantMsgId,
      text: agentRes.response,
      synthLang: agentRes.language || turnLanguage || 'en',
    });
  }

  async function runSynthesisForMessage({ messageId, text, synthLang }) {
    setStage('synthesizing');
    try {
      const synth = await synthesizeSpeech({ text, language: synthLang });
      const url = registerAudioBlob(synth.blob);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? {
                ...m,
                audioUrl: url,
                ttsProvider: synth.ttsProvider,
                ttsCache: synth.ttsCache,
                ttsMock: synth.isMock,
              }
            : m
        )
      );
      await playAudioUrl(url);
    } catch (err) {
      setStage('idle');
      setStageError({
        stage: 'tts',
        message: `TTS playback unavailable (${err.message}). Your conversation and CRM updates were saved cleanly.`,
        payload: { messageId, text, synthLang },
      });
    }
  }

  async function handleStopConversation() {
    if (isEnding) return;
    setIsEnding(true);
    setStageError(null);
    if (activeAudioRef.current) {
      activeAudioRef.current.pause();
    }
    releaseMicResources();
    setStage('stopping');

    if (conversationId) {
      try {
        const summary = await completeConversation(conversationId);
        setCallSummary(summary);
      } catch (err) {
        setStageError({
          stage: 'summary',
          message: `Conversation stopped, but summary generation failed: ${err.message}`,
          payload: null,
        });
      }
    }

    setSessionActive(false);
    setStage('idle');
    setIsEnding(false);
  }

  async function handleRetryStage() {
    if (!stageError) return;
    const { stage: errStage, payload } = stageError;
    if (errStage === 'mic') {
      await handleStartConversation();
    } else if (errStage === 'stt' && payload) {
      await runPipelineFromAudio(payload);
    } else if (errStage === 'llm' && payload) {
      await runAgentAndSynthesis(payload);
    } else if (errStage === 'tts' && payload) {
      setStageError(null);
      await runSynthesisForMessage(payload);
    }
  }

  async function handleAudioFileUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setSessionActive(true);
    setCallSummary(null);
    await runPipelineFromAudio({ audioBlob: file, filename: file.name });
  }

  async function handleCreateCustomer(event) {
    event.preventDefault();
    if (!newCustomer.full_name.trim() || !newCustomer.email.trim()) return;
    setCreatingCustomer(true);
    try {
      const created = await createCustomer({
        full_name: newCustomer.full_name.trim(),
        email: newCustomer.email.trim(),
        company_name: newCustomer.company_name.trim() || null,
      });
      setCustomers((prev) => [created, ...prev]);
      setSelectedCustomerId(created.id);
      setNewCustomer({ full_name: '', email: '', company_name: '' });
      setShowNewCustomer(false);
    } catch (err) {
      setStageError({
        stage: 'mic',
        message: err.message || 'Could not create customer.',
        payload: null,
      });
    } finally {
      setCreatingCustomer(false);
    }
  }

  const isBusy = ['transcribing', 'thinking', 'synthesizing', 'stopping'].includes(stage);

  return (
    <div className="space-y-6">
      {/* Top Control & Capabilities Card */}
      <Card>
        <CardHeader
          title="AI Voice Sales Agent"
          description="Turn-based multilingual voice pipeline: Mic STT -> RAG & Memory -> Tool-Calling CRM Agent -> ElevenLabs TTS."
          action={
            <div className="flex flex-wrap items-center gap-2">
              {capabilities ? (
                <>
                  <StatusBadge
                    variant={capabilities.stt_configured ? 'success' : 'warning'}
                    label={`STT: ${capabilities.stt_provider}${capabilities.stt_configured ? '' : ' (key missing)'}`}
                  />
                  <StatusBadge
                    variant={capabilities.tts_configured ? 'success' : 'warning'}
                    label={`TTS: ${capabilities.tts_provider}${capabilities.tts_configured ? '' : ' (key missing)'}`}
                  />
                </>
              ) : null}
              <StatusBadge
                variant={
                  micPermission === 'granted'
                    ? 'success'
                    : micPermission === 'denied'
                    ? 'danger'
                    : 'neutral'
                }
                label={`Mic: ${micPermission}`}
              />
            </div>
          }
        />
        <CardContent className="space-y-4">
          {/* Customer & Language Row */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600">
                Customer Profile (CRM Context &amp; Memory)
              </label>
              <div className="mt-1.5 flex items-center gap-2">
                <select
                  value={selectedCustomerId}
                  onChange={(e) => setSelectedCustomerId(e.target.value)}
                  disabled={Boolean(conversationId) || isBusy}
                  className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none disabled:bg-slate-100"
                >
                  <option value="">Auto-create/use Demo Prospect</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} {c.company_name ? `(${c.company_name})` : ''}
                    </option>
                  ))}
                </select>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowNewCustomer((v) => !v)}
                  disabled={Boolean(conversationId) || isBusy}
                  title="Add customer"
                >
                  <UserPlus className="h-4 w-4" />
                </Button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600">
                Spoken Language (Switch Anytime)
              </label>
              <div className="mt-1.5 flex items-center gap-2">
                <Globe className="h-4 w-4 shrink-0 text-slate-400" />
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  disabled={stage === 'recording' || isBusy}
                  className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none"
                >
                  {LANGUAGE_CHOICES.map((opt) => (
                    <option key={opt.code} value={opt.code}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          {showNewCustomer ? (
            <form
              onSubmit={handleCreateCustomer}
              className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:grid-cols-4"
            >
              <input
                type="text"
                required
                placeholder="Full name"
                value={newCustomer.full_name}
                onChange={(e) => setNewCustomer((p) => ({ ...p, full_name: e.target.value }))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
              />
              <input
                type="email"
                required
                placeholder="Email"
                value={newCustomer.email}
                onChange={(e) => setNewCustomer((p) => ({ ...p, email: e.target.value }))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
              />
              <input
                type="text"
                placeholder="Company (optional)"
                value={newCustomer.company_name}
                onChange={(e) => setNewCustomer((p) => ({ ...p, company_name: e.target.value }))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
              />
              <Button type="submit" size="sm" disabled={creatingCustomer}>
                {creatingCustomer ? 'Saving...' : 'Create Customer'}
              </Button>
            </form>
          ) : null}

          {/* Voice Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/80 p-4">
            <div className="flex flex-wrap items-center gap-3">
              {!sessionActive ? (
                <Button onClick={handleStartConversation} disabled={isBusy}>
                  <Mic className="h-4 w-4" />
                  Start Conversation
                </Button>
              ) : stage === 'recording' ? (
                <Button variant="danger" onClick={handleStopRecordingAndSend}>
                  <Square className="h-4 w-4" />
                  Stop &amp; Send ({recordingSeconds}s)
                </Button>
              ) : (
                <Button onClick={handleStartRecording} disabled={isBusy}>
                  <Mic className="h-4 w-4" />
                  Speak Turn
                </Button>
              )}

              <input
                ref={fileInputRef}
                type="file"
                accept=".webm,.wav,.mp3,.ogg,.mp4,.m4a,.flac,audio/*"
                onChange={handleAudioFileUpload}
                className="hidden"
              />
              <Button
                variant="secondary"
                size="sm"
                onClick={() => fileInputRef.current?.click()}
                disabled={stage === 'recording' || isBusy}
                title="Upload pre-recorded speech audio"
              >
                <FileAudio className="h-4 w-4" />
                Upload Audio
              </Button>

              {(sessionActive || conversationId) ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleStopConversation}
                  disabled={stage === 'recording' || isBusy}
                >
                  <PhoneOff className="h-4 w-4 text-rose-600" />
                  Stop Conversation
                </Button>
              ) : null}
            </div>

            {/* Live Stage / Activity Meter */}
            <div className="flex items-center gap-3">
              {stage === 'recording' ? (
                <div className="flex items-center gap-2.5">
                  <span className="flex h-2.5 w-2.5 animate-ping rounded-full bg-rose-500" />
                  <span className="text-xs font-medium text-rose-700">Listening...</span>
                  <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-200">
                    <div
                      className="h-full bg-rose-500 transition-all duration-75"
                      style={{ width: `${Math.max(8, audioLevel)}%` }}
                    />
                  </div>
                </div>
              ) : isBusy ? (
                <div className="flex items-center gap-2 text-xs font-medium text-indigo-700">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>
                    {stage === 'transcribing' && 'Transcribing speech (STT)...'}
                    {stage === 'thinking' && 'AI Agent thinking & updating CRM...'}
                    {stage === 'synthesizing' && 'Synthesizing voice reply (TTS)...'}
                    {stage === 'stopping' && 'Ending call & generating summary...'}
                  </span>
                </div>
              ) : stage === 'playing' ? (
                <div className="flex items-center gap-2 text-xs font-medium text-emerald-700">
                  <Volume2 className="h-4 w-4 animate-pulse" />
                  <span>Playing AI voice response...</span>
                </div>
              ) : (
                <span className="text-xs text-slate-500">
                  {conversationId
                    ? `Active Session: ${conversationId.slice(0, 8)}...`
                    : 'Ready for voice session'}
                </span>
              )}
            </div>
          </div>

          {liveTranscript ? (
            <div className="rounded-lg border border-indigo-100 bg-indigo-50/60 px-3.5 py-2 text-xs text-indigo-900">
              <span className="font-semibold">Latest Speech Transcription:</span> {liveTranscript}
            </div>
          ) : null}

          {stageError ? (
            <div className="flex flex-col justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2 text-xs text-rose-800">
                {stageError.stage === 'mic' ? (
                  <MicOff className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                ) : (
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                )}
                <span>{stageError.message}</span>
              </div>
              {stageError.stage !== 'summary' ? (
                <Button variant="secondary" size="sm" onClick={handleRetryStage} disabled={isBusy}>
                  <RotateCcw className="h-3.5 w-3.5" />
                  Retry {stageError.stage.toUpperCase()}
                </Button>
              ) : null}
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Conversation Transcript & Audio Playback */}
      <Card>
        <CardHeader
          title="Voice Conversation Transcript"
          description="Real-time turn history with spoken language detection, RAG citations, CRM tool execution, and audio playback."
        />
        <CardContent>
          <div className="max-h-[460px] space-y-4 overflow-y-auto rounded-lg bg-slate-50/70 p-4">
            {messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                  <Sparkles className="h-6 w-6" />
                </div>
                <p className="mt-3 text-sm font-medium text-slate-900">
                  No voice turns yet
                </p>
                <p className="mt-1 max-w-md text-xs text-slate-500">
                  Click &ldquo;Start Conversation&rdquo; and &ldquo;Speak Turn&rdquo; in English,
                  Hindi, or Punjabi, or upload a recorded audio clip to begin.
                </p>
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === 'user';
                return (
                  <div
                    key={msg.id}
                    className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    {!isUser ? (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
                        <Bot className="h-4 w-4" />
                      </div>
                    ) : null}

                    <div
                      className={`max-w-[85%] space-y-2 rounded-2xl px-4 py-3 text-sm shadow-xs ${
                        isUser
                          ? 'bg-indigo-600 text-white'
                          : 'border border-slate-200 bg-white text-slate-800'
                      }`}
                    >
                      <p className="whitespace-pre-wrap">{msg.content}</p>

                      {/* Metadata & Tools */}
                      <div
                        className={`flex flex-wrap items-center gap-1.5 border-t pt-2 text-[11px] ${
                          isUser ? 'border-indigo-500/40 text-indigo-100' : 'border-slate-100'
                        }`}
                      >
                        <StatusBadge
                          variant={isUser ? 'neutral' : 'info'}
                          label={`${msg.languageName || msg.language}`}
                        />
                        {msg.isMock ? <StatusBadge variant="warning" label="Mock Mode" /> : null}
                        {msg.memoryUsed ? <StatusBadge variant="success" label="Memory Used" /> : null}
                        {msg.escalatedToHuman ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 ring-1 ring-amber-600/20">
                            <UserCheck className="h-3 w-3" />
                            Human Escalation Logged
                          </span>
                        ) : null}
                        {msg.leadQualification ? (
                          <StatusBadge
                            variant={
                              msg.leadQualification.status === 'HOT'
                                ? 'danger'
                                : msg.leadQualification.status === 'WARM'
                                ? 'warning'
                                : 'neutral'
                            }
                            label={`Lead: ${msg.leadQualification.status} (${msg.leadQualification.score})`}
                          />
                        ) : null}
                        {msg.sentimentAnalysis ? (
                          <StatusBadge
                            variant={
                              msg.sentimentAnalysis.sentiment === 'POSITIVE'
                                ? 'success'
                                : msg.sentimentAnalysis.sentiment === 'NEGATIVE'
                                ? 'danger'
                                : 'neutral'
                            }
                            label={`Sentiment: ${msg.sentimentAnalysis.sentiment}`}
                          />
                        ) : null}
                      </div>

                      {/* Tool Traces */}
                      {!isUser && msg.executedTools?.length > 0 ? (
                        <div className="space-y-1 rounded-lg bg-slate-50 p-2 text-xs text-slate-700">
                          {msg.executedTools.map((tool, i) => (
                            <div key={`${msg.id}-tool-${i}`} className="flex items-center gap-1.5">
                              <Wrench className="h-3 w-3 text-indigo-600" />
                              <span className="font-mono font-medium">{tool.tool_name}</span>
                              <span className={tool.success ? 'text-emerald-700' : 'text-rose-700'}>
                                ({tool.success ? 'ok' : 'failed'})
                              </span>
                            </div>
                          ))}
                        </div>
                      ) : null}

                      {/* RAG Citations */}
                      {!isUser && msg.sources?.length > 0 ? (
                        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
                          <BookOpen className="h-3 w-3 text-indigo-500" />
                          <span>Sources:</span>
                          {msg.sources.map((src, idx) => (
                            <span
                              key={`${msg.id}-src-${idx}`}
                              className="rounded bg-slate-100 px-1.5 py-0.5 font-medium"
                            >
                              {src.filename} (chunk {src.chunk_index})
                            </span>
                          ))}
                        </div>
                      ) : null}

                      {/* Playable Audio */}
                      {!isUser ? (
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          {msg.audioUrl ? (
                            <>
                              <audio controls src={msg.audioUrl} className="h-8 max-w-xs" />
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => playAudioUrl(msg.audioUrl)}
                              >
                                <Play className="h-3.5 w-3.5" />
                                Replay
                              </Button>
                              {msg.ttsCache ? (
                                <span className="text-[10px] text-slate-400">
                                  TTS: {msg.ttsProvider} ({msg.ttsCache})
                                </span>
                              ) : null}
                            </>
                          ) : (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() =>
                                runSynthesisForMessage({
                                  messageId: msg.id,
                                  text: msg.content,
                                  synthLang: msg.language || 'en',
                                })
                              }
                            >
                              <Volume2 className="h-3.5 w-3.5" />
                              Generate Audio
                            </Button>
                          )}
                        </div>
                      ) : null}
                    </div>

                    {isUser ? (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-700">
                        <User className="h-4 w-4" />
                      </div>
                    ) : null}
                  </div>
                );
              })
            )}
            <div ref={messagesEndRef} />
          </div>
        </CardContent>
      </Card>

      {/* Call Summary Panel on Stop */}
      {callSummary ? (
        <Card>
          <CardHeader
            title="Generated Call Summary"
            description="Automatically persisted to PostgreSQL when the conversation ended."
            action={<StatusBadge variant="success" label="Completed" />}
          />
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50/70 p-3 text-emerald-900">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
              <p>{callSummary.summary}</p>
            </div>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-slate-50 p-3">
                <dt className="text-xs text-slate-500">Customer</dt>
                <dd className="font-medium text-slate-900">{callSummary.customer_name || '—'}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <dt className="text-xs text-slate-500">Lead Score</dt>
                <dd className="font-medium text-slate-900">{callSummary.lead_score ?? '—'}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <dt className="text-xs text-slate-500">Sentiment</dt>
                <dd className="font-medium text-slate-900">{callSummary.sentiment || '—'}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <dt className="text-xs text-slate-500">Appointment</dt>
                <dd className="font-medium text-slate-900">{callSummary.appointment_status || 'None'}</dd>
              </div>
            </dl>
            {callSummary.recommended_action ? (
              <p className="text-xs text-slate-600">
                <span className="font-semibold text-slate-800">Recommended Next Action:</span>{' '}
                {callSummary.recommended_action}
              </p>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
