import React, { useEffect, useRef, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

/**
 * OrchestratorChat
 * Simple chat UI to converse with the orchestrator agent and view debugging telemetry.
 *
 * Features:
 * - Start chat session (on mount)
 * - Send messages, display assistant responses
 * - Show tool_calls for last turn
 * - Show execution_history tail (rolling log of delegations)
 */
export default function OrchestratorChat() {
  const [sessionId, setSessionId] = useState('');
  const [messages, setMessages] = useState([]); // {role: 'user'|'assistant', content: string}
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [lastToolCalls, setLastToolCalls] = useState([]);
  const [execHistoryTail, setExecHistoryTail] = useState([]);
  const [isNarrow, setIsNarrow] = useState(typeof window !== 'undefined' ? window.innerWidth < 900 : false);
  const [showDetails, setShowDetails] = useState(true);
  const [agentsLoading, setAgentsLoading] = useState(false);
  const [showToast, setShowToast] = useState(false);
  const [toastMsg, setToastMsg] = useState('');
  const [agentActivity, setAgentActivity] = useState([]); // recent agent events
  const [activeAgent, setActiveAgent] = useState('orchestrator');
  const [agentsList, setAgentsList] = useState(['orchestrator']);
  const [agentSessions, setAgentSessions] = useState({}); // agent_name -> session_id
  const [forceInOrchestrator, setForceInOrchestrator] = useState(false);
  const [paperUserId, setPaperUserId] = useState('');

  const bottomRef = useRef(null);
  const startedRef = useRef(false);

  useEffect(() => {
    if (startedRef.current) return; // Guard against React StrictMode double-invoke
    startedRef.current = true;
    (async () => {
      try {
        setError('');
        const res = await orchestratorApi.startOrchestratorChat();
        if (res && res.success) {
          setSessionId(res.session_id);
        } else {
          setError(res?.error || 'Failed to start orchestrator chat');
        }
      } catch (e) {
        setError(e.message || 'Failed to start orchestrator chat');
      }
    })();
  }, []);

  // Load available agents to populate selector
  useEffect(() => {
    (async () => {
      try {
        const res = await orchestratorApi.getAgentInfo({});
        if (res?.agents && typeof res.agents === 'object') {
          const names = Object.keys(res.agents || {});
          setAgentsList(['orchestrator', ...names]);
        }
      } catch (_) {
        // ignore; keep default list
      }
    })();
  }, []);

  // Persist paper user id across sessions
  useEffect(() => {
    try {
      const v = localStorage.getItem('paper_user_id');
      if (v) setPaperUserId(v);
    } catch (_) {}
  }, []);
  useEffect(() => {
    try {
      if (paperUserId && paperUserId.trim()) {
        localStorage.setItem('paper_user_id', paperUserId.trim());
      } else {
        localStorage.removeItem('paper_user_id');
      }
    } catch (_) {}
  }, [paperUserId]);

  // Responsive: track window width
  useEffect(() => {
    const onResize = () => setIsNarrow(window.innerWidth < 900);
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  // Collapse details by default on narrow screens
  useEffect(() => {
    if (isNarrow) setShowDetails(false);
  }, [isNarrow]);

  // Ensure Socket.IO is initialized and listen for live tool_call and agent_activity events
  useEffect(() => {
    try {
      if (!orchestratorApi.socket) {
        orchestratorApi.initializeSocket();
      }
      if (!orchestratorApi.socket) return;

      const handler = (data) => {
        try {
          // Expect payload from backend: { event: 'tool_call', session_id, workflow_id, tool, args, timestamp }
          if (!data || data.event !== 'tool_call') return;
          if (sessionId && data.session_id && data.session_id !== sessionId) return;

          // Update live tool calls panel
          const tc = { name: data.tool, args: data.args || {} };
          setLastToolCalls((prev) => [tc, ...prev].slice(0, 10));

          // Append to execution history tail
          const row = {
            timestamp: data.timestamp,
            tool: data.tool,
            workflow_id: data.workflow_id,
            args: data.args || {}
          };
          setExecHistoryTail((prev) => {
            const next = [...prev, row];
            return next.slice(-20);
          });
        } catch (_) {}
      };

      const agentHandler = (evt) => {
        try {
          // Expected shape: { agent_name, operation, status, request_id, timestamp, workflow_id }
          const rec = {
            ts: evt?.timestamp || new Date().toISOString(),
            agent: evt?.agent_name || evt?.agent || 'unknown',
            op: evt?.operation || evt?.event || 'unknown',
            status: evt?.status || '-',
            request_id: evt?.request_id,
            workflow_id: evt?.workflow_id,
          };
          setAgentActivity((prev) => [rec, ...prev].slice(0, 30));
        } catch (_) {}
      };

      orchestratorApi.socket.on('workflow_progress', handler);
      orchestratorApi.socket.on('agent_activity', agentHandler);
      return () => {
        try {
          orchestratorApi.socket.off && orchestratorApi.socket.off('workflow_progress', handler);
          orchestratorApi.socket.off && orchestratorApi.socket.off('agent_activity', agentHandler);
        } catch (_) {}
      };
    } catch (_) {}
  }, [sessionId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, lastToolCalls, execHistoryTail]);

  const send = async () => {
    const text = (input || '').trim();
    if (!text) return;
    // Clear immediately for better UX
    setInput('');
    const userMsg = { role: 'user', content: text };
    setMessages(prev => [...prev, userMsg]);
    setLoading(true);
    setError('');
    try {
      if (activeAgent === 'orchestrator' || forceInOrchestrator) {
        // Orchestrator chat path
        let sid = sessionId;
        if (!sid) {
          // Auto-start a session if not yet created
          try {
            const res = await orchestratorApi.startOrchestratorChat();
            if (res && res.success && res.session_id) {
              sid = res.session_id;
              setSessionId(sid);
            } else {
              throw new Error(res?.error || 'Failed to start chat session');
            }
          } catch (e) {
            throw new Error(e.message || 'Failed to start chat session');
          }
        }
        const attemptSend = async (currentSid) => {
          const extras = {};
          if (forceInOrchestrator && activeAgent !== 'orchestrator') {
            extras.force_agent = activeAgent;
            if (activeAgent === 'paper_trading_agent' && paperUserId) {
              extras.user_id = String(paperUserId).trim();
            }
          }
          const res = await orchestratorApi.sendOrchestratorChatMessage({ session_id: currentSid, message: text, ...extras });
          if (!res.success) {
            throw new Error(res.error || 'Chat request failed');
          }
          const assistantMsg = { role: 'assistant', content: res.response || '' };
          setMessages(prev => [...prev, assistantMsg]);
          setLastToolCalls(Array.isArray(res.tool_calls) ? res.tool_calls : []);
          const tail = Array.isArray(res.execution_history) ? res.execution_history.slice(-20) : [];
          setExecHistoryTail(tail);
        };
        try {
          await attemptSend(sid);
        } catch (err) {
          const msg = String(err?.message || '');
          const looksLikeInvalidSession = msg.includes('Invalid or expired session_id') || msg.includes('HTTP 404');
          if (looksLikeInvalidSession) {
            // Start a fresh session and retry once
            const started = await orchestratorApi.startOrchestratorChat();
            if (started && started.success && started.session_id) {
              setSessionId(started.session_id);
              // Toast: session refreshed
              setToastMsg('Session refreshed. Retrying…');
              setShowToast(true);
              setTimeout(() => setShowToast(false), 2500);
              await attemptSend(started.session_id);
            } else {
              throw err;
            }
          } else {
            throw err;
          }
        }
      } else {
        // Agent-specific chat path
        let sid = agentSessions[activeAgent];
        if (!sid) {
          const startArgs = { agent_name: activeAgent };
          if (activeAgent === 'paper_trading_agent' && paperUserId) {
            startArgs.user_id = String(paperUserId).trim();
          }
          const started = await orchestratorApi.startAgentChat(startArgs);
          if (!started?.success || !started.session_id) {
            throw new Error(started?.error || `Failed to start chat for ${activeAgent}`);
          }
          sid = started.session_id;
          setAgentSessions(prev => ({ ...prev, [activeAgent]: sid }));
        }
        const res = await orchestratorApi.sendAgentChatMessage({ session_id: sid, message: text });
        if (!res?.success) {
          throw new Error(res?.error || 'Chat request failed');
        }
        const prefix = activeAgent ? `[${activeAgent}] ` : '';
        const assistantMsg = { role: 'assistant', content: prefix + (res.response || '') };
        setMessages(prev => [...prev, assistantMsg]);
      }
    } catch (e) {
      setError(e.message || 'Chat request failed');
    } finally {
      setLoading(false);
      // input already cleared at send start
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div style={{
      display: 'flex',
      flexDirection: isNarrow ? 'column' : 'row',
      gap: 12,
      height: '100%',
      padding: 12,
      overflow: 'hidden'
    }}>
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        border: '1px solid #e5e7eb',
        borderRadius: 8,
        overflow: 'hidden',
        flex: 1,
        minWidth: 0,
        background: '#ffffff'
      }}>
        <div style={{ padding: '8px 12px', background: '#f3f4f6', color: '#111827', fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'space-between', position: 'sticky', top: 0, zIndex: 2 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span>Chat:</span>
            <select value={activeAgent} onChange={async (e) => {
              const val = e.target.value;
              setActiveAgent(val);
              if (val !== 'orchestrator' && !agentSessions[val]) {
                try {
                  const started = await orchestratorApi.startAgentChat({ agent_name: val });
                  if (started?.success && started.session_id) {
                    setAgentSessions(prev => ({ ...prev, [val]: started.session_id }));
                  }
                } catch (_) {}
              }
            }} style={{ padding: 4 }}>
              {agentsList.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
            {activeAgent === 'orchestrator' && (
              <span style={{ color: '#6b7280', fontWeight: 400 }}>
                {sessionId ? `· ${sessionId.slice(0, 8)}…` : ''}
              </span>
            )}
            {forceInOrchestrator && activeAgent !== 'orchestrator' && (
              <span style={{
                background: '#fef3c7',
                color: '#92400e',
                border: '1px solid #f59e0b',
                borderRadius: 9999,
                padding: '2px 8px',
                fontSize: 12,
                marginLeft: 8
              }}>
                Forced → {activeAgent}
              </span>
            )}
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              onClick={async () => {
                if (agentsLoading) return;
                setAgentsLoading(true);
                try {
                  const dbs = ['data/market_data.db', 'data/system.db'];
                  let tables = [];
                  let usedDb = null;
                  // Try primary then fallback
                  for (const db_path of dbs) {
                    const res = await orchestratorApi.executeAgentCommand({
                      agent_name: 'data_agent',
                      command: 'ohlc_query',
                      parameters: {
                        db_path,
                        sql: "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
                      },
                      timeout: 30
                    });
                    if (res?.success && Array.isArray(res.rows)) {
                      tables = res.rows.map(r => r.name ?? r[0]).filter(Boolean);
                      usedDb = db_path;
                      break;
                    }
                  }
                  if (!tables.length) {
                    setMessages((prev) => [...prev, { role: 'assistant', content: 'No tables found or query failed in known DB paths.' }]);
                    return;
                  }
                  // Optionally get counts for ohlc_* tables (limit to 15 to keep it snappy)
                  const ohlcTables = tables.filter(t => String(t).startsWith('ohlc_')).slice(0, 15);
                  const counts = {};
                  for (const t of ohlcTables) {
                    try {
                      const r = await orchestratorApi.executeAgentCommand({
                        agent_name: 'data_agent',
                        command: 'ohlc_query',
                        parameters: {
                          db_path: usedDb,
                          sql: `SELECT COUNT(*) AS c FROM ${t}`
                        },
                        timeout: 30
                      });
                      const c = Array.isArray(r?.rows) && r.rows.length ? (r.rows[0].c ?? r.rows[0][0]) : null;
                      counts[t] = c ?? null;
                    } catch (_) {}
                  }
                  let text = `Database (${usedDb}) tables:`;
                  text += '\n' + tables.map((t) => {
                    const c = counts[t];
                    return c != null ? `- ${t}: ${c} rows` : `- ${t}`;
                  }).join('\n');
                  setMessages((prev) => [...prev, { role: 'assistant', content: text }]);
                } catch (e) {
                  setMessages((prev) => [...prev, { role: 'assistant', content: `Could not list tables: ${e.message}` }]);
                } finally {
                  setAgentsLoading(false);
                }
              }}
              style={{ padding: '4px 8px', border: '1px solid #d1d5db', background: '#fff', borderRadius: 6, color: '#374151' }}
            >
              List DB Tables
            </button>
            <button
              onClick={async () => {
                if (agentsLoading) return;
                setAgentsLoading(true);
                try {
                  const res = await orchestratorApi.getAgentInfo({});
                  let text = 'Available agents:';
                  if (res?.success) {
                    const agents = res.agents || res.services || res.result || res;
                    if (Array.isArray(agents)) {
                      text += '\n' + agents.map((a) => `- ${a.name || a.id || JSON.stringify(a)}`).join('\n');
                    } else if (agents && typeof agents === 'object') {
                      const keys = Object.keys(agents);
                      const lines = keys.map((k) => {
                        const v = agents[k];
                        const cmds = Array.isArray(v?.commands) ? ` commands: ${v.commands.join(', ')}` : '';
                        return `- ${k}${cmds}`;
                      });
                      text += '\n' + (lines.length ? lines.join('\n') : JSON.stringify(agents, null, 2));
                    }
                  } else {
                    text += ' (failed to fetch)';
                  }
                  setMessages((prev) => [...prev, { role: 'assistant', content: text }]);
                } catch (e) {
                  setMessages((prev) => [...prev, { role: 'assistant', content: `Failed to list agents: ${e.message}` }]);
                } finally {
                  setAgentsLoading(false);
                }
              }}
              style={{ padding: '4px 8px', border: '1px solid #d1d5db', background: '#fff', borderRadius: 6, color: '#374151' }}
            >
              {agentsLoading ? 'Listing…' : 'List Agents'}
            </button>
            <button onClick={() => setShowDetails(v => !v)} style={{ padding: '4px 8px', border: '1px solid #d1d5db', background: '#fff', borderRadius: 6, color: '#374151' }}>
              {showDetails ? 'Hide Details' : 'Show Details'}
            </button>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#374151' }}>
              <input type="checkbox" checked={forceInOrchestrator} onChange={(e) => setForceInOrchestrator(e.target.checked)} />
              Force via orchestrator
            </label>
          </div>
        </div>
        {showToast && (
          <div style={{ padding: '6px 12px', background: '#ecfdf5', color: '#065f46', borderBottom: '1px solid #10b981' }}>
            {toastMsg}
          </div>
        )}
        {!sessionId && (
          <div style={{ padding: '8px 12px', background: '#fffbeb', color: '#92400e', borderBottom: '1px solid #f59e0b' }}>
            Creating session… You can start typing; we’ll send once ready.
          </div>
        )}
        <div style={{ flex: 1, overflowY: 'auto', padding: 12, background: '#ffffff' }}>
          {messages.length === 0 && (
            <div style={{ color: '#6b7280' }}>Ask things like: "List available agents", "Create a balanced strategy for 1.2 TAO", "Show portfolio status".</div>
          )}
          {messages.map((m, idx) => (
            <div key={idx} style={{ margin: '8px 0', display: 'flex', justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
              <div style={{
                maxWidth: '80%',
                borderRadius: 8,
                padding: '8px 12px',
                whiteSpace: 'pre-wrap',
                background: m.role === 'user' ? '#dbeafe' : '#f3f4f6',
                color: '#111827',
                border: '1px solid #e5e7eb'
              }}>
                {m.content}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
        <div style={{ display: 'flex', gap: 8, padding: 12, borderTop: '1px solid #e5e7eb', background: '#ffffff', position: 'sticky', bottom: 0, zIndex: 2, boxShadow: '0 -2px 8px rgba(0,0,0,0.04)' }}>
          <div style={{ position: 'relative', flex: 1 }}>
            {activeAgent === 'paper_trading_agent' && (
              <div style={{ marginBottom: 8, display: 'flex', gap: 8, alignItems: 'center' }}>
                <label style={{ color: '#374151' }}>user_id:</label>
                <input
                  value={paperUserId}
                  onChange={(e) => setPaperUserId(e.target.value)}
                  placeholder="Discord user id (required for paper agent)"
                  style={{ flex: 1, border: '1px solid #d1d5db', borderRadius: 6, padding: '6px 8px' }}
                />
              </div>
            )}
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={loading ? 'Waiting for response…' : 'Type a message and press Enter'}
              style={{ width: '100%', minHeight: 44, resize: 'vertical', maxHeight: 140, background: '#ffffff', color: '#111827', border: '1px solid #d1d5db', borderRadius: 6, padding: 8 }}
              disabled={loading}
            />
            {loading && (
              <div style={{ position: 'absolute', inset: 0, background: 'rgba(255,255,255,0.7)', display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 6, pointerEvents: 'none' }}>
                <span style={{ color: '#374151', fontSize: 12 }}>Sending…</span>
              </div>
            )}
          </div>
          <button onClick={send} disabled={loading || !input.trim()} style={{ padding: '8px 14px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: 6 }}>
            {loading ? 'Sending…' : 'Send'}
          </button>
        </div>
        {error && (
          <div style={{ color: '#991b1b', padding: '8px 12px', background: '#fef2f2', borderTop: '1px solid #fecaca' }}>{error}</div>
        )}
      </div>
      {showDetails && (
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          width: isNarrow ? '100%' : 360,
          minWidth: isNarrow ? 'auto' : 300,
          overflow: 'hidden'
        }}>
          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, overflow: 'hidden', background: '#ffffff' }}>
            <div style={{ padding: '8px 12px', background: '#f3f4f6', color: '#111827', fontWeight: 600 }}>Selected Agent Status</div>
            <div style={{ padding: 12, color: '#374151' }}>
              <div><strong>Agent:</strong> {activeAgent}</div>
              <div style={{ wordBreak: 'break-all' }}>
                <strong>Session:</strong> {activeAgent === 'orchestrator' ? (sessionId || '(none)') : (agentSessions[activeAgent] || '(none)')}
              </div>
              {activeAgent !== 'orchestrator' && (
                <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
                  <button
                    onClick={async () => {
                      try {
                        const startArgs = { agent_name: activeAgent };
                        if (activeAgent === 'paper_trading_agent' && paperUserId) {
                          startArgs.user_id = String(paperUserId).trim();
                        }
                        const started = await orchestratorApi.startAgentChat(startArgs);
                        if (started?.success && started.session_id) {
                          setAgentSessions(prev => ({ ...prev, [activeAgent]: started.session_id }));
                        }
                      } catch (_) {}
                    }}
                    style={{ padding: '6px 10px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: 6 }}
                  >
                    Start New Session
                  </button>
                </div>
              )}
            </div>
          </div>

          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, overflow: 'hidden', background: '#ffffff' }}>
            <div style={{ padding: '8px 12px', background: '#f3f4f6', color: '#111827', fontWeight: 600 }}>Last Tool Calls</div>
            <div style={{ maxHeight: 200, overflowY: 'auto', fontFamily: 'monospace', fontSize: 12, background: '#ffffff', color: '#374151', padding: 12 }}>
              {lastToolCalls.length === 0 ? (
                <div style={{ color: '#6b7280' }}>No tool calls recorded</div>
              ) : lastToolCalls.map((tc, idx) => (
                <div key={idx} style={{ marginBottom: 8 }}>
                  <div><strong>name:</strong> {tc?.name}</div>
                  <div><strong>args:</strong> <pre style={{ margin: 0 }}>{JSON.stringify(tc?.args ?? {}, null, 2)}</pre></div>
                </div>
              ))}
            </div>
          </div>

          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, overflow: 'hidden', background: '#ffffff' }}>
            <div style={{ padding: '8px 12px', background: '#f3f4f6', color: '#111827', fontWeight: 600 }}>Execution History (tail)</div>
            <div style={{ maxHeight: 300, overflowY: 'auto', fontFamily: 'monospace', fontSize: 12, background: '#ffffff', color: '#374151', padding: 12 }}>
              {execHistoryTail.length === 0 ? (
                <div style={{ color: '#6b7280' }}>No history yet</div>
              ) : execHistoryTail.map((row, idx) => (
                <div key={idx} style={{ marginBottom: 8, borderBottom: '1px dashed #222', paddingBottom: 8 }}>
                  <div><strong>ts:</strong> {row?.timestamp}</div>
                  <div><strong>tool:</strong> {row?.tool}</div>
                  <div><strong>workflow_id:</strong> {row?.workflow_id || '-'}</div>
                  <div><strong>args:</strong> <pre style={{ margin: 0 }}>{JSON.stringify(row?.args ?? {}, null, 2)}</pre></div>
                </div>
              ))}
            </div>
          </div>

          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, overflow: 'hidden', background: '#ffffff' }}>
            <div style={{ padding: '8px 12px', background: '#f3f4f6', color: '#111827', fontWeight: 600 }}>Agent Activity</div>
            <div style={{ maxHeight: 220, overflowY: 'auto', fontFamily: 'monospace', fontSize: 12, background: '#ffffff', color: '#374151', padding: 12 }}>
              {agentActivity.length === 0 ? (
                <div style={{ color: '#6b7280' }}>No recent agent activity</div>
              ) : agentActivity.map((a, i) => (
                <div key={i} style={{ marginBottom: 8, borderBottom: '1px dashed #ddd', paddingBottom: 6 }}>
                  <div><strong>ts:</strong> {a.ts}</div>
                  <div><strong>agent:</strong> {a.agent}</div>
                  <div><strong>op:</strong> {a.op}</div>
                  <div><strong>status:</strong> {a.status}</div>
                  {a.workflow_id ? <div><strong>workflow_id:</strong> {a.workflow_id}</div> : null}
                  {a.request_id ? <div><strong>request_id:</strong> {a.request_id}</div> : null}
                </div>
              ))}
            </div>
          </div>

          {sessionId && (
            <div style={{ border: '1px solid #333', borderRadius: 8, overflow: 'hidden' }}>
              <div style={{ padding: '8px 12px', background: '#111', color: '#fff', fontWeight: 600 }}>Session Controls</div>
              <div style={{ padding: 12, background: '#0b0b0b', color: '#e5e7eb' }}>
                <div style={{ fontSize: 12, color: '#9ca3af', marginBottom: 8 }}>Session ID: {sessionId}</div>
                <button
                  onClick={async () => {
                    try {
                      const info = await orchestratorApi.getOrchestratorChatSession(sessionId);
                      if (info?.success) {
                        const tail = Array.isArray(info.summary?.execution_history_tail) ? info.summary.execution_history_tail : [];
                        setExecHistoryTail(tail);
                      }
                    } catch {}
                  }}
                  style={{ padding: '6px 10px', background: '#374151', color: '#fff', border: 'none', borderRadius: 6 }}
                >
                  Refresh Session Summary
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
