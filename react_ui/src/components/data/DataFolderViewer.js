
import React, { useState, useEffect } from 'react';
import { listDataFolders, getFolderContents, getFileContent } from '../../services/orchestratorApi';

const DataFolderViewer = () => {
  const [folders, setFolders] = useState([]);
  const [selectedFolder, setSelectedFolder] = useState(null);
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileContent, setFileContent] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchFolders = async () => {
      try {
        setLoading(true);
        const data = await listDataFolders();
        setFolders(data);
      } catch (err) {
        setError(err.message || 'Failed to fetch folders');
      } finally {
        setLoading(false);
      }
    };
    fetchFolders();
  }, []);

  const handleFolderClick = async (folderPath) => {
    try {
      setLoading(true);
      setSelectedFolder(folderPath);
      const data = await getFolderContents(folderPath);
      setFiles(data);
      setSelectedFile(null);
      setFileContent('');
    } catch (err) {
      setError(err.message || 'Failed to fetch folder contents');
    } finally {
      setLoading(false);
    }
  };

  const handleFileClick = async (filePath) => {
    try {
      setLoading(true);
      setSelectedFile(filePath);
      const data = await getFileContent(filePath);
      setFileContent(data);
    } catch (err) {
      setError(err.message || 'Failed to fetch file content');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Data Viewer</h2>
      {error && <div className="text-red-500">Error: {error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <h3 className="font-semibold">Folders</h3>
          <ul>
            {folders.map(folder => (
              <li key={folder} onClick={() => handleFolderClick(folder)} className="cursor-pointer hover:bg-gray-200 p-1 rounded">{folder}</li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="font-semibold">Files in {selectedFolder}</h3>
          {selectedFolder && <ul>
            {files.map(file => (
              <li key={file} onClick={() => handleFileClick(file)} className="cursor-pointer hover:bg-gray-200 p-1 rounded">{file}</li>
            ))}
          </ul>}
        </div>
        <div>
          <h3 className="font-semibold">Content of {selectedFile}</h3>
          {selectedFile && <pre className="bg-gray-100 p-2 rounded">{fileContent}</pre>}
        </div>
      </div>
      {loading && <div>Loading...</div>}
    </div>
  );
};

export default DataFolderViewer;
