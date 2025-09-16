import React, { useEffect, useState } from 'react';

export default function MCPToolsPanel({ orchestratorApi }) {
  const [tools, setTools] = useState([]);
  const [toolsFull, setToolsFull] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [toolName, setToolName] = useState('');
  const [argsJson, setArgsJson] = useState('{}');
  const [response, setResponse] = useState(null);

  const refreshTools = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await orchestratorApi.request('/api/orchestrator/agent/execute', {
        method: 'POST',
        body: JSON.stringify({ agent_name: 'mcp_agent', command: 'list_tools_full', parameters: {} })
      });
      if (res && res.success !== false && res.tools) {
        // res.tools is a list of {name, description, parameters, required}
        setTools(res.tools.map(t => t.name));
        setToolsFull(res.tools);
      } else {
        setError(res.error || 'Failed to list tools');
      }
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refreshTools(); }, []);

  const selectedSchema = toolsFull.find(t => t.name === toolName);
  const [useJson, setUseJson] = useState(false);

  const [builtArgs, setBuiltArgs] = useState({});

  useEffect(() => {
    // Reset built args when tool changes
    setBuiltArgs({});
    setArgsJson('{}');
  }, [toolName]);

  const onBuiltChange = (k, v) => {
    setBuiltArgs(prev => ({ ...prev, [k]: v }));
  };

  const runTool = async () => {
    setResponse(null);
    setError(null);
    try {
      let args = {};
      if (useJson || !selectedSchema) {
        try { args = JSON.parse(argsJson || '{}'); } catch (e) { setError('Invalid JSON'); return; }
      } else {
        args = builtArgs || {};
      }
      const res = await orchestratorApi.request('/api/orchestrator/agent/execute', {
        method: 'POST',
        body: JSON.stringify({ agent_name: 'mcp_agent', command: 'use_tool', parameters: { tool_name: toolName, arguments: args } })
      });
      setResponse(res);
      if (res && res.success === false) setError(res.error || 'Tool call failed');
    } catch (e) {
      setError(e.message || String(e));
    }
  };

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">MCP Tools</h3>
        <button onClick={refreshTools} className="px-3 py-1 bg-blue-600 text-white rounded">Refresh</button>
      </div>
      {loading && <div className="text-gray-500">Loading tools…</div>}
      {error && <div className="text-red-600 text-sm">{error}</div>}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Available Tools</label>
        <div className="flex gap-2 flex-wrap text-sm">
          {tools.map(t => (
            <button key={t} onClick={()=>setToolName(t)} className={`px-2 py-1 rounded border ${toolName===t?'bg-indigo-600 text-white border-indigo-700':'bg-gray-50'}`}>{t}</button>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Selected Tool</label>
          <input value={toolName} onChange={(e)=>setToolName(e.target.value)} className="w-full border rounded px-2 py-1" placeholder="tool_name" />
        </div>
        <div className="flex items-end gap-2">
          <label className="text-sm text-gray-700">Use JSON editor</label>
          <input type="checkbox" checked={useJson} onChange={(e)=>setUseJson(e.target.checked)} />
        </div>
      </div>
      {!useJson && selectedSchema && (
        <div className="border rounded p-3">
          <h4 className="font-medium text-gray-900 mb-2">Arguments</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {Object.entries(selectedSchema.parameters || {}).map(([key, spec]) => {
              const t = spec.type || 'string';
              const req = (selectedSchema.required || []).includes(key);
              const label = `${key}${req ? ' *' : ''}`;
              if (t === 'boolean') {
                return (
                  <label key={key} className="flex items-center gap-2 text-sm text-gray-700">
                    <input type="checkbox" checked={!!builtArgs[key]} onChange={(e)=>onBuiltChange(key, e.target.checked)} />
                    <span>{label}</span>
                  </label>
                );
              }
              if (t === 'number' || t === 'integer') {
                return (
                  <div key={key}>
                    <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
                    <input type="number" value={builtArgs[key] ?? ''} onChange={(e)=>onBuiltChange(key, e.target.value === '' ? '' : Number(e.target.value))} className="w-full border rounded px-2 py-1" />
                  </div>
                );
              }
              if (t === 'array' || t === 'object') {
                return (
                  <div key={key}>
                    <label className="block text-sm font-medium text-gray-700 mb-1">{label} (JSON)</label>
                    <textarea rows={3} value={builtArgs[key] ? JSON.stringify(builtArgs[key]) : ''} onChange={(e)=>{
                      try { onBuiltChange(key, JSON.parse(e.target.value || 'null')); } catch { onBuiltChange(key, e.target.value); }
                    }} className="w-full border rounded px-2 py-1" />
                  </div>
                );
              }
              // string
              return (
                <div key={key}>
                  <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
                  <input type="text" value={builtArgs[key] ?? ''} onChange={(e)=>onBuiltChange(key, e.target.value)} className="w-full border rounded px-2 py-1" />
                </div>
              );
            })}
          </div>
        </div>
      )}
      {(useJson || !selectedSchema) && (
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Arguments (JSON)</label>
          <textarea value={argsJson} onChange={(e)=>setArgsJson(e.target.value)} rows={3} className="w-full border rounded px-2 py-1" placeholder='{"arg":"value"}' />
        </div>
      )}
      <div>
        <button onClick={runTool} className="px-4 py-2 bg-green-600 text-white rounded">Run Tool</button>
      </div>
      {response && (
        <div className="mt-3">
          <h4 className="font-medium text-gray-900 mb-2">Response</h4>
          <pre className="text-sm bg-gray-50 p-3 rounded overflow-auto max-h-80">{JSON.stringify(response, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
