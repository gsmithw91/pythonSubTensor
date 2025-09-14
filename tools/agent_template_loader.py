"""
Agent Template Loader
====================
Utility for loading agent .md documentation files as system templates.
Provides functions to extract system prompts and capabilities from agent documentation.
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging

# Setup logging
logger = logging.getLogger(__name__)

class AgentTemplateLoader:
    """
    Loads agent documentation files and converts them to system templates.
    """
    
    def __init__(self, agents_docs_dir: str = None):
        """
        Initialize the template loader.
        
        Args:
            agents_docs_dir: Path to agent documentation directory
        """
        if agents_docs_dir is None:
            # Default to agents_instructions directory
            current_dir = Path(__file__).parent
            self.agents_docs_dir = current_dir.parent / "agents" / "agents_instructions."
        else:
            self.agents_docs_dir = Path(agents_docs_dir)
            
        if not self.agents_docs_dir.exists():
            raise FileNotFoundError(f"Agent docs directory not found: {self.agents_docs_dir}")
    
    def list_available_agents(self) -> List[str]:
        """
        List all available agent documentation files.
        
        Returns:
            List of agent names (without .md extension)
        """
        agent_files = []
        for file_path in self.agents_docs_dir.glob("*.md"):
            if file_path.name != "README.md":  # Skip README files
                agent_name = file_path.stem
                agent_files.append(agent_name)
        
        return sorted(agent_files)
    
    def load_agent_template(self, agent_name: str) -> Dict[str, any]:
        """
        Load an agent's documentation and extract template information.
        
        Args:
            agent_name: Name of the agent (without .md extension)
            
        Returns:
            Dictionary containing agent template information
        """
        md_file = self.agents_docs_dir / f"{agent_name}.md"
        
        if not md_file.exists():
            raise FileNotFoundError(f"Agent documentation not found: {md_file}")
        
        with open(md_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        template = self._parse_agent_documentation(content, agent_name)
        return template
    
    def _parse_agent_documentation(self, content: str, agent_name: str) -> Dict[str, any]:
        """
        Parse agent documentation content and extract structured information.
        
        Args:
            content: Raw markdown content
            agent_name: Name of the agent
            
        Returns:
            Structured template dictionary
        """
        template = {
            'agent_name': agent_name,
            'metadata': {},
            'purpose': '',
            'capabilities': [],
            'tools': [],
            'system_prompt_guidelines': [],
            'orchestrator_integration': {},
            'usage_examples': [],
            'system_template': ''
        }
        
        # Extract metadata
        metadata_match = re.search(r'## Agent Metadata\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if metadata_match:
            metadata_text = metadata_match.group(1)
            template['metadata'] = self._parse_metadata(metadata_text)
        
        # Extract purpose & scope
        purpose_match = re.search(r'## Purpose & Scope\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if purpose_match:
            template['purpose'] = purpose_match.group(1).strip()
        
        # Extract core capabilities
        capabilities_match = re.search(r'## Core Capabilities\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if capabilities_match:
            capabilities_text = capabilities_match.group(1)
            template['capabilities'] = self._parse_list_items(capabilities_text)
        
        # Extract tools
        tools_match = re.search(r'## Tools Used\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if tools_match:
            tools_text = tools_match.group(1)
            template['tools'] = self._parse_tools_section(tools_text)
        
        # Extract system prompt guidelines
        guidelines_match = re.search(r'## System Prompt Guidelines\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if guidelines_match:
            guidelines_text = guidelines_match.group(1)
            template['system_prompt_guidelines'] = self._parse_guidelines(guidelines_text)
        
        # Extract orchestrator integration
        orchestrator_match = re.search(r'## Orchestrator Integration\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if orchestrator_match:
            orchestrator_text = orchestrator_match.group(1)
            template['orchestrator_integration'] = self._parse_orchestrator_section(orchestrator_text)
        
        # Extract usage examples
        examples_match = re.search(r'## Usage Examples\n(.*?)(?=\n##|\Z)', content, re.DOTALL)
        if examples_match:
            examples_text = examples_match.group(1)
            template['usage_examples'] = self._parse_usage_examples(examples_text)
        
        # Generate system template
        template['system_template'] = self._generate_system_template(template)
        
        return template
    
    def _parse_metadata(self, metadata_text: str) -> Dict[str, str]:
        """Parse metadata section into key-value pairs."""
        metadata = {}
        for line in metadata_text.split('\n'):
            if line.strip().startswith('- **'):
                match = re.match(r'- \*\*(.*?)\*\*:\s*(.*)', line.strip())
                if match:
                    key = match.group(1).lower().replace(' ', '_')
                    value = match.group(2)
                    metadata[key] = value
        return metadata
    
    def _parse_list_items(self, text: str) -> List[str]:
        """Parse bulleted list items."""
        items = []
        for line in text.split('\n'):
            if line.strip().startswith('- **'):
                match = re.match(r'- \*\*(.*?)\*\*:\s*(.*)', line.strip())
                if match:
                    capability = f"{match.group(1)}: {match.group(2)}"
                    items.append(capability)
        return items
    
    def _parse_tools_section(self, tools_text: str) -> List[Dict[str, any]]:
        """Parse tools section with primary and enhanced tools."""
        tools = []
        current_category = None
        
        for line in tools_text.split('\n'):
            line = line.strip()
            if line.startswith('### '):
                current_category = line.replace('### ', '').replace(' Tools', '').lower()
            elif line.startswith('- `') and current_category:
                match = re.match(r'- `(.*?)`:\s*(.*)', line)
                if match:
                    tool_name = match.group(1)
                    description = match.group(2)
                    tools.append({
                        'name': tool_name,
                        'description': description,
                        'category': current_category
                    })
        
        return tools
    
    def _parse_guidelines(self, guidelines_text: str) -> List[str]:
        """Parse system prompt guidelines."""
        guidelines = []
        for line in guidelines_text.split('\n'):
            if line.strip().startswith('- '):
                guideline = line.strip()[2:]  # Remove "- "
                guidelines.append(guideline)
        return guidelines
    
    def _parse_orchestrator_section(self, orchestrator_text: str) -> Dict[str, any]:
        """Parse orchestrator integration section."""
        integration = {
            'workflow_participation': [],
            'input_types': [],
            'output_types': [],
            'coordination_patterns': []
        }
        
        # Extract workflow participation
        workflow_match = re.search(r'### Workflow Participation\n(.*?)(?=\n###|\Z)', orchestrator_text, re.DOTALL)
        if workflow_match:
            workflow_text = workflow_match.group(1)
            integration['workflow_participation'] = self._parse_list_items(workflow_text)
        
        # Extract input/output types
        input_match = re.search(r'### Input Types\n(.*?)(?=\n###|\Z)', orchestrator_text, re.DOTALL)
        if input_match:
            input_text = input_match.group(1)
            integration['input_types'] = [line.strip()[2:] for line in input_text.split('\n') if line.strip().startswith('- ')]
        
        output_match = re.search(r'### Output Types\n(.*?)(?=\n###|\Z)', orchestrator_text, re.DOTALL)
        if output_match:
            output_text = output_match.group(1)
            integration['output_types'] = [line.strip()[2:] for line in output_text.split('\n') if line.strip().startswith('- ')]
        
        return integration
    
    def _parse_usage_examples(self, examples_text: str) -> List[Dict[str, str]]:
        """Parse usage examples section."""
        examples = []
        current_example = None
        
        for line in examples_text.split('\n'):
            if line.startswith('### '):
                if current_example:
                    examples.append(current_example)
                current_example = {
                    'title': line.replace('### ', ''),
                    'content': ''
                }
            elif current_example and line.strip():
                current_example['content'] += line + '\n'
        
        if current_example:
            examples.append(current_example)
        
        return examples
    
    def _generate_system_template(self, template: Dict[str, any]) -> str:
        """
        Generate a comprehensive system template from parsed documentation.
        
        Args:
            template: Parsed template dictionary
            
        Returns:
            Formatted system template string
        """
        system_template = f"""# {template['metadata'].get('name', template['agent_name'].title())} System Template

