import React, { useEffect, useMemo, useState } from 'react';
import { Database, RefreshCcw, Play, Table as TableIcon, FileText } from 'lucide-react';
import orchestratorApi from '../../services/orchestratorApi';

const DEFAULT_DBS = [
  {
    label: 'API Rate Manager',
    path: '/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor/data/api_rate_manager.db'
  },
  {
    label: 'System',
    path: '/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor/data/system.db'
  },
  {
    label: 'Test Rebalance Service',
    path: '/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor/data/test_rebalance_service.db'
  },
  {
    label: 'Test Rebalance Rules 2',
    path: '/media/gsmith/Root/Users/gmsmi/Desktop/crypto/Bittensor/pythonSubTensor/data/test_tmp_rebalance_rules2.db'
  }
];

const PrettyJson = ({ data }) => (
  <pre className="text-xs bg-gray-50 border rounded p-2 overflow-auto max-h-64">
    {JSON.stringify(data, null, 2)}
  </pre>
);

const DataTable = ({ rows }) => {
  if (!rows || rows.length === 0) {
    return <div className="text-sm text-gray-500">No rows</div>;
  }
  const cols = Object.keys(rows[0]);
  return (
    <div className="border rounded overflow-auto">
      <table className="min-w-full text-sm">
        <thead className="bg-gray-100 sticky top-0">
          <tr>
            {cols.map(c => (
              <th key={c} className="text-left px-3 py-2 border-b font-medium text-gray-700">{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={i % 2 ? 'bg-white' : 'bg-gray-50'}>
              {cols.map(c => (
                <td key={c} className="px-3 py-2 border-b whitespace-nowrap">{String(r[c] ?? '')}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

const DatabaseExplorer = ({
  databases = DEFAULT_DBS
}) => {
  const [selectedDb, setSelectedDb] = useState(databases[0]?.path || '');
  const [tables, setTables] = useState([]);
  const [loadingTables, setLoadingTables] = useState(false);
  const [selectedTable, setSelectedTable] = useState('');
  const [schema, setSchema] = useState(null);
  const [sql, setSql] = useState('');
  const [limit, setLimit] = useState(50);
  const [queryResult, setQueryResult] = useState({ success: false, rows: [], error: '' });
  const [running, setRunning] = useState(false);

  const dbLabel = useMemo(() => databases.find(d => d.path === selectedDb)?.label || 'Custom', [databases, selectedDb]);

  const loadTables = async () => {
    if (!selectedDb) return;
    setLoadingTables(true);
    try {
      const res = await orchestratorApi.request(`/api/db/tables?db_path=${encodeURIComponent(selectedDb)}`);
      if (res?.success) {
        setTables(res.tables || []);
      } else {
        setTables([]);
      }
    } finally {
      setLoadingTables(false);
    }
  };

  const loadSchema = async (table) => {
    if (!selectedDb || !table) return;
    try {
      const res = await orchestratorApi.request(`/api/db/describe?db_path=${encodeURIComponent(selectedDb)}&table=${encodeURIComponent(table)}`);
      if (res?.success) {
        setSchema(res);
      } else {
        setSchema(null);
      }
    } catch (_) {
      setSchema(null);
    }
  };

  const runQuery = async () => {
    if (!sql.trim()) return;
    setRunning(true);
    setQueryResult({ success: false, rows: [], error: '' });
    try {
      const res = await orchestratorApi.request('/api/db/query', {
        method: 'POST',
        body: JSON.stringify({ db_path: selectedDb, sql, limit: Number(limit) || undefined })
      });
      if (res?.success) {
        setQueryResult({ success: true, rows: res.rows || [], error: '' });
      } else {
        setQueryResult({ success: false, rows: [], error: res?.error || 'Query failed' });
      }
    } catch (e) {
      setQueryResult({ success: false, rows: [], error: e.message || 'Query failed' });
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    // When DB changes, refresh tables, clear state
    setTables([]);
    setSelectedTable('');
    setSchema(null);
    setQueryResult({ success: false, rows: [], error: '' });
    loadTables();
  }, [selectedDb]);

  useEffect(() => {
    if (!selectedTable) return;
    setSql(`SELECT * FROM ${selectedTable} LIMIT ${limit}`);
    loadSchema(selectedTable);
  }, [selectedTable]);

  return (
    <div className="space-y-4 p-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Database className="w-5 h-5 text-indigo-600" />
          <h2 className="text-lg font-semibold text-gray-900">Database Explorer</h2>
          <span className="text-sm text-gray-600">({dbLabel})</span>
        </div>
        <button
          onClick={loadTables}
          className="flex items-center gap-2 px-3 py-1.5 text-sm rounded bg-gray-100 hover:bg-gray-200"
          disabled={loadingTables}
        >
          <RefreshCcw className={`w-4 h-4 ${loadingTables ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      {/* DB Selector */}
      <div className="bg-white rounded border p-3">
        <label className="text-xs text-gray-600">Select Database</label>
        <div className="flex gap-2 mt-1">
          <select
            value={selectedDb}
            onChange={(e) => setSelectedDb(e.target.value)}
            className="border rounded px-2 py-1 flex-1"
          >
            {databases.map(db => (
              <option key={db.path} value={db.path}>{db.label} – {db.path}</option>
            ))}
          </select>
          {/* Allow custom path entry in future if needed */}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Tables list */}
        <div className="bg-white rounded border p-3">
          <div className="flex items-center gap-2 mb-2">
            <TableIcon className="w-4 h-4 text-gray-700" />
            <h3 className="font-medium">Tables</h3>
            <span className="ml-auto text-xs text-gray-500">{tables.length}</span>
          </div>
          <div className="max-h-80 overflow-auto divide-y">
            {loadingTables && <div className="text-sm text-gray-500 p-2">Loading…</div>}
            {!loadingTables && tables.length === 0 && (
              <div className="text-sm text-gray-500 p-2">No tables found</div>
            )}
            {!loadingTables && tables.map(t => (
              <button
                key={t}
                className={`w-full text-left px-2 py-1 text-sm hover:bg-gray-100 ${selectedTable === t ? 'bg-indigo-50 text-indigo-700' : ''}`}
                onClick={() => setSelectedTable(t)}
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        {/* Schema + Query builder */}
        <div className="bg-white rounded border p-3 lg:col-span-2 space-y-3">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-gray-700" />
            <h3 className="font-medium">Schema & Query</h3>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <div className="text-xs text-gray-600 mb-1">Table Schema</div>
              {schema ? (
                <PrettyJson data={schema} />
              ) : (
                <div className="text-sm text-gray-500">Select a table to view schema</div>
              )}
            </div>
            <div>
              <div className="text-xs text-gray-600 mb-1">SQL (SELECT only)</div>
              <textarea
                className="w-full border rounded p-2 text-sm h-32"
                value={sql}
                onChange={(e) => setSql(e.target.value)}
                placeholder="SELECT * FROM my_table LIMIT 50"
              />
              <div className="flex items-center gap-2 mt-2">
                <label className="text-xs text-gray-600">Limit</label>
                <input
                  className="w-20 border rounded px-2 py-1 text-sm"
                  value={limit}
                  onChange={(e) => setLimit(e.target.value)}
                />
                <button
                  onClick={runQuery}
                  disabled={running || !sql.trim()}
                  className={`ml-auto flex items-center gap-2 px-3 py-1.5 text-sm rounded text-white ${running ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}
                >
                  <Play className="w-4 h-4" /> Run
                </button>
              </div>
            </div>
          </div>

          <div>
            <div className="text-xs text-gray-600 mb-1">Results</div>
            {!queryResult.success && queryResult.error && (
              <div className="text-sm text-red-600">{queryResult.error}</div>
            )}
            {queryResult.success ? (
              <DataTable rows={queryResult.rows} />
            ) : (
              <div className="text-sm text-gray-500">Run a query to see results</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default DatabaseExplorer;
