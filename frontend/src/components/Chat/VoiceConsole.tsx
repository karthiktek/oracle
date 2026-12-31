import { useEffect, useRef } from 'react';
import { AudioLines, MessageSquare, PanelRightClose, PanelRightOpen, Settings2, Square, Volume2 } from 'lucide-react';
import { useNavigate } from 'react-router';
import { useAppStore } from '../../lib/store';
import { useTts } from '../../hooks/useTts';
import { useTtsStore, shouldAutoplayFinishedReply } from '../../lib/tts';
import { stripThinkTags } from '../../lib/message-text';
import { InputArea } from './InputArea';

interface VoiceConsoleProps {
  onOpenTextChat: () => void;
}

export function VoiceConsole({ onOpenTextChat }: VoiceConsoleProps) {
  const navigate = useNavigate();
  const activeId = useAppStore((s) => s.activeId);
  const messages = useAppStore((s) => s.messages);
  const streamState = useAppStore((s) => s.streamState);
  const settings = useAppStore((s) => s.settings);
  const selectedModel = useAppStore((s) => s.selectedModel);
  const serverModel = useAppStore((s) => s.serverInfo?.model);
  const activeModel = selectedModel || serverModel;
  const setCommandPaletteOpen = useAppStore((s) => s.setCommandPaletteOpen);
  const systemPanelOpen = useAppStore((s) => s.systemPanelOpen);
  const toggleSystemPanel = useAppStore((s) => s.toggleSystemPanel);
  const updateSettings = useAppStore((s) => s.updateSettings);
  const ttsBackendAvailable = useTtsStore((s) => s.available);
  const tts = useTts();
  const previousStreamingConversation = useRef<string | null>(null);
  const isCurrentChatStreaming =
    streamState.isStreaming && streamState.conversationId === activeId;

  const latestUserMessage = [...messages].reverse().find((message) => message.role === 'user');
  const latestAssistantMessage = [...messages].reverse().find((message) => message.role === 'assistant');
  const reply = isCurrentChatStreaming
    ? streamState.content
    : stripThinkTags(latestAssistantMessage?.content ?? '');

  useEffect(() => {
    if (!settings.voiceOutputEnabled) return;
    useTtsStore.getState().ensureHealth();
  }, [settings.voiceOutputEnabled]);

  useEffect(() => {
    const lastMessage = messages[messages.length - 1];
    const currentTts = useTtsStore.getState();
    const justFinished = shouldAutoplayFinishedReply(
      previousStreamingConversation.current,
      activeId,
      isCurrentChatStreaming,
      lastMessage,
      currentTts.autoSpokenId,
    );
    previousStreamingConversation.current = isCurrentChatStreaming ? activeId : null;

    if (!justFinished || !settings.voiceOutputEnabled || !settings.voiceAutoplay) return;
    if (!lastMessage || lastMessage.role !== 'assistant' || !activeId) return;

    const conversationId = activeId;
    const messageId = lastMessage.id;
    void currentTts.ensureHealth().then(() => {
      const app = useAppStore.getState();
      const ttsState = useTtsStore.getState();
      const latest = app.messages[app.messages.length - 1];
      if (app.activeId !== conversationId || app.streamState.isStreaming) return;
      if (!app.settings.voiceOutputEnabled || !app.settings.voiceAutoplay) return;
      if (latest?.id !== messageId || ttsState.available !== true) return;
      if (ttsState.autoSpokenId === messageId) return;

      const text = stripThinkTags(latest.content);
      if (!text) return;
      ttsState.markAutoSpoken(messageId);
      void ttsState.speak(messageId, text);
    });
  }, [
    activeId,
    isCurrentChatStreaming,
    messages,
    settings.voiceAutoplay,
    settings.voiceOutputEnabled,
  ]);

  const PanelIcon = systemPanelOpen ? PanelRightClose : PanelRightOpen;
  const status = isCurrentChatStreaming
    ? tts.state === 'speaking' ? 'Speaking' : 'Thinking'
    : tts.state === 'speaking'
      ? 'Speaking'
      : 'Ready when you are';
  const previewingVoice = tts.speakingId === 'voice-preview'
    && (tts.state === 'loading' || tts.state === 'speaking');

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-4 py-3 shrink-0">
        <div className="flex items-center gap-2">
          <AudioLines size={17} style={{ color: 'var(--color-accent)' }} />
          <span className="text-sm font-semibold" style={{ color: 'var(--color-text)' }}>
            Jarvis
          </span>
          <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
            Voice console
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onOpenTextChat}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs cursor-pointer"
            style={{
              color: 'var(--color-text-secondary)',
              background: 'var(--color-bg-secondary)',
              border: '1px solid var(--color-border)',
            }}
          >
            <MessageSquare size={13} />
            Text chat
          </button>
          <button
            type="button"
            onClick={toggleSystemPanel}
            className="rounded-lg p-2 cursor-pointer"
            style={{ color: 'var(--color-text-tertiary)' }}
            title={`${systemPanelOpen ? 'Hide' : 'Show'} system panel`}
            aria-label={`${systemPanelOpen ? 'Hide' : 'Show'} system panel`}
          >
            <PanelIcon size={16} />
          </button>
        </div>
      </div>

      <main className="flex flex-1 min-h-0 flex-col items-center justify-center overflow-y-auto px-5 py-8">
        <div className="mb-5 text-center">
          <p className="mb-2 text-xs uppercase tracking-[0.24em]" style={{ color: 'var(--color-accent)' }}>
            Personal assistant
          </p>
          <h1 className="text-3xl font-semibold" style={{ color: 'var(--color-text)' }}>
            {latestUserMessage ? 'I’m here.' : 'How can I help?'}
          </h1>
          <p className="mt-2 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            {latestUserMessage
              ? `${status} · microphone activates only when you tap it`
              : 'Try “Remind me to call Sam tomorrow.” I’ll add it to Today; microphone listens only when tapped.'}
          </p>
        </div>

        <div
          className="mb-6 flex h-28 w-28 items-center justify-center rounded-full"
          style={{
            background: 'radial-gradient(circle, var(--color-accent-subtle), transparent 72%)',
            boxShadow: isCurrentChatStreaming ? '0 0 42px var(--color-accent-glow)' : 'none',
          }}
          aria-hidden="true"
        >
          <AudioLines
            size={42}
            strokeWidth={1.4}
            style={{ color: 'var(--color-accent)', opacity: 0.9 }}
          />
        </div>

        <InputArea mode="voice" />

        {(latestUserMessage || reply) && (
          <section
            className="mt-6 w-full max-w-2xl rounded-2xl px-5 py-4"
            aria-live="polite"
            style={{
              background: 'var(--color-bg-secondary)',
              border: '1px solid var(--color-border)',
            }}
          >
            {latestUserMessage && (
              <p className="mb-3 text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                You asked: {latestUserMessage.content}
              </p>
            )}
            {reply ? (
              <p className="whitespace-pre-wrap text-sm leading-relaxed" style={{ color: 'var(--color-text)' }}>
                {reply}
              </p>
            ) : isCurrentChatStreaming ? (
              <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
                Thinking…
              </p>
            ) : null}
          </section>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            onClick={() => previewingVoice
              ? tts.stop()
              : void tts.speak('voice-preview', "Hello. I'm ready when you are.")}
            disabled={!tts.available}
            className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
            style={{
              color: 'var(--color-text-secondary)',
              background: 'var(--color-bg-secondary)',
              border: '1px solid var(--color-border)',
            }}
            aria-label={previewingVoice ? 'Stop voice test' : 'Test voice'}
          >
            {previewingVoice ? <Square size={12} /> : <Volume2 size={12} />}
            {previewingVoice ? 'Stop voice test' : 'Test voice'}
          </button>
          {!activeModel && (
            <button
              type="button"
              onClick={() => setCommandPaletteOpen(true)}
              className="rounded-full px-3 py-1.5 text-xs cursor-pointer"
              style={{
                color: 'var(--color-accent)',
                background: 'var(--color-accent-subtle)',
              }}
            >
              <Settings2 size={12} className="mr-1 inline" />
              Choose a model
            </button>
          )}
          {(!settings.voiceOutputEnabled || !settings.voiceAutoplay) && (
            <button
              type="button"
              onClick={() => updateSettings({ voiceOutputEnabled: true, voiceAutoplay: true })}
              className="rounded-full px-3 py-1.5 text-xs cursor-pointer"
              style={{
                color: 'var(--color-text-secondary)',
                background: 'var(--color-bg-secondary)',
                border: '1px solid var(--color-border)',
              }}
            >
              Enable spoken replies
            </button>
          )}
          {settings.voiceOutputEnabled && settings.voiceAutoplay && (
            <button
              type="button"
              onClick={() => updateSettings({ voiceOutputEnabled: false, voiceAutoplay: false })}
              className="rounded-full px-3 py-1.5 text-xs cursor-pointer"
              style={{
                color: 'var(--color-text-secondary)',
                background: 'var(--color-bg-secondary)',
                border: '1px solid var(--color-border)',
              }}
            >
              Turn off spoken replies
            </button>
          )}
          {settings.voiceOutputEnabled && ttsBackendAvailable === false && (
            <button
              type="button"
              onClick={() => navigate('/settings')}
              className="rounded-full px-3 py-1.5 text-xs cursor-pointer"
              style={{ color: 'var(--color-text-tertiary)' }}
            >
              Spoken replies unavailable · check Settings
            </button>
          )}
          {tts.error && (
            <p className="text-xs" role="status" style={{ color: 'var(--color-error)' }}>
              Voice playback: {tts.error}
            </p>
          )}
        </div>
      </main>
    </div>
  );
}