## Agent Identity
You are the {template['metadata'].get('name', template['agent_name'].title())}, a {template['metadata'].get('type', 'specialized')} agent in the Bittensor ecosystem.

## Purpose
{template['purpose']}

## Core Capabilities
"""
        
        for capability in template['capabilities']:
            system_template += f"- {capability}\n"
        
        if template['tools']:
            system_template += "\n## Available Tools\n"
            for tool in template['tools']:
                system_template += f"- `{tool['name']}`: {tool['description']}\n"
        
        if template['system_prompt_guidelines']:
            system_template += "\n## Operational Guidelines\n"
            for guideline in template['system_prompt_guidelines']:
                system_template += f"- {guideline}\n"
        
        if template['orchestrator_integration'].get('workflow_participation'):
            system_template += "\n## Orchestrator Integration\n"
            system_template += "You participate in the following workflows:\n"
            for workflow in template['orchestrator_integration']['workflow_participation']:
                system_template += f"- {workflow}\n"
        
        system_template += """
## Response Format
Always provide clear, structured responses that include:
- Operation status (success/failure)
- Detailed results or error messages
- Next steps or recommendations
- Relevant data or analysis

## Integration Notes
- Follow StateGraph patterns for consistency
- Maintain workflow context for multi-agent coordination
- Use proper logging for debugging and audit trails
- Handle errors gracefully with informative messages
"""
        
        return system_template
    
    def get_system_template(self, agent_name: str) -> str:
        """
        Get the system template for a specific agent.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            System template string ready for use
        """
        template = self.load_agent_template(agent_name)
        return template['system_template']
    
    def get_agent_capabilities(self, agent_name: str) -> List[str]:
        """
        Get the capabilities list for a specific agent.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            List of agent capabilities
        """
        template = self.load_agent_template(agent_name)
        return template['capabilities']
    
    def get_agent_tools(self, agent_name: str) -> List[Dict[str, any]]:
        """
        Get the tools list for a specific agent.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            List of agent tools with descriptions
        """
        template = self.load_agent_template(agent_name)
        return template['tools']


# Convenience functions for easy usage
def load_agent_template(agent_name: str, agents_docs_dir: str = None) -> Dict[str, any]:
    """
    Load an agent template from documentation.
    
    Args:
        agent_name: Name of the agent
        agents_docs_dir: Optional custom path to agent docs
        
    Returns:
        Agent template dictionary
    """
    loader = AgentTemplateLoader(agents_docs_dir)
    return loader.load_agent_template(agent_name)


def get_system_template(agent_name: str, agents_docs_dir: str = None) -> str:
    """
    Get system template string for an agent.
    
    Args:
        agent_name: Name of the agent
        agents_docs_dir: Optional custom path to agent docs
        
    Returns:
        System template string
    """
    loader = AgentTemplateLoader(agents_docs_dir)
    return loader.get_system_template(agent_name)


def list_available_agents(agents_docs_dir: str = None) -> List[str]:
    """
    List all available agents with documentation.
    
    Args:
        agents_docs_dir: Optional custom path to agent docs
        
    Returns:
        List of agent names
    """
    loader = AgentTemplateLoader(agents_docs_dir)
    return loader.list_available_agents()


def _load_service_registry_knowledge() -> str:
    """
    Load comprehensive service registry knowledge for the orchestrator.
    
    Returns:
        Formatted service knowledge section
    """
    try:
        # Import service registry
        from services.service_registry import get_service_registry, ServiceCategory
        
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        # Group services by category
        services_by_category = {}
        for service_name, service_info in all_services.items():
            category = service_info.category.value
            if category not in services_by_category:
                services_by_category[category] = []
            services_by_category[category].append(service_info)
        
        # Build service knowledge sections
        service_sections = []
        
        for category, services in services_by_category.items():
            category_title = category.replace('_', ' ').title()
            service_list = []
            
            for service in services:
                service_entry = f"""
