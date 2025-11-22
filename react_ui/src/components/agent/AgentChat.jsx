import React, { useEffect, useMemo, useRef, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import { Send, UserCircle2, Bot, Loader2 } from 'lucide-react';

export default function AgentChat() {
  const [agents, setAgents] = useState([]);
  const [selected, setSelected] = useState('orchestrator_agent');
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState([]);
  const endRef = useRef(null);

  useEffect(() => {
    const load = async () => {
      try {
        const res = await orchestratorApi.getAgentInfo({}); // when agent_name missing, returns list
        const list = Object.keys(res?.agents || {});
        setAgents(list);
        if (list.length && !selected) setSelected(list[0]);
        console.log('[AgentChat] Loaded agents', list);
      } catch (e) {
        console.warn('[AgentChat] Failed to load agents', e);
      }
    };
    void load();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const canSend = useMemo(() => !!selected && input.trim().length > 0 && !busy, [selected, input, busy]);

  const send = async () => {
    if (!canSend) return;
    const content = input.trim();
    const userMsg = { role: 'user', content };
    setMessages(m => [...m, userMsg]);
    setInput('');
    setBusy(true);
    try {
      const res = await orchestratorApi.executeAgentCommand({ agent_name: selected, command: 'chat', parameters: { message: content }});
      const text = res?.response || res?.message || JSON.stringify(res);
      setMessages(m => [...m, { role: 'assistant', content: text }]);
    } catch (e) {
      setMessages(m => [...m, { role: 'assistant', content: `Error: ${e.message}` }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow p-4 h-full flex flex-col">
      <div className="flex items-center gap-2 mb-3">
        <select value={selected} onChange={e => setSelected(e.target.value)} className="border px-2 py-1 rounded">
          {agents.map(a => <option key={a} value={a}>{a}</option>)}
        </select>
        {busy && <Loader2 className="w-4 h-4 animate-spin text-gray-500" />}
      </div>
      <div className="flex-1 overflow-auto space-y-3 p-2 border rounded">
        {messages.map((m, i) => (
          <div key={i} className={`flex items-start gap-2 ${m.role==='user' ? 'justify-end' : 'justify-start'}`}>
            {m.role !== 'user' && <Bot className="w-5 h-5 text-purple-600 mt-1" />}
            <div className={`max-w-[80%] rounded px-3 py-2 text-sm whitespace-pre-wrap ${m.role==='user' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-900'}`}>{m.content}</div>
            {m.role === 'user' && <UserCircle2 className="w-5 h-5 text-blue-600 mt-1" />}
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <div className="mt-3 flex gap-2">
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
          placeholder={`Message ${selected || 'agent'}…`}
          className="flex-1 border px-3 py-2 rounded"
        />
        <button onClick={send} disabled={!canSend} className="px-3 py-2 bg-indigo-600 text-white rounded disabled:opacity-50 flex items-center gap-1">
          <Send className="w-4 h-4" /> Send
        </button>
      </div>
    </div>
  );
}

