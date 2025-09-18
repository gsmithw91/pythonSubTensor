import React, { useState, useEffect } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import SubnetIcon from '../common/SubnetIcon';

const DataFolderViewer = ({ onSelectFile = null, compact = false }) => {
  const [folderData, setFolderData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileDetails, setFileDetails] = useState(null);
  const [loadingFile, setLoadingFile] = useState(false);
  const [expandedFolders, setExpandedFolders] = useState(new Set(['root']));

  useEffect(() => {
    loadFolderContents();
  }, []);

  const loadFolderContents = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await orchestratorApi.getDataFolderContents();
      // Prefer standardized frontend payload if present
      const frontend = response.frontend || (response.data && response.data.frontend);
      if (frontend && frontend.output_type === 'data_folder_contents') {
        const d = frontend.data || {};
        setFolderData({
          summary: {
            total_files: d.total_files || response.data?.total_files,
            total_size_human: d.total_size_human || response.data?.total_size_human,
            file_types: d.file_type_counts || response.data?.file_type_counts
          },
          folder_structure: response.data?.folder_structure
        });
      } else {
        setFolderData(response.data);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadFileDetails = async (filePath) => {
    try {
      setLoadingFile(true);
      setSelectedFile(filePath);
      if (onSelectFile) {
        try { onSelectFile(filePath); } catch (e) { /* noop */ }
      }
      if (compact) {
        // In compact mode we don't fetch heavy preview details
        setLoadingFile(false);
        return;
      }
      const response = await orchestratorApi.getFileInfo(filePath);
      setFileDetails(response.data);
    } catch (err) {
      setError(`Failed to load file details: ${err.message}`);
      setFileDetails(null);
    } finally {
      setLoadingFile(false);
    }
  };

  const toggleFolder = (folderPath) => {
    const newExpanded = new Set(expandedFolders);
    if (newExpanded.has(folderPath)) {
      newExpanded.delete(folderPath);
    } else {
      newExpanded.add(folderPath);
    }
    setExpandedFolders(newExpanded);
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getFileIcon = (extension) => {
    switch (extension?.toLowerCase()) {
      case 'csv': return '📊';
      case 'json': return '📋';
      case 'md': return '📝';
      default: return '📄';
    }
  };

  const renderFileList = (files, folderPath = '') => {
    if (!files || files.length === 0) return null;

    return files.map((file, index) => (
      <div
        key={`${folderPath}-${index}`}
        className={`file-item ${selectedFile === file.path ? 'selected' : ''}`}
        onClick={() => loadFileDetails(file.path)}
      >
        <div className="file-info"> 
          <span className="file-icon" style={{display: 'flex', alignItems: 'center'}}>
            {(() => {
              const match = /subnet[_-]?(\d+)/i.exec(file.name) || /subnet[_-]?(\d+)/i.exec(file.path);
              if (match) {
                const id = parseInt(match[1], 10);
                return <SubnetIcon netuid={id} size={20} />;
              }
              return getFileIcon(file.extension);
            })()}
          </span>
          <span className="file-name" title={`${file.path}`}>{file.name}</span>
          <span className="file-size">{file.size_human}</span>
          <span className="file-modified">
            {new Date(file.modified).toLocaleDateString()}
          </span>
        </div>
      </div>
    ));
  };

  const renderFolderStructure = () => {
    if (!folderData?.folder_structure) return null;

    return Object.entries(folderData.folder_structure).map(([folderPath, files]) => {
      const isExpanded = expandedFolders.has(folderPath);
      const folderName = folderPath === 'root' ? 'Data Root' : folderPath;

      return (
        <div key={folderPath} className="folder-section">
          <div 
            className="folder-header"
            onClick={() => toggleFolder(folderPath)}
          >
            <span className="folder-icon">
              {isExpanded ? '📂' : '📁'}
            </span>
            <span className="folder-name">{folderName}</span>
            <span className="file-count">({files?.length || 0} files)</span>
          </div>
          {isExpanded && (
            <div className="folder-contents">
              {renderFileList(files, folderPath)}
            </div>
          )}
        </div>
      );
    });
  };

  if (loading) {
    return (
      <div className="data-folder-viewer">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading data folder contents...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="data-folder-viewer">
        <div className="error-container">
          <h3>❌ Error Loading Data Folder</h3>
          <p>{error}</p>
          <button onClick={loadFolderContents} className="retry-button">
            🔄 Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="data-folder-viewer">
      <div className="data-folder-header">
        <h2>📁 Data Folder Contents</h2>
        <button onClick={loadFolderContents} className="refresh-button">
          🔄 Refresh
        </button>
      </div>

      <div className="data-folder-summary">
        <div className="summary-stats">
          <div className="stat-item">
            <span className="stat-label">Total Files:</span>
            <span className="stat-value">{folderData?.summary?.total_files || 0}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Total Size:</span>
            <span className="stat-value">{folderData?.summary?.total_size_human || '0 B'}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">File Types:</span>
            <span className="stat-value">
              {Object.entries(folderData?.summary?.file_types || {}).map(([type, count]) => 
                `${type.toUpperCase()}: ${count}`
              ).join(', ')}
            </span>
          </div>
        </div>
      </div>

      <div className="data-folder-content">
        <div className="folder-tree">
          <h3>📂 Folder Structure</h3>
          {renderFolderStructure()}
        </div>

        {!compact && selectedFile && (
          <div className="file-details">
            <h3>📄 File Details</h3>
            {loadingFile ? (
              <div className="loading-container">
                <div className="loading-spinner"></div>
                <p>Loading file details...</p>
              </div>
            ) : fileDetails ? (
              <div className="file-details-content">
                <div className="file-metadata">
                  <h4>File Information</h4>
                  <div className="metadata-grid">
                    <div className="metadata-item">
                      <span className="metadata-label">Path:</span>
                      <span className="metadata-value">{fileDetails.file_info?.path}</span>
                    </div>
                    <div className="metadata-item">
                      <span className="metadata-label">Type:</span>
                      <span className="metadata-value">{fileDetails.file_info?.type?.toUpperCase()}</span>
                    </div>
                    <div className="metadata-item">
                      <span className="metadata-label">Size:</span>
                      <span className="metadata-value">{fileDetails.file_info?.size_human}</span>
                    </div>
                    <div className="metadata-item">
                      <span className="metadata-label">Modified:</span>
                      <span className="metadata-value">
                        {new Date(fileDetails.file_info?.modified).toLocaleString()}
                      </span>
                    </div>
                  </div>
                </div>

                {fileDetails.content_preview && (
                  <div className="content-preview">
                    <h4>Content Preview</h4>
                    {fileDetails.content_preview.columns?.length > 0 && (
                      <div className="columns-info">
                        <span className="preview-label">Columns ({fileDetails.content_preview.columns.length}):</span>
                        <div className="columns-list">
                          {fileDetails.content_preview.columns.map((col, index) => (
                            <span key={index} className="column-tag">{col}</span>
                          ))}
                        </div>
                      </div>
                    )}
                    
                    {fileDetails.content_preview.row_count > 0 && (
                      <div className="row-info">
                        <span className="preview-label">Rows:</span>
                        <span className="preview-value">{fileDetails.content_preview.row_count}</span>
                      </div>
                    )}

                    {fileDetails.content_preview.sample_data?.length > 0 && (
                      <div className="sample-data">
                        <span className="preview-label">Sample Data:</span>
                        <div className="data-table">
                          <table>
                            <thead>
                              <tr>
                                {fileDetails.content_preview.columns?.map((col, index) => (
                                  <th key={index}>{col}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {fileDetails.content_preview.sample_data.slice(0, 5).map((row, index) => (
                                <tr key={index}>
                                  {Object.values(row).map((value, cellIndex) => (
                                    <td key={cellIndex}>{String(value)}</td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ) : (
              <p>No file details available</p>
            )}
          </div>
        )}
      </div>

      <style>{`
        .data-folder-viewer {
          padding: 20px;
          max-width: 1200px;
          margin: 0 auto;
        }

        .data-folder-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 20px;
          padding-bottom: 10px;
          border-bottom: 2px solid #e0e0e0;
        }

        .data-folder-header h2 {
          margin: 0;
          color: #333;
        }

        .refresh-button, .retry-button {
          padding: 8px 16px;
          background: #007bff;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 14px;
        }

        .refresh-button:hover, .retry-button:hover {
          background: #0056b3;
        }

        .data-folder-summary {
          background: #f8f9fa;
          padding: 15px;
          border-radius: 8px;
          margin-bottom: 20px;
        }

        .summary-stats {
          display: flex;
          gap: 30px;
          flex-wrap: wrap;
        }

        .stat-item {
          display: flex;
          flex-direction: column;
          gap: 4px;
        }

        .stat-label {
          font-size: 12px;
          color: #666;
          font-weight: 500;
        }

        .stat-value {
          font-size: 16px;
          font-weight: bold;
          color: #333;
        }

        .data-folder-content {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 20px;
        }

        .folder-tree, .file-details {
          background: white;
          border: 1px solid #e0e0e0;
          border-radius: 8px;
          padding: 15px;
          max-height: 600px;
          overflow-y: auto;
        }

        .folder-tree h3, .file-details h3 {
          margin-top: 0;
          margin-bottom: 15px;
          color: #333;
        }

        .folder-section {
          margin-bottom: 15px;
        }

        .folder-header {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px;
          background: #f1f3f4;
          border-radius: 4px;
          cursor: pointer;
          user-select: none;
        }

        .folder-header:hover {
          background: #e8eaed;
        }

        .folder-name {
          font-weight: 500;
          flex: 1;
        }

        .file-count {
          font-size: 12px;
          color: #666;
        }

        .folder-contents {
          margin-left: 20px;
          margin-top: 8px;
        }

        .file-item {
          padding: 8px;
          border-radius: 4px;
          cursor: pointer;
          margin-bottom: 4px;
        }

        .file-item:hover {
          background: #f0f0f0;
        }

        .file-item.selected {
          background: #e3f2fd;
          border-left: 3px solid #2196f3;
        }

        .file-info {
          display: grid;
          grid-template-columns: 30px 1fr auto auto;
          gap: 10px;
          align-items: center;
        }

        .file-name {
          font-weight: 500;
          white-space: normal;
          word-break: break-all;
          overflow-wrap: anywhere;
        }

        .file-size, .file-modified {
          font-size: 12px;
          color: #666;
        }

        .file-details-content {
          display: flex;
          flex-direction: column;
          gap: 20px;
        }

        .metadata-grid {
          display: grid;
          grid-template-columns: 1fr 2fr;
          gap: 8px;
          margin-top: 10px;
        }

        .metadata-item {
          display: contents;
        }

        .metadata-label {
          font-weight: 500;
          color: #666;
        }

        .metadata-value {
          color: #333;
        }

        .columns-list {
          display: flex;
          flex-wrap: wrap;
          gap: 4px;
          margin-top: 8px;
        }

        .column-tag {
          background: #e1f5fe;
          color: #01579b;
          padding: 2px 6px;
          border-radius: 12px;
          font-size: 11px;
          font-weight: 500;
        }

        .preview-label {
          font-weight: 500;
          color: #666;
          margin-bottom: 8px;
          display: block;
        }

        .preview-value {
          color: #333;
          font-weight: 500;
        }

        .data-table {
          margin-top: 10px;
          overflow-x: auto;
        }

        .data-table table {
          width: 100%;
          border-collapse: collapse;
          font-size: 12px;
        }

        .data-table th, .data-table td {
          padding: 6px 8px;
          border: 1px solid #e0e0e0;
          text-align: left;
        }

        .data-table th {
          background: #f5f5f5;
          font-weight: 500;
        }

        .loading-container {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 10px;
          padding: 40px;
        }

        .loading-spinner {
          width: 40px;
          height: 40px;
          border: 4px solid #f3f3f3;
          border-top: 4px solid #007bff;
          border-radius: 50%;
          animation: spin 1s linear infinite;
        }

        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }

        .error-container {
          text-align: center;
          padding: 40px;
        }

        .error-container h3 {
          color: #dc3545;
          margin-bottom: 10px;
        }

        @media (max-width: 768px) {
          .data-folder-viewer { padding: 12px; }
          .data-folder-header { flex-direction: column; align-items: flex-start; gap: 8px; }
          .data-folder-content { grid-template-columns: 1fr; }
          .summary-stats { flex-direction: column; gap: 12px; }
          .folder-contents { margin-left: 10px; }
          .file-info { grid-template-columns: 24px 1fr; row-gap: 4px; }
          .file-size, .file-modified { display: none; }
        }
      `}</style>
    </div>
  );
};

export default DataFolderViewer;
