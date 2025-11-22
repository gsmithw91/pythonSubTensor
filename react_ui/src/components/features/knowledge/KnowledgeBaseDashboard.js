
import React, { useState, useEffect } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const KnowledgeBaseDashboard = () => {
  const [documents, setDocuments] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchDocuments();
  }, []);

  const fetchDocuments = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.getKnowledgeDocuments();
      setDocuments(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch documents');
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.searchKnowledge(searchQuery);
      setSearchResults(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to search documents');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <div>Loading...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Knowledge Base</h2>
      <div className="bg-white p-4 rounded-lg shadow-md mb-4">
        <h3 className="text-lg font-semibold">Search</h3>
        <div className="flex space-x-2">
          <input type="text" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} className="border p-2 rounded w-full" />
          <button onClick={handleSearch} className="bg-blue-500 text-white px-3 py-1 rounded hover:bg-blue-600">Search</button>
        </div>
        {searchResults.length > 0 && <pre className="bg-gray-100 p-2 rounded mt-2">{JSON.stringify(searchResults, null, 2)}</pre>}
      </div>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <h3 className="text-lg font-semibold">Documents</h3>
        <ul>
          {documents.map((doc) => (
            <li key={doc.id}>{doc.name}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default KnowledgeBaseDashboard;
