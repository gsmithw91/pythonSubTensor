
import React, { useState, useEffect } from 'react';
import { getAgentInfo, getActiveWorkflows, executeAgentCommand, executeWorkflow } from '../../services/orchestratorApi';

const AgentWorkflowPanel = () => {
  const [agents, setAgents] = useState([]);
  const [workflows, setWorkflows] = useState([]);
  const [selectedAgent, setSelectedAgent] = useState('');
  const [selectedWorkflow, setSelectedWorkflow] = useState('');
  const [task, setTask] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const [agentsInfo, workflowsResp] = await Promise.all([
          getAgentInfo({}),
          getActiveWorkflows()
        ]);

        // Normalize agents list
        const rawAgents = agentsInfo?.agents || agentsInfo?.data?.agents || agentsInfo || [];
        const normalizedAgents = Array.isArray(rawAgents)
          ? rawAgents.map((a) => ({ id: a?.id || a?.name || a?.agent_name, name: a?.name || a?.agent_name || a?.id }))
          : Object.entries(rawAgents).map(([key, val]) => ({ id: key, name: val?.name || key }));
        setAgents(normalizedAgents);

        // Normalize workflows list
        const rawWorkflows = workflowsResp?.workflows || workflowsResp?.data?.workflows || workflowsResp || [];
        const normalizedWorkflows = Array.isArray(rawWorkflows)
          ? rawWorkflows.map((w) => ({ id: w?.id || w?.workflow_id || w?.name, name: w?.name || w?.id || w?.workflow_id }))
          : Object.entries(rawWorkflows).map(([key, val]) => ({ id: key, name: val?.name || key }));
        setWorkflows(normalizedWorkflows);

        if (normalizedAgents.length > 0) setSelectedAgent(normalizedAgents[0].id);
        if (normalizedWorkflows.length > 0) setSelectedWorkflow(normalizedWorkflows[0].id);
        setError(null);
      } catch (err) {
        setError(err.message || 'Failed to fetch data');
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const handleRun = async () => {
    try {
      setLoading(true);
      let runResult;
      if (selectedAgent) {
        runResult = await executeAgentCommand({
          agent_name: selectedAgent,
          command: 'execute_task',
          parameters: { task }
        });
      } else if (selectedWorkflow) {
        runResult = await executeWorkflow({ workflow_id: selectedWorkflow, input: { task } });
      }
      setResult(runResult);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to run');
    } finally {
      setLoading(false);
    }
  };

  if (loading && !result) return <div>Loading...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Agent & Workflow Panel</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <div className="mb-4">
          <label className="block font-semibold">Run Agent or Workflow:</label>
          <select onChange={(e) => { setSelectedAgent(e.target.value); setSelectedWorkflow(''); }} value={selectedAgent} className="border p-2 rounded w-full mb-2">
            <option value="">Select an Agent</option>
            {agents.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
          <select onChange={(e) => { setSelectedWorkflow(e.target.value); setSelectedAgent(''); }} value={selectedWorkflow} className="border p-2 rounded w-full mb-2">
            <option value="">Select a Workflow</option>
            {workflows.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
          </select>
        </div>
        <textarea value={task} onChange={(e) => setTask(e.target.value)} placeholder="Enter task..." className="border p-2 rounded w-full mb-2" />
        <button onClick={handleRun} className="bg-blue-500 text-white px-3 py-1 rounded hover:bg-blue-600">Run</button>
        {result && <div className="mt-4 bg-gray-100 p-2 rounded"><pre>{JSON.stringify(result, null, 2)}</pre></div>}
      </div>
    </div>
  );
};

export default AgentWorkflowPanel;

