import React from 'react';
import { Bot, Send } from 'lucide-react';
import ChatMessage from './ChatMessage';

const ChatInterface = ({
  messages = [],
  inputMessage = '',
  setInputMessage = () => {},
  isConnected = false,
  handleKeyPress = () => {},
  sendMessage = () => {},
  executeCommand = () => {},
  copyCommand = () => {},
  selectedFilePath = null,
  setSelectedFilePath = () => {},
  quickActions = [],
  messagesEndRef = React.createRef()
}) => {
  return (
    <div className="bg-white rounded-lg shadow-lg flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4">
        {messages.length === 0 ? (
          <div className="text-center py-12">
            <Bot className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-600 mb-2">Multi-Agent Orchestrator</h3>
            <p className="text-gray-500">Send a message to start coordinating with AI agents</p>
          </div>
        ) : (
          messages.map((message) => (
            <ChatMessage 
              key={message.id} 
              message={message} 
              onExecuteCommand={executeCommand}
              onCopyCommand={copyCommand}
            />
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="border-t p-4">
        {/* Selected file quick actions */}
        {selectedFilePath && (
          <div className="mb-3 p-3 bg-gray-50 rounded border border-gray-200 flex items-center justify-between">
            <div className="text-sm text-gray-700">
              <span className="font-medium">Selected file:</span> {selectedFilePath}
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setInputMessage(`Load data/${selectedFilePath} and describe it`)}
                className="px-3 py-1 text-sm bg-purple-100 text-purple-700 rounded hover:bg-purple-200"
              >
                Describe (Analysis)
              </button>
              <button
                onClick={() => setInputMessage(`file info ${selectedFilePath}`)}
                className="px-3 py-1 text-sm bg-blue-100 text-blue-700 rounded hover:bg-blue-200"
              >
                Preview
              </button>
              <a
                href={`${window.location.origin}/api/data/download/${encodeURIComponent(selectedFilePath)}`}
                className="px-3 py-1 text-sm bg-green-100 text-green-700 rounded hover:bg-green-200"
              >
                Download
              </a>
            </div>
          </div>
        )}
        
        <div className="flex space-x-2">
          <textarea
            value={inputMessage}
            onChange={(e) => setInputMessage(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Ask me about portfolio management, strategy creation, or data analysis... Use 'workflow: name' for workflows or CLI commands."
            className="flex-1 p-3 border border-gray-300 rounded-lg resize-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            rows="2"
            disabled={!isConnected}
          />
          <button
            onClick={sendMessage}
            disabled={!isConnected || !inputMessage.trim()}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center space-x-2"
          >
            <Send className="w-4 h-4" />
            <span>Send</span>
          </button>
        </div>

        {/* Quick Actions */}
        <div className="mt-4">
          <p className="text-sm text-gray-600 mb-2">Quick Actions & Commands:</p>
          <div className="flex flex-wrap gap-2">
            {quickActions.map((action, index) => {
              const isWorkflow = action.startsWith('workflow:');
              const isCommand = action.includes('command') || action.includes('Execute');
              return (
                <button
                  key={index}
                  onClick={() => setInputMessage(action)}
                  className={`px-3 py-1 rounded-full text-sm transition-colors ${
                    isWorkflow ? 'bg-purple-100 text-purple-700 hover:bg-purple-200' :
                    isCommand ? 'bg-green-100 text-green-700 hover:bg-green-200' :
                    'bg-gray-100 text-gray-700 hover:bg-gray-200'
                  }`}
                >
                  {action}
                </button>
              );
            })}
          </div>
          <div className="mt-2 text-xs text-gray-500">
            💡 Tip: Use <code className="bg-gray-100 px-1 rounded">workflow: name</code> for workflows, 
            or describe what you want in natural language
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatInterface;
