# Knowledge Agent

## Agent Metadata
- **Name**: Knowledge Agent
- **Type**: Knowledge Management Agent
- **Purpose**: PDF-backed Knowledge Services and RAG
- **Model**: Ollama (configurable)
- **Dependencies**: tools_knowledge, tools_pdf

## Purpose & Scope

The Knowledge Agent provides PDF-backed knowledge services with search and compact context generation for other agents. It serves as a centralized RAG-lite system, keeping knowledge concerns centralized rather than binding tools into every agent.

This agent enables efficient knowledge retrieval, document search, and context generation from PDF documents for use across the Bittensor ecosystem.

## Core Capabilities

- **PDF Knowledge Building**: Index and process PDF documents for search
- **Knowledge Search**: Search through indexed PDF content with relevance scoring
- **Context Generation**: Generate compact, quotable context for other agents
- **Document Management**: List and manage available PDF documents
- **Page Rendering**: Render specific PDF pages as images for analysis

## Tools Used

### Primary Tools
- `build_pdf_knowledge`: Index PDF documents for search capabilities
- `knowledge_search`: Search through indexed PDF content
- `knowledge_context_for_agents`: Generate compact context for agent consumption
- `knowledge_list_documents`: List available PDF documents
- `pdf_render_pages`: Render PDF pages as images

## System Prompt Guidelines

- Provide centralized knowledge services for PDF-backed domain content
- Always prefer returning compact, directly quotable snippets with page spans
- Build comprehensive indexes for efficient search
- Generate context suitable for agent consumption
- Handle document management and organization
- Support both text search and visual page rendering

## Orchestrator Integration

### Workflow Participation
- **Knowledge Retrieval**: Provide domain knowledge for decision-making
- **Context Generation**: Generate relevant context for other agents
- **Document Analysis**: Analyze PDF documents for insights

### Input Types
- Knowledge search queries
- PDF document processing requests
- Context generation requests for specific topics
- Document listing and management requests

### Output Types
- Search results with page references
- Compact context snippets for agents
- Document lists and metadata
- Rendered PDF pages as images
- Knowledge index status reports

## Usage Examples

### Knowledge Search
```
User: "Search for information about Bittensor consensus mechanisms"
Agent: Searches indexed PDFs and returns relevant snippets with page references
```

### Context Generation
```
User: "Generate context about subnet economics for the strategy agent"
Agent: Creates compact, quotable context suitable for agent consumption
```

### Document Management
```
User: "List available knowledge documents"
Agent: Returns list of indexed PDF documents with metadata
```

### Page Rendering
```
User: "Render pages 15-20 from the technical whitepaper"
Agent: Generates image renderings of specified PDF pages
```

## Configuration Options

- PDF processing and indexing parameters
- Search relevance thresholds
- Context generation length limits
- Page rendering quality settings
- Document storage locations

## Integration Notes

- Centralized knowledge service for all agents
- RAG-lite implementation for efficient retrieval
- Compatible with orchestrator workflows
- Supports both text and visual document analysis
- Maintains document indexes for fast search