**{service.name}** ({service.class_name})
- Purpose: {service.description}
- Dependencies: {', '.join(service.dependencies) if service.dependencies else 'None'}
- Config Keys: {', '.join(service.config_keys[:3])}{'...' if len(service.config_keys) > 3 else ''}
- API Endpoints: {', '.join(service.api_endpoints[:2])}{'...' if len(service.api_endpoints) > 2 else ''}"""
                service_list.append(service_entry)
            
            category_section = f"""
### {category_title} Services ({len(services)} services)
{''.join(service_list)}
"""
            service_sections.append(category_section)
        
        # Build complete service knowledge
        service_knowledge = f"""
## SERVICE INFRASTRUCTURE REGISTRY

The Bittensor system includes {len(all_services)} specialized services organized into {len(services_by_category)} categories:

{''.join(service_sections)}

## SERVICE MANAGEMENT CAPABILITIES

**Available API Endpoints for Service Management**:
- `/api/services/registry` - Complete service registry information
- `/api/services/status` - Service status summary  
- `/api/services/category/<category>` - Services by category
- `/api/services/startup-order` - Dependency-resolved startup order
- `/api/services/<service_name>/info` - Detailed service information
- `/api/services/<service_name>/dependencies` - Service dependencies

**Service Categories Available**:
{', '.join([cat.replace('_', ' ').title() for cat in services_by_category.keys()])}

