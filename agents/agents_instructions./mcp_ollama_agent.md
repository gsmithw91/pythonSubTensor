# MCP Ollama Agent

## Agent Metadata
- **Name**: MCP Ollama Agent
- **Type**: Integration Agent
- **Purpose**: MCP Gateway Integration and Tool Discovery
- **Model**: Ollama (configurable)
- **Dependencies**: MCP Client, LangChain, Ollama

## Purpose & Scope

The MCP Ollama Agent serves as a bridge between the Bittensor ecosystem and the Model Context Protocol (MCP) gateway. It connects directly to the MCP gateway at http://127.0.0.1:8010/sse and dynamically discovers and utilizes available MCP tools through unified interfaces.

This agent enables seamless integration with external MCP servers and tools, expanding the capabilities of the Bittensor trading system through standardized protocol connections.

## Core Capabilities

- **MCP Gateway Connection**: Establish and maintain connections to MCP gateway services
- **Dynamic Tool Discovery**: Automatically discover available MCP tools and their capabilities
- **Tool Execution**: Execute MCP tool operations through LangChain integration
- **Asynchronous Operations**: Handle async MCP operations with proper session management
- **Error Handling**: Graceful error handling for MCP connection and tool execution issues
- **Protocol Translation**: Translate between MCP protocol and LangChain tool interfaces

## Tools Used

### MCP Integration Tools
- `discover_tools()`: Discover available tools from MCP gateway
- `initialize()`: Initialize agent with discovered MCP tools
- `run()`: Execute agent operations with MCP tool access
- `list_available_tools()`: List all available MCP tool names

### Core MCP Operations
- `MCPTool`: LangChain wrapper for MCP tools
- `MCPToolInfo`: Information structure for MCP tool metadata
- `sse_client`: Server-sent events client for MCP communication
- `ClientSession`: MCP client session management

## System Prompt Guidelines

- Connect to MCP gateway at specified URL (default: http://127.0.0.1:8010/sse)
- Discover available tools dynamically on initialization
- Format tool inputs as valid JSON with proper parameter names
- Handle MCP protocol responses and unwrap content appropriately
- Provide clear feedback about tool discovery and execution status
- Fall back gracefully when MCP gateway is unavailable
- Use ReAct pattern for tool reasoning and execution
- Maintain session integrity for MCP operations

## Orchestrator Integration

### Workflow Participation
- **External Tool Integration**: Provide access to external MCP tools within Bittensor workflows
- **Protocol Bridge**: Bridge between Bittensor agents and external MCP services
- **Tool Discovery**: Dynamic discovery of available external capabilities

### Input Types
- Natural language queries requiring external tool capabilities
- Requests for specific MCP tool operations
- Tool discovery and capability listing requests

### Output Types
- MCP tool execution results
- Tool discovery reports
- External service integration responses
- Error reports for MCP connection issues

## Usage Examples

### Basic Tool Discovery
```
User: "What tools do you have available?"
Agent: Discovers MCP tools and lists capabilities including echo, math_tool, web_tool, basic_tool, etc.
```

### Tool Execution
```
User: "Can you echo the message 'Hello from MCP!'?"
Agent: Uses MCP echo tool with proper JSON formatting: {"s": "Hello from MCP!"}
```

### Mathematical Operations
```
User: "What is 15 + 27 using the math tools?"
Agent: Executes math_tool with action "add" and parameters a=15, b=27
```

### System Information
```
User: "Can you get system information?"
Agent: Uses basic_tool with action "system_info" to retrieve system details
```

## Configuration Options

- **model_name**: Ollama model to use (default: "llama3.2")
- **gateway_url**: MCP gateway URL (default: "http://127.0.0.1:8010/sse")
- **agent_name**: Display name for the agent (default: "MCP-Ollama Agent")
- **max_iterations**: Maximum ReAct iterations (default: 10)
- **verbose**: Enable verbose logging (default: True)

## Error Handling

- Graceful fallback when MCP gateway is unavailable
- Proper error reporting for tool execution failures
- Session management with automatic cleanup
- Timeout handling for MCP operations
- Clear error messages for JSON formatting issues

## Integration Notes

- Requires MCP gateway service running on specified port
- Compatible with various MCP servers through unified gateway
- Supports both synchronous and asynchronous tool execution
- Maintains LangChain tool interface compatibility
- Follows ReAct pattern for consistent agent behavior
