import React, { useState } from 'react';
import OrchestratorChat from '../agent/OrchestratorChat';
import { MessageSquare } from 'lucide-react';

export default function GlobalChatButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      {/* Floating button bottom-right */}
      <button
        onClick={() => setOpen(true)}
        title="Chat with Orchestrator"
        className="fixed z-40 bottom-5 right-5 rounded-full shadow-lg bg-indigo-600 text-white p-3 hover:bg-indigo-700"
      >
        <MessageSquare className="w-5 h-5" />
      </button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white w-[95vw] md:w-[80vw] lg:w-[70vw] h-[85vh] rounded-xl shadow-xl overflow-hidden flex flex-col">
            <div className="p-3 border-b flex items-center justify-between">
              <div className="font-semibold">Orchestrator Assistant</div>
              <button className="px-2 py-1 text-sm rounded bg-gray-100 hover:bg-gray-200" onClick={() => setOpen(false)}>Close</button>
            </div>
            <div className="flex-1 overflow-hidden p-3">
              <OrchestratorChat />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
