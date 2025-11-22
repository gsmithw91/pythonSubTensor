import React, { useEffect, useMemo, useRef, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import realTimeApi from '../../services/realTimeApi';
import { Send, User, Bot, Activity, Loader2 } from 'lucide-react';

export default function OrchestratorAssistant() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [timeline, setTimeline] = useState([]);
  const endRef = useRef(null);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  useEffect(() => {
    const off1 = realTimeApi.on('agent_activity', (evt) => {
      setTimeline((prev) => [evt, ...prev].slice(0, 100));
    });
    const off2 = realTimeApi.on('workflow_progress', (evt) => {
      setTimeline((prev) => [evt, ...prev].slice(0, 100));
    });
    // ensure connected
    if (!realTimeApi.getConnectionStatus().connected) {
      realTimeApi.connect().catch(()=>{});
    }
    return () => { off1(); off2(); };
  }, []);

  const send = async () => {
    const text = input.trim();
    if (!text || busy) return;
    setMessages(m => [...m, { role: 'user', content: text }]);
    setInput('');
    setBusy(true);
    try {
      // Ask orchestrator in plain language; backend enriches context
      const res = await orchestratorApi.executeAgentCommand({ agent_name: 'orchestrator_agent', command: 'chat', parameters: { message: text }});
      const reply = res?.response || res?.message || (res?.success ? JSON.stringify(res) : (res?.error || 'No response'));
      setMessages(m => [...m, { role: 'assistant', content: reply }]);
    } catch (e) {
      setMessages(m => [...m, { role: 'assistant', content: `Error: ${e.message}` }]);
    } finally {
      setBusy(false);
    }
  };

  const quicks = useMemo(() => ([
    { label: 'What is my staked TAO?', text: 'Can you tell me what I have staked in my current wallet?' },
    { label: 'Top opportunities', text: 'Show me top subnet opportunities for the next 24h.' },
    { label: 'Rebalance suggestion', text: 'Suggest a rebalance plan for my current holdings.' },
  ]), []);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 h-full">
      {/* Chat */}
      <div className="lg:col-span-2 bg-white rounded-lg shadow flex flex-col min-h-[60vh]">
        <div className="p-4 border-b flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="w-5 h-5 text-indigo-600" />
            <div>
              <div className="text-sm font-semibold">Orchestrator Assistant</div>
              <div className="text-xs text-gray-500">Ask in plain language; see agent/tool activity on the right.</div>
            </div>
          </div>
          <div className="hidden md:flex gap-2">
            {quicks.map(q => (
              <button key={q.label} className="px-2 py-1 text-xs rounded bg-indigo-50 text-indigo-700 hover:bg-indigo-100" onClick={() => setInput(q.text)}>{q.label}</button>
            ))}
          </div>
        </div>
        <div className="flex-1 overflow-auto p-4 space-y-3">
          {messages.map((m, i) => (
            <div key={i} className={`flex items-start gap-2 ${m.role==='user' ? 'justify-end' : ''}`}>
              {m.role!=='user' && <Bot className="w-5 h-5 text-indigo-600 mt-1" />}
              <div className={`max-w-[85%] rounded px-3 py-2 text-sm whitespace-pre-wrap ${m.role==='user' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-900'}`}>{m.content}</div>
              {m.role==='user' && <User className="w-5 h-5 text-blue-600 mt-1" />}
            </div>
          ))}
          {busy && (
            <div className="flex items-center gap-2 text-sm text-gray-500"><Loader2 className="w-4 h-4 animate-spin" /> Thinking…</div>
          )}
          <div ref={endRef} />
        </div>
        <div className="p-3 border-t flex gap-2">
          <input
            value={input}
            onChange={e=>setInput(e.target.value)}
            onKeyDown={e=>{ if(e.key==='Enter' && !e.shiftKey){ e.preventDefault(); send(); } }}
            placeholder="Ask anything… e.g., What do I have staked?"
            className="flex-1 border rounded px-3 py-2"
          />
          <button onClick={send} disabled={busy || !input.trim()} className="px-3 py-2 rounded bg-indigo-600 text-white disabled:opacity-50 flex items-center gap-1"><Send className="w-4 h-4" /> Send</button>
        </div>
      </div>
      {/* Activity Panel */}
      <div className="bg-white rounded-lg shadow flex flex-col min-h-[60vh]">
        <div className="p-4 border-b flex items-center gap-2"><Activity className="w-5 h-5 text-gray-600" /><div className="text-sm font-semibold">Agent & Tool Activity</div></div>
        <div className="flex-1 overflow-auto p-3 space-y-2">
          {timeline.length === 0 && <div className="text-sm text-gray-500">No recent activity</div>}
          {timeline.map((evt, i) => (
            <div key={i} className="border rounded p-2 text-sm">
              <div className="flex items-center justify-between">
                <div className="font-medium">{evt.agent_name || evt.agent || evt.service || 'agent'}</div>
                <div className={`text-xs ${evt.status==='error'?'text-red-600':evt.status==='started'?'text-amber-600':'text-green-600'}`}>{evt.status || evt.stage || 'info'}</div>
              </div>
              <div className="text-xs text-gray-600">{evt.operation || evt.step || evt.event || 'call'}</div>
              {evt.parameters && <pre className="bg-gray-50 p-2 rounded mt-1 overflow-auto text-xs">{JSON.stringify(evt.parameters, null, 2)}</pre>}
              {evt.result && <pre className="bg-gray-50 p-2 rounded mt-1 overflow-auto text-xs">{JSON.stringify(evt.result, null, 2)}</pre>}
              <div className="text-[10px] text-gray-400 mt-1">{evt.timestamp || new Date().toISOString()}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

