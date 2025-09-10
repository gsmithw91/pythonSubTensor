import React, { useState } from 'react';
import SubnetIcon from './SubnetIcon';
import { User, Bot, ChevronDown, ChevronUp, AlertCircle, Terminal, Play, Copy, CheckCircle, Clock, Zap } from 'lucide-react';

const ChatMessage = ({ message, onExecuteCommand, onCopyCommand }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [copiedCommand, setCopiedCommand] = useState(null);
  const isUser = message.type === 'user';
  const isCommand = message.type === 'command';
  const isWorkflowResult = message.type === 'workflow_result';
  const hasStructuredData = message.structured && (
    message.structured.key_info?.length > 0 ||
    message.structured.actions?.length > 0 ||
    message.structured.recommendations?.length > 0 ||
    message.structured.tools_used?.length > 0 ||
    message.structured.commands?.length > 0 ||
    message.structured.workflow_steps?.length > 0 ||
    message.structured.output_type
  );

  const renderStrategySummaryInline = (frontend) => {
    if (!frontend || frontend.output_type !== 'strategy_summary') return null;
    const d = frontend.data || {};
    return (
      <div className="mt-3 p-3 bg-white rounded-lg border">
        <div className="flex items-center justify-between mb-1">
          <div className="text-sm font-semibold text-gray-800">Strategy Summary</div>
          <div className="text-xs text-gray-500">{d.strategy_id}</div>
        </div>
        <div className="text-xs text-gray-700 grid grid-cols-3 gap-2">
          <div>Type: <span className="font-medium">{d.strategy_type}</span></div>
          <div>Risk: <span className="font-medium">{d.risk_tolerance}</span></div>
          <div>Amount: <span className="font-medium">{d.investment_amount}</span> TAO</div>
        </div>
      </div>
    );
  };

  const renderDecisionPlanInline = (frontend) => {
    if (!frontend || frontend.output_type !== 'decision_plan') return null;
    const d = frontend.data || {};
    const s = d.summary || {};
    return (
      <div className="mt-3 p-3 bg-white rounded-lg border">
        <div className="text-sm font-semibold text-gray-800 mb-1">Decision Plan</div>
        <div className="text-xs text-gray-700 grid grid-cols-3 gap-2">
          <div>Immediate: <span className="font-medium">{s.immediate_actions ?? 0}</span></div>
          <div>Scheduled: <span className="font-medium">{s.scheduled_actions ?? 0}</span></div>
          <div>Total TAO: <span className="font-medium">{s.total_tao_to_stake ?? 0}</span></div>
        </div>
      </div>
    );
  };

  const formatTime = (timestamp) => {
    return new Date(timestamp).toLocaleTimeString();
  };

  const copyToClipboard = async (text, commandId) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedCommand(commandId);
      setTimeout(() => setCopiedCommand(null), 2000);
      if (onCopyCommand) {
        onCopyCommand(text);
      }
    } catch (err) {
      console.error('Failed to copy command:', err);
    }
  };

  const executeCommand = (command) => {
    if (onExecuteCommand) {
      onExecuteCommand(command);
    }
  };

  const parseCommand = (content) => {
    // Parse CLI-style commands from message content
    const commandRegex = /```(?:bash|cli|command)?\n([^`]+)```/g;
    const commands = [];
    let match;
    
    while ((match = commandRegex.exec(content)) !== null) {
      commands.push({
        id: `cmd_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        text: match[1].trim(),
        type: 'cli'
      });
    }
    
    // Also look for workflow commands
    const workflowRegex = /workflow:\s*([^\n]+)/gi;
    while ((match = workflowRegex.exec(content)) !== null) {
      commands.push({
        id: `wf_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        text: match[1].trim(),
        type: 'workflow'
      });
    }
    
    return commands;
  };

  const renderCommandBlock = (command) => {
    const isCopied = copiedCommand === command.id;
    const isWorkflow = command.type === 'workflow';
    
    return (
      <div key={command.id} className="mt-3 bg-gray-900 rounded-lg p-3 font-mono text-sm">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center space-x-2">
            <Terminal className="w-4 h-4 text-green-400" />
            <span className="text-green-400 font-semibold">
              {isWorkflow ? 'Workflow Command' : 'CLI Command'}
            </span>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={() => copyToClipboard(command.text, command.id)}
              className="flex items-center space-x-1 px-2 py-1 bg-gray-700 hover:bg-gray-600 rounded text-gray-300 hover:text-white transition-colors"
              title="Copy command"
            >
              {isCopied ? (
                <CheckCircle className="w-3 h-3 text-green-400" />
              ) : (
                <Copy className="w-3 h-3" />
              )}
              <span className="text-xs">{isCopied ? 'Copied!' : 'Copy'}</span>
            </button>
            <button
              onClick={() => executeCommand(command.text)}
              className="flex items-center space-x-1 px-2 py-1 bg-blue-600 hover:bg-blue-500 rounded text-white transition-colors"
              title="Execute command"
            >
              <Play className="w-3 h-3" />
              <span className="text-xs">Run</span>
            </button>
          </div>
        </div>
        <div className="text-gray-100 bg-black rounded p-2 overflow-x-auto">
          <code>{command.text}</code>
        </div>
      </div>
    );
  };

  const renderWorkflowProgress = () => {
    if (!message.workflow_progress) return null;
    
    const { current_step, total_steps, step_name, status, progress_percentage } = message.workflow_progress;
    
    return (
      <div className="mt-3 p-3 bg-blue-50 rounded-lg border border-blue-200">
        <div className="flex items-center justify-between mb-2">
          <h4 className="flex items-center text-sm font-semibold text-blue-700">
            <Zap className="w-4 h-4 mr-1" />
            Workflow Progress
          </h4>
          <span className="text-xs text-blue-600">
            Step {current_step}/{total_steps}
          </span>
        </div>
        
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-700">{step_name}</span>
            <span className={`px-2 py-1 rounded-full text-xs ${
              status === 'completed' ? 'bg-green-100 text-green-700' :
              status === 'running' ? 'bg-yellow-100 text-yellow-700' :
              status === 'failed' ? 'bg-red-100 text-red-700' :
              'bg-gray-100 text-gray-700'
            }`}>
              {status}
            </span>
          </div>
          
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div 
              className="bg-blue-600 h-2 rounded-full transition-all duration-300"
              style={{ width: `${progress_percentage || 0}%` }}
            ></div>
          </div>
          
          <div className="text-xs text-gray-600 text-right">
            {progress_percentage || 0}% complete
          </div>
        </div>
      </div>
    );
  };

  const renderStructuredSection = (title, items, icon) => {
    if (!items || items.length === 0) return null;
    
    return (
      <div className="mt-3 p-3 bg-gray-50 rounded-lg">
        <h4 className="flex items-center text-sm font-semibold text-gray-700 mb-2">
          {icon}
          <span className="ml-1">{title}</span>
        </h4>
        {title === 'Commands' ? (
          <div className="space-y-2">
            {items.map((item, index) => {
              const text = typeof item === 'string' ? item : (item?.text || JSON.stringify(item));
              const id = `cmd_${index}_${(message?.id || Date.now())}`;
              return (
                <div key={id} className="bg-gray-900 rounded-lg p-3 font-mono text-sm">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center space-x-2">
                      <Terminal className="w-4 h-4 text-green-400" />
                      <span className="text-green-400 font-semibold">Suggested Command</span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <button
                        onClick={() => copyToClipboard(text, id)}
                        className="flex items-center space-x-1 px-2 py-1 bg-gray-700 hover:bg-gray-600 rounded text-gray-300 hover:text-white transition-colors"
                        title="Copy command"
                      >
                        {copiedCommand === id ? (
                          <CheckCircle className="w-3 h-3 text-green-400" />
                        ) : (
                          <Copy className="w-3 h-3" />
                        )}
                        <span className="text-xs">Copy</span>
                      </button>
                      <button
                        onClick={() => executeCommand(text)}
                        className="flex items-center space-x-1 px-2 py-1 bg-blue-600 hover:bg-blue-500 rounded text-white transition-colors"
                        title="Execute command"
                      >
                        <Play className="w-3 h-3" />
                        <span className="text-xs">Run</span>
                      </button>
                    </div>
                  </div>
                  <div className="text-gray-100 bg-black rounded p-2 overflow-x-auto">
                    <code>{text}</code>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <ul className="space-y-1">
            {items.map((item, index) => (
              <li key={index} className="text-sm text-gray-600 flex items-start">
                <span className="w-1.5 h-1.5 bg-blue-400 rounded-full mt-2 mr-2 flex-shrink-0"></span>
                <span>{typeof item === 'string' ? item : JSON.stringify(item)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  };

  const renderActionsSection = (items) => {
    if (!items || items.length === 0) return null;
    return (
      <div className="mt-3 p-3 bg-gray-50 rounded-lg">
        <h4 className="flex items-center text-sm font-semibold text-gray-700 mb-2">
          ⚡
          <span className="ml-1">Actions</span>
        </h4>
        <div className="space-y-1">
          {items.map((it, idx) => {
            const isObj = typeof it === 'object' && it !== null;
            const netuid = isObj ? (it.subnet_id || it.netuid) : null;
            const text = isObj ? (it.action_type || it.action || JSON.stringify(it)) : String(it);
            return (
              <div key={idx} className="text-sm text-gray-600 flex items-center">
                {netuid ? <SubnetIcon netuid={netuid} size={18} className="mr-2" /> : <span className="w-1.5 h-1.5 bg-blue-400 rounded-full mr-2"></span>}
                <span>{text}</span>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  const renderWorkflowSteps = (steps) => {
    if (!steps || steps.length === 0) return null;
    
    return (
      <div className="mt-3 p-3 bg-indigo-50 rounded-lg">
        <h4 className="flex items-center text-sm font-semibold text-indigo-700 mb-3">
          <Clock className="w-4 h-4 mr-1" />
          Workflow Steps
        </h4>
        <div className="space-y-2">
          {steps.map((step, index) => (
            <div key={index} className="flex items-center space-x-3 p-2 bg-white rounded border">
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-semibold ${
                step.status === 'completed' ? 'bg-green-100 text-green-700' :
                step.status === 'running' ? 'bg-yellow-100 text-yellow-700' :
                step.status === 'failed' ? 'bg-red-100 text-red-700' :
                'bg-gray-100 text-gray-700'
              }`}>
                {index + 1}
              </div>
              <div className="flex-1">
                <div className="text-sm font-medium text-gray-900">{step.agent_name}</div>
                <div className="text-xs text-gray-600">{step.command || step.description}</div>
              </div>
              <div className={`px-2 py-1 rounded-full text-xs ${
                step.status === 'completed' ? 'bg-green-100 text-green-700' :
                step.status === 'running' ? 'bg-yellow-100 text-yellow-700' :
                step.status === 'failed' ? 'bg-red-100 text-red-700' :
                'bg-gray-100 text-gray-700'
              }`}>
                {step.status || 'pending'}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div className={`flex max-w-4xl ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
        {/* Avatar */}
        <div className={`flex-shrink-0 ${isUser ? 'ml-3' : 'mr-3'}`}>
          <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
            isUser 
              ? 'bg-blue-600 text-white' 
              : isCommand
                ? 'bg-purple-100 text-purple-600'
              : isWorkflowResult
                ? 'bg-indigo-100 text-indigo-600'
              : message.isError 
                ? 'bg-red-100 text-red-600'
                : 'bg-green-100 text-green-600'
          }`}>
            {isUser ? (
              <User className="w-4 h-4" />
            ) : isCommand ? (
              <Terminal className="w-4 h-4" />
            ) : isWorkflowResult ? (
              <Zap className="w-4 h-4" />
            ) : message.isError ? (
              <AlertCircle className="w-4 h-4" />
            ) : (
              <Bot className="w-4 h-4" />
            )}
          </div>
        </div>

        {/* Message Content */}
        <div className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}>
          <div className={`rounded-lg px-4 py-3 max-w-full ${
            isUser
              ? 'bg-blue-600 text-white'
              : isCommand
                ? 'bg-purple-50 text-purple-800 border border-purple-200'
              : isWorkflowResult
                ? 'bg-indigo-50 text-indigo-800 border border-indigo-200'
              : message.isError
                ? 'bg-red-50 text-red-800 border border-red-200'
                : 'bg-white text-gray-800 border border-gray-200 shadow-sm'
          }`}>
            {/* Main message content */}
            <div className="whitespace-pre-wrap break-words">
              {message.content}
            </div>

            {/* CLI Commands */}
            {!isUser && parseCommand(message.content).map(command => 
              renderCommandBlock(command)
            )}

            {/* Workflow Progress */}
            {renderWorkflowProgress()}

            {/* Inline UI cards for standardized frontend payloads */}
            {!isUser && message.structured?.output_type && (
              <>
                {renderStrategySummaryInline(message.structured)}
                {renderDecisionPlanInline(message.structured)}
              </>
            )}

            {/* Structured data toggle */}
            {hasStructuredData && !isUser && (
              <div className="mt-3 pt-3 border-t border-gray-200">
                <button
                  onClick={() => setIsExpanded(!isExpanded)}
                  className="flex items-center text-sm text-blue-600 hover:text-blue-800 transition-colors"
                >
                  {isExpanded ? (
                    <>
                      <ChevronUp className="w-4 h-4 mr-1" />
                      Hide Details
                    </>
                  ) : (
                    <>
                      <ChevronDown className="w-4 h-4 mr-1" />
                      Show Details
                    </>
                  )}
                </button>
              </div>
            )}

            {/* Expanded structured data */}
            {isExpanded && hasStructuredData && !isUser && (
              <div className="mt-3 space-y-3">
                {message.structured?.output_type && (
                  <div className="text-xs text-gray-500">Payload: {message.structured.output_type}</div>
                )}
                {renderStructuredSection(
                  'Key Information', 
                  message.structured.key_info, 
                  '📊'
                )}
                {renderActionsSection(message.structured.actions)}
                {renderStructuredSection(
                  'Recommendations', 
                  message.structured.recommendations, 
                  '💡'
                )}
                {renderStructuredSection(
                  'Tools Used', 
                  message.structured.tools_used, 
                  '🔧'
                )}
                {renderStructuredSection(
                  'Commands', 
                  message.structured.commands, 
                  '💻'
                )}
                {renderWorkflowSteps(message.structured.workflow_steps)}
              </div>
            )}
          </div>

          {/* Timestamp and Metadata */}
          <div className={`text-xs text-gray-500 mt-1 ${isUser ? 'text-right' : 'text-left'}`}>
            {formatTime(message.timestamp)}
            {message.workflowId && (
              <span className="ml-2 text-gray-400">
                ID: {message.workflowId.slice(0, 8)}...
              </span>
            )}
            {message.agent_name && (
              <span className="ml-2 text-gray-400">
                Agent: {message.agent_name}
              </span>
            )}
            {message.execution_time && (
              <span className="ml-2 text-gray-400">
                {message.execution_time}ms
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatMessage;
