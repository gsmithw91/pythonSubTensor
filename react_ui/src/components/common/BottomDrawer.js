import React, { useState } from 'react';
import DataFolderViewer from './DataFolderViewer';
import StrategyPanel from './StrategyPanel';

const BottomDrawer = ({ onUseFileInChat, onUseStrategyInChat, onQuickEditStrategyInChat }) => {
  const [open, setOpen] = useState(false);
  const [activeTab, setActiveTab] = useState('files'); // 'files' | 'strategies'

  return (
    <>
      {/* Toggle button (FAB) */}
      <button
        onClick={() => setOpen(!open)}
        className={`fixed bottom-4 right-4 z-40 px-4 py-2 rounded-full shadow-lg transition-colors ${open ? 'bg-gray-700 text-white' : 'bg-blue-600 text-white hover:bg-blue-700'}`}
        title={open ? 'Close drawer' : 'Open files & strategies'}
      >
        {open ? 'Close' : 'Files & Strategies'}
      </button>

      {/* Drawer overlay */}
      {open && (
        <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
      )}

      {/* Drawer panel */}
      <div
        className={`fixed left-0 right-0 bottom-0 z-50 bg-white border-t border-gray-200 shadow-2xl transition-transform duration-300 ${open ? 'translate-y-0' : 'translate-y-full'}`}
        style={{ maxHeight: '70vh' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-4 py-3 border-b">
          <div className="flex items-center gap-2">
            <button
              className={`px-3 py-1 text-sm rounded ${activeTab === 'files' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-700'}`}
              onClick={() => setActiveTab('files')}
            >
              Files
            </button>
            <button
              className={`px-3 py-1 text-sm rounded ${activeTab === 'strategies' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-700'}`}
              onClick={() => setActiveTab('strategies')}
            >
              Strategies
            </button>
          </div>
          <button className="px-3 py-1 text-sm bg-gray-100 rounded hover:bg-gray-200" onClick={() => setOpen(false)}>Close</button>
        </div>
        <div className="p-4 overflow-y-auto" style={{ maxHeight: 'calc(70vh - 52px)' }}>
          {activeTab === 'files' ? (
            <DataFolderViewer compact onSelectFile={(path) => onUseFileInChat && onUseFileInChat(path)} />
          ) : (
            <StrategyPanel
              onUseInChat={(filePath) => onUseStrategyInChat && onUseStrategyInChat(filePath)}
              onQuickEditInChat={(filePath, edit) => onQuickEditStrategyInChat && onQuickEditStrategyInChat(filePath, edit)}
            />
          )}
        </div>
      </div>
    </>
  );
};

export default BottomDrawer;

