import React, { useState } from 'react';

function IssueRow({ issue }) {
  return (
    <div className="border rounded p-3 bg-white">
      <div className="flex justify-between items-center">
        <div className="text-sm font-medium text-gray-800">[{issue.level || '-'}] {issue.message}</div>
        <div className="text-xs text-gray-500">x{issue.count || 1}</div>
      </div>
      {issue.suggestion && (
        <div className="mt-1 text-xs text-amber-700">Suggestion: {issue.suggestion}</div>
      )}
      {issue.files && issue.files.length > 0 && (
        <div className="mt-1 text-xs text-gray-500 truncate">Files: {issue.files.slice(0,2).join(', ')}</div>
      )}
    </div>
  );
}

const LogsPanel = ({ orchestratorApi }) => {
  const [lookback, setLookback] = useState(180);
  const [pattern, setPattern] = useState('ERROR|Exception|Failed to start');
  const [loading, setLoading] = useState(false);
  const [issues, setIssues] = useState([]);
  const [matches, setMatches] = useState([]);
  const [summary, setSummary] = useState('');
  const [error, setError] = useState('');

  const runRecent = async () => {
    setLoading(true);
    try {
      setError('');
      const res = await orchestratorApi.executeAgentCommand({
        agent_name: 'logs_agent',
        command: 'recent_errors',
        parameters: { lookback_minutes: parseInt(lookback) || 180 }
      });
      if (!res || res.success === false) throw new Error(res?.error || 'Request failed');
      const raw = res?.data?.raw_result || {};
      setIssues(raw.issues || []);
      setSummary(res?.message || '');
    } catch (e) {
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  const runStartup = async () => {
    setLoading(true);
    try {
      setError('');
      const res = await orchestratorApi.executeAgentCommand({
        agent_name: 'logs_agent',
        command: 'startup_issues',
        parameters: { lookback_minutes: parseInt(lookback) || 180 }
      });
      if (!res || res.success === false) throw new Error(res?.error || 'Request failed');
      const raw = res?.data?.raw_result || {};
      // Convert startup issues to issues list shape
      const conv = (raw.issues || []).map(it => ({
        level: 'ERROR',
        message: it.message,
        count: 1,
        files: [it.file],
        suggestion: it.suggestion
      }));
      setIssues(conv);
      setSummary(res?.message || '');
    } catch (e) {
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  const runSearch = async () => {
    setLoading(true);
    try {
      setError('');
      const res = await orchestratorApi.executeAgentCommand({
        agent_name: 'logs_agent',
        command: 'search',
        parameters: { pattern, case_insensitive: true }
      });
      if (!res || res.success === false) throw new Error(res?.error || 'Request failed');
      const raw = res?.data?.raw_result || {};
      setMatches(raw.matches || []);
      setSummary(res?.message || '');
    } catch (e) {
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded shadow p-4">
        <h3 className="text-lg font-semibold text-gray-900">Logs Explorer</h3>
        <p className="text-sm text-gray-600">Summarize errors/warnings and search across logs/</p>
        <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-gray-600">Lookback (minutes)</label>
            <input className="w-full border rounded px-2 py-1" value={lookback} onChange={e=>setLookback(e.target.value)} />
          </div>
          <div className="md:col-span-2">
            <label className="text-xs text-gray-600">Search Pattern (regex)</label>
            <input className="w-full border rounded px-2 py-1" value={pattern} onChange={e=>setPattern(e.target.value)} />
          </div>
        </div>
        <div className="mt-3 flex gap-2">
          <button onClick={runRecent} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}>Recent Issues</button>
          <button onClick={runStartup} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-amber-600 hover:bg-amber-700'}`}>Startup Issues</button>
          <button onClick={runSearch} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-indigo-600 hover:bg-indigo-700'}`}>Search</button>
        </div>
        {error && (
          <div className="mt-2 text-sm text-red-600">{String(error)}</div>
        )}
        {summary && !error && (
          <div className="mt-2 text-sm text-gray-700">{summary}</div>
        )}
      </div>

      {issues && issues.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-md font-semibold text-gray-900">Issues</h4>
          {issues.slice(0, 50).map((it, idx) => (
            <IssueRow key={idx} issue={it} />
          ))}
        </div>
      )}

      {matches && matches.length > 0 && (
        <div className="bg-white rounded shadow p-3">
          <h4 className="text-md font-semibold text-gray-900 mb-2">Search Matches ({matches.length})</h4>
          <div className="space-y-2 max-h-80 overflow-auto">
            {matches.slice(0, 200).map((m, idx) => (
              <div key={idx} className="text-xs text-gray-800">
                <span className="text-gray-500">{m.file}</span>: {m.line}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default LogsPanel;