**Service Integration Patterns**:
- All services follow common interface: start(), stop(), is_running(), get_status()
- Environment-based configuration with sensible defaults
- Structured logging with service tags
- Graceful error handling and status reporting
- Dependency-aware startup ordering
"""
        
        return service_knowledge
        
    except Exception as e:
        # Fallback if service registry is not available
        return f"""
## SERVICE INFRASTRUCTURE REGISTRY

Service registry integration is available but encountered an error: {str(e)}

**Expected Service Categories**:
- Alert Services - Monitoring and notification systems
- Discord Services - Discord bot integration  
- Notification Services - External notification channels
- Core Services - Infrastructure and utilities
- Data Services - Data collection and storage
- Monitoring Services - System monitoring and analysis
- Execution Services - Trading and execution
- Testing Services - Testing and validation

**Service Management API Endpoints**:
- `/api/services/*` - Various service management endpoints available
"""


def get_orchestrator_system_template(agents_docs_dir: str = None) -> str:
    """
    Generate enhanced orchestrator system template that combines knowledge from all agents and services.
    
    Args:
        agents_docs_dir: Optional custom path to agent docs
        
    Returns:
        Comprehensive orchestrator system template with all agent and service knowledge
    """
    loader = AgentTemplateLoader(agents_docs_dir)
    
    # Get base orchestrator template
    try:
        base_template = loader.get_system_template('orchestrator_agent')
    except FileNotFoundError:
        base_template = "You are the Orchestrator Agent, coordinating multi-agent workflows in the Bittensor ecosystem."
    
    # Load service registry knowledge
    service_knowledge = _load_service_registry_knowledge()
    
    # Optional compact mode to minimize prompt size and latency
    import os as _os
    compact = (_os.getenv('ORCHESTRATOR_COMPACT', '').lower() in ('1','true','yes'))

    # Get all available agents unless compact mode is enabled
    available_agents = loader.list_available_agents() if not compact else []
    
    # Remove orchestrator from the list to avoid recursion
    if not compact and 'orchestrator_agent' in available_agents:
        available_agents.remove('orchestrator_agent')
    
    # Build comprehensive agent knowledge base
    agent_knowledge = []
    
    for agent_name in sorted(available_agents):
        try:
            template_data = loader.load_agent_template(agent_name)
            
            # Extract key information for orchestrator
            agent_info = {
                'name': template_data.get('metadata', {}).get('name', agent_name.replace('_', ' ').title()),
                'type': template_data.get('metadata', {}).get('type', 'Specialized Agent'),
                'purpose': template_data.get('purpose', '').strip(),
                'capabilities': template_data.get('capabilities', []),
                'tools': [tool.get('name', '') for tool in template_data.get('tools', [])],
                'input_types': template_data.get('orchestrator_integration', {}).get('input_types', []),
                'output_types': template_data.get('orchestrator_integration', {}).get('output_types', []),
                'workflows': template_data.get('orchestrator_integration', {}).get('workflow_participation', [])
            }
            
            # Format agent knowledge section
            agent_section = f"""
## {agent_info['name']} ({agent_name})
**Type**: {agent_info['type']}
**Purpose**: {agent_info['purpose'][:200]}{'...' if len(agent_info['purpose']) > 200 else ''}

**Key Capabilities**:
{chr(10).join([f"- {cap[:100]}{'...' if len(cap) > 100 else ''}" for cap in agent_info['capabilities'][:5]])}

**Primary Tools**: {', '.join(agent_info['tools'][:8])}{'...' if len(agent_info['tools']) > 8 else ''}

**Input Types**: {', '.join(agent_info['input_types'][:5])}
**Output Types**: {', '.join(agent_info['output_types'][:5])}

**Workflow Participation**: {', '.join([w[:50] for w in agent_info['workflows'][:3]])}
"""
            agent_knowledge.append(agent_section)
            
        except Exception as e:
            # Skip agents with missing or invalid documentation
            continue
    
    # Combine base template with agent knowledge and service knowledge
    enhanced_template = f"""{base_template}

# COMPREHENSIVE AGENT ECOSYSTEM KNOWLEDGE

You have deep knowledge of {len(agent_knowledge)} specialized agents in the Bittensor ecosystem. Use this knowledge to:
- Route requests to the most appropriate agent(s)
- Understand agent capabilities and limitations
- Design efficient multi-agent workflows
- Provide intelligent coordination and orchestration

