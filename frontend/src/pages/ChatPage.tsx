import { useState } from 'react';
import { AudioLines } from 'lucide-react';
import { ChatArea } from '../components/Chat/ChatArea';
import { VoiceConsole } from '../components/Chat/VoiceConsole';
import { SystemPanel } from '../components/Chat/SystemPanel';
import { useAppStore } from '../lib/store';

export function ChatPage() {
  const [textChatOpen, setTextChatOpen] = useState(false);
  const systemPanelOpen = useAppStore((s) => s.systemPanelOpen);

  return (
    <div className="flex h-full overflow-hidden">
      <div className="flex-1 min-w-0">
        {textChatOpen ? (
          <div className="flex h-full min-h-0 flex-col">
            <div className="flex shrink-0 justify-end px-3 py-2">
              <button
                type="button"
                onClick={() => setTextChatOpen(false)}
                className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs cursor-pointer"
                style={{
                  color: 'var(--color-text-secondary)',
                  background: 'var(--color-bg-secondary)',
                  border: '1px solid var(--color-border)',
                }}
              >
                <AudioLines size={13} />
                Voice console
              </button>
            </div>
            <div className="flex-1 min-h-0">
              <ChatArea />
            </div>
          </div>
        ) : (
          <VoiceConsole onOpenTextChat={() => setTextChatOpen(true)} />
        )}
      </div>
      {systemPanelOpen && <SystemPanel />}
    </div>
  );
}