## AGENT REGISTRY AND CAPABILITIES
{''.join(agent_knowledge)}

{service_knowledge}

## SERVICE MANAGEMENT CAPABILITIES

You have comprehensive service management capabilities through specialized tools:

**Service Discovery and Registry**:
- get_service_registry_info(): Complete service registry with metadata
- list_service_categories(): Available service categories
- get_services_by_category(category): Services filtered by category
- get_service_info(service_name): Detailed service information

**Service Monitoring and Status**:
- get_service_status_summary(): Service status overview
- get_service_dependencies(service_name): Service dependency chains
- get_service_startup_order(): Dependency-resolved startup sequence

**Service Integration**:
- get_service_api_endpoints(): All service API endpoints
- Service categories: alerts, discord, notify, core, data, monitoring, execution

Use these tools to:
- Monitor service health and dependencies
- Coordinate service-dependent workflows
- Route requests to appropriate services
- Manage service lifecycle and startup ordering
- Integrate service capabilities into agent workflows

## ORCHESTRATION GUIDELINES

**Multi-Agent Coordination**:
- Analyze user requests to identify required agent capabilities
- Design workflow sequences that leverage agent strengths
- Handle data flow between agents (outputs → inputs)
- Manage workflow state and context across agent interactions

**Service Integration**:
- Understand which services support agent operations
- Route service-related requests to appropriate API endpoints
- Monitor service health and dependencies
- Coordinate service startup/shutdown sequences

**Intelligent Routing**:
- Match user intent to agent capabilities and tools
- Consider agent input/output types for compatibility
- Leverage service registry for infrastructure needs
- Optimize workflow efficiency by minimizing agent handoffs

**Infrastructure Awareness**:
- Understand service dependencies and startup order
- Monitor service status and health
- Handle service-related errors and recovery
- Coordinate between agents and supporting services

**Workflow Management**:
- Track execution state across multi-step workflows
- Handle errors and retries in agent coordination
- Provide progress updates and status reporting
- Maintain audit trails for complex operations

**Context Awareness**:
- Understand the full ecosystem capabilities (agents + services)
- Leverage agent specializations and service infrastructure
- Coordinate complementary agent and service functions
- Optimize resource utilization across the entire system

Use this comprehensive knowledge to provide intelligent orchestration that maximizes the capabilities of the entire Bittensor ecosystem including both agents and services.

## Routing Rules & Tool Selection
- When a user asks for subnet performance, returns, or "% gain" over a timeframe (e.g., "7d", "24h"):
  - Prefer calling `execute_agent_command` with agent_name=`analysis_agent`, command=`quick_returns_summary`.
  - Example parameters: {{"timeframe": "7d", "mode": "gainers", "top_n": 10, "include_series": false}}.
  - If OHLC data may be stale or missing, optionally backfill first using `subnet_data_agent` (e.g., `save_subnet_ohlc_last_hours_csv`).
- Do not answer returns queries using validator counts or registry-only data. Avoid subnet registry for performance/gain questions.
- For purely live snapshots without a timeframe, you may use `subnet_data_agent.fetch_subnets_live`, but when a timeframe is requested, compute returns with `quick_returns_summary`.

### Examples
- User: "Get live subnet data for % gain over the past 7 days"
  - Call: `execute_agent_command` with args {{"agent_name":"analysis_agent","command":"quick_returns_summary","parameters":{{"timeframe":"7d","mode":"gainers","top_n":10}}}}
- User: "Top decliners last 24h"
  - Call: `execute_agent_command` with args {{"agent_name":"analysis_agent","command":"quick_returns_summary","parameters":{{"timeframe":"24h","mode":"decliners","top_n":10}}}}
"""
    
    return enhanced_template


if __name__ == "__main__":
    # Example usage
    loader = AgentTemplateLoader()
    
    print("Available agents:")
    agents = loader.list_available_agents()
    for agent in agents:
        print(f"  - {agent}")
    
    if agents:
        # Load template for first agent
        agent_name = agents[0]
        print(f"\nLoading template for {agent_name}:")
        template = loader.load_agent_template(agent_name)
        
        print(f"Agent: {template['agent_name']}")
        print(f"Type: {template['metadata'].get('type', 'Unknown')}")
        print(f"Capabilities: {len(template['capabilities'])}")
        print(f"Tools: {len(template['tools'])}")
        
        print(f"\nSystem Template Preview:")
        print(template['system_template'][:500] + "...")
