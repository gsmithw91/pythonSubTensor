"""
Agent Factory - Documentation-Driven Agent Creation and Enhancement

This module implements a system where agent specifications in .md files drive
agent creation, system prompt generation, and orchestrator integration.
"""

import os
import re
import json
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass

@dataclass
class AgentSpec:
    """Agent specification parsed from markdown documentation."""
    name: str
    type: str  # Core/Specialized/Utility
    status: str  # Production/Development/Deprecated
    priority: str  # High/Medium/Low
    purpose: str
    capabilities: List[str]
    tools: List[str]
    system_prompt_guidelines: List[str]
    orchestrator_capabilities: List[str]
    command_patterns: List[str]
    workflow_templates: List[str]
    dependencies: Dict[str, List[str]]
    configuration: Dict[str, Any]
    examples: List[str]
    
class AgentSpecParser:
    """Parse agent specifications from markdown files."""
    
    def __init__(self, agents_instructions_dir: str = "agents/agents_instructions."):
        self.base_dir = Path(agents_instructions_dir)
        
    def parse_agent_spec(self, md_file_path: str) -> Optional[AgentSpec]:
        """Parse a single agent specification from markdown."""
        try:
            with open(md_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract metadata section
            metadata = self._extract_section(content, "Agent Metadata")
            name = self._extract_field(metadata, "Name")
            agent_type = self._extract_field(metadata, "Type")
            status = self._extract_field(metadata, "Status")
            priority = self._extract_field(metadata, "Priority")
            
            # Extract purpose
            purpose = self._extract_section(content, "Purpose & Scope")
            
            # Extract capabilities
            capabilities_section = self._extract_section(content, "Core Capabilities")
            capabilities = self._extract_list_items(capabilities_section)
            
            # Extract tools
            tools_section = self._extract_section(content, "Tools & Functions")
            tools = self._extract_tool_names(tools_section)
            
            # Extract system prompt guidelines
            prompt_section = self._extract_section(content, "System Prompt Guidelines")
            system_prompt_guidelines = self._extract_list_items(prompt_section)
            
            # Extract orchestrator capabilities
            orch_section = self._extract_section(content, "Orchestrator Integration")
            orchestrator_capabilities = self._extract_registered_capabilities(orch_section)
            
            # Extract command patterns
            command_patterns = self._extract_command_patterns(orch_section)
            
            # Extract workflow templates
            workflow_templates = self._extract_workflow_templates(orch_section)
            
            # Extract dependencies
            deps_section = self._extract_section(content, "Dependencies")
            dependencies = self._extract_dependencies(deps_section)
            
            # Extract configuration
            config_section = self._extract_section(content, "Configuration")
            configuration = self._extract_configuration(config_section)
            
            # Extract examples
            examples_section = self._extract_section(content, "Examples & Usage Patterns")
            examples = self._extract_examples(examples_section)
            
            return AgentSpec(
                name=name,
                type=agent_type,
                status=status,
                priority=priority,
                purpose=purpose,
                capabilities=capabilities,
                tools=tools,
                system_prompt_guidelines=system_prompt_guidelines,
                orchestrator_capabilities=orchestrator_capabilities,
                command_patterns=command_patterns,
                workflow_templates=workflow_templates,
                dependencies=dependencies,
                configuration=configuration,
                examples=examples
            )
            
        except Exception as e:
            print(f"Error parsing {md_file_path}: {e}")
            return None
    
    def _extract_section(self, content: str, section_title: str) -> str:
        """Extract content under a specific section header."""
        pattern = rf"## {re.escape(section_title)}\s*\n(.*?)(?=\n## |\n# |$)"
        match = re.search(pattern, content, re.DOTALL)
        return match.group(1).strip() if match else ""
    
    def _extract_field(self, section: str, field_name: str) -> str:
        """Extract a field value from metadata section."""
        pattern = rf"- \*\*{re.escape(field_name)}\*\*:\s*(.+)"
        match = re.search(pattern, section)
        return match.group(1).strip() if match else ""
    
    def _extract_list_items(self, section: str) -> List[str]:
        """Extract list items from a section."""
        items = []
        lines = section.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('- '):
                # Remove markdown formatting and extract clean text
                item = re.sub(r'\*\*(.*?)\*\*', r'\1', line[2:])
                item = re.sub(r'`(.*?)`', r'\1', item)
                items.append(item.split(':')[0].strip())
        return items
    
    def _extract_tool_names(self, section: str) -> List[str]:
        """Extract tool names from tools section."""
        tools = []
        lines = section.split('\n')
        for line in lines:
            if '`' in line and '()' in line:
                # Extract function names in backticks
                tool_matches = re.findall(r'`([^`]+\(\))`', line)
                for match in tool_matches:
                    tools.append(match.replace('()', ''))
        return tools
    
    def _extract_registered_capabilities(self, section: str) -> List[str]:
        """Extract registered capabilities from orchestrator section."""
        capabilities = []
        in_capabilities = False
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Capabilities Registered' in line:
                in_capabilities = True
                continue
            elif in_capabilities and line.startswith('- '):
                capability = line[2:].strip()
                capabilities.append(capability)
            elif in_capabilities and line.startswith('###'):
                break
                
        return capabilities
    
    def _extract_command_patterns(self, section: str) -> List[str]:
        """Extract command patterns from orchestrator section."""
        patterns = []
        lines = section.split('\n')
        
        for line in lines:
            if 'execute_agent_command' in line:
                patterns.append(line.strip())
                
        return patterns
    
    def _extract_workflow_templates(self, section: str) -> List[str]:
        """Extract workflow templates from orchestrator section."""
        templates = []
        in_workflows = False
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Workflow Templates' in line:
                in_workflows = True
                continue
            elif in_workflows and line.startswith('- '):
                template = line[2:].split(':')[0].strip()
                if template.startswith('**') and template.endswith('**'):
                    template = template[2:-2]
                templates.append(template)
            elif in_workflows and line.startswith('##'):
                break
                
        return templates
    
    def _extract_dependencies(self, section: str) -> Dict[str, List[str]]:
        """Extract dependencies from dependencies section."""
        deps = {"tools": [], "external": []}
        current_category = None
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Required Tools Modules' in line:
                current_category = "tools"
            elif 'External Dependencies' in line:
                current_category = "external"
            elif current_category and line.startswith('- '):
                dep = line[2:].split(':')[0].strip()
                deps[current_category].append(dep)
                
        return deps
    
    def _extract_configuration(self, section: str) -> Dict[str, Any]:
        """Extract configuration from configuration section."""
        config = {}
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Model type:' in line:
                config['model_type'] = line.split(':', 1)[1].strip()
            elif 'Temperature:' in line:
                temp_str = line.split(':', 1)[1].strip()
                try:
                    config['temperature'] = float(temp_str)
                except:
                    config['temperature'] = temp_str
            elif 'Recursion limit:' in line:
                try:
                    config['recursion_limit'] = int(line.split(':', 1)[1].strip())
                except:
                    config['recursion_limit'] = 50
                    
        return config
    
    def _extract_examples(self, section: str) -> List[str]:
        """Extract usage examples from examples section."""
        examples = []
        lines = section.split('\n')
        
        for line in lines:
            if '"' in line and '→' in line:
                examples.append(line.strip())
                
        return examples

class AgentEnhancer:
    """Enhance existing agents based on documentation specifications."""
    
    def __init__(self, agents_dir: str = "agents"):
        self.agents_dir = Path(agents_dir)
        self.parser = AgentSpecParser()
        
    def enhance_agent_from_spec(self, agent_name: str) -> bool:
        """Enhance an agent based on its .md specification."""
        try:
            spec_file = self.agents_dir / "agents_instructions." / f"{agent_name}.md"
            agent_file = self.agents_dir / f"{agent_name}.py"
            
            if not spec_file.exists():
                print(f"Specification file not found: {spec_file}")
                return False
                
            if not agent_file.exists():
                print(f"Agent file not found: {agent_file}")
                return False
            
            # Parse specification
            spec = self.parser.parse_agent_spec(str(spec_file))
            if not spec:
                print(f"Failed to parse specification for {agent_name}")
                return False
            
            # Read current agent file
            with open(agent_file, 'r', encoding='utf-8') as f:
                agent_content = f.read()
            
            # Generate enhanced system prompt
            enhanced_prompt = self._generate_system_prompt(spec)
            
            # Update agent file with enhanced prompt
            updated_content = self._update_agent_system_prompt(agent_content, enhanced_prompt)
            
            # Add documentation reference
            updated_content = self._add_documentation_reference(updated_content, spec_file)
            
            # Write updated agent
            with open(agent_file, 'w', encoding='utf-8') as f:
                f.write(updated_content)
            
            print(f"✅ Enhanced {agent_name} from specification")
            return True
            
        except Exception as e:
            print(f"❌ Error enhancing {agent_name}: {e}")
            return False
    
    def _generate_system_prompt(self, spec: AgentSpec) -> str:
        """Generate enhanced system prompt from specification."""
        prompt_parts = []
        
        # Header with agent identity
        prompt_parts.append(f"🎯 {spec.name.upper().replace('_', ' ')} - {spec.purpose.split('.')[0]}")
        prompt_parts.append("")
        
        # Core capabilities
        if spec.capabilities:
            prompt_parts.append("CORE CAPABILITIES:")
            for capability in spec.capabilities:
                prompt_parts.append(f"• {capability}")
            prompt_parts.append("")
        
        # Tool usage guidelines
        if spec.system_prompt_guidelines:
            prompt_parts.append("OPERATIONAL GUIDELINES:")
            for guideline in spec.system_prompt_guidelines:
                prompt_parts.append(f"• {guideline}")
            prompt_parts.append("")
        
        # Available tools
        if spec.tools:
            prompt_parts.append("AVAILABLE TOOLS:")
            for tool in spec.tools[:10]:  # Limit to top 10 tools
                prompt_parts.append(f"• {tool}()")
            if len(spec.tools) > 10:
                prompt_parts.append(f"• ... and {len(spec.tools) - 10} more tools")
            prompt_parts.append("")
        
        # Usage examples
        if spec.examples:
            prompt_parts.append("USAGE EXAMPLES:")
            for example in spec.examples[:5]:  # Limit to top 5 examples
                prompt_parts.append(f"• {example}")
            prompt_parts.append("")
        
        # Integration context
        prompt_parts.append("INTEGRATION CONTEXT:")
        prompt_parts.append(f"• Agent Type: {spec.type}")
        prompt_parts.append(f"• Status: {spec.status}")
        prompt_parts.append(f"• Priority: {spec.priority}")
        
        if spec.workflow_templates:
            prompt_parts.append("• Active in workflows: " + ", ".join(spec.workflow_templates[:3]))
        
        return "\n".join(prompt_parts)
    
    def _update_agent_system_prompt(self, content: str, new_prompt: str) -> str:
        """Update the SYSTEM variable in agent file."""
        # Find existing SYSTEM variable
        system_pattern = r'SYSTEM\s*=\s*\(\s*"(.*?)"\s*\)'
        match = re.search(system_pattern, content, re.DOTALL)
        
        if match:
            # Replace existing SYSTEM prompt
            new_system = f'SYSTEM = (\n    "{new_prompt}"\n)'
            return re.sub(system_pattern, new_system, content, flags=re.DOTALL)
        else:
            # Add SYSTEM prompt before agent building function
            build_pattern = r'(def build_\w+_agent\(\):)'
            if re.search(build_pattern, content):
                insertion = f'\n\nSYSTEM = (\n    "{new_prompt}"\n)\n\n'
                return re.sub(build_pattern, insertion + r'\1', content)
            else:
                # Add at end of imports
                import_pattern = r'((?:from|import).*\n)(?=\n*class|\n*def|\n*[A-Z])'
                if re.search(import_pattern, content):
                    insertion = f'\n\nSYSTEM = (\n    "{new_prompt}"\n)\n'
                    return re.sub(import_pattern, r'\1' + insertion, content)
        
        return content
    
    def _add_documentation_reference(self, content: str, spec_file: Path) -> str:
        """Add reference to documentation file in agent docstring."""
        doc_ref = f'Documentation: {spec_file.name}'
        
        # Find module docstring
        docstring_pattern = r'("""[\s\S]*?""")'
        match = re.search(docstring_pattern, content)
        
        if match:
            existing_doc = match.group(1)
            if doc_ref not in existing_doc:
                # Add documentation reference to existing docstring
                new_doc = existing_doc[:-3] + f'\n\n{doc_ref}\n"""'
                return content.replace(existing_doc, new_doc)
        
        return content
    
    def enhance_all_documented_agents(self) -> Dict[str, bool]:
        """Enhance all agents that have documentation."""
        results = {}
        docs_dir = self.agents_dir / "agents_instructions."
        
        if not docs_dir.exists():
            print("❌ Agent instructions directory not found")
            return results
        
        # Find all .md files except template and summary
        md_files = docs_dir.glob("*.md")
        agent_specs = [f for f in md_files if f.stem not in ['AGENT_TEMPLATE', 'AGENT_AUDIT_SUMMARY']]
        
        for spec_file in agent_specs:
            agent_name = spec_file.stem
            print(f"🔄 Enhancing {agent_name}...")
            results[agent_name] = self.enhance_agent_from_spec(agent_name)
        
        return results

# Factory function for easy import
def enhance_agent_from_documentation(agent_name: str) -> bool:
    """Enhance a single agent from its documentation."""
    enhancer = AgentEnhancer()
    return enhancer.enhance_agent_from_spec(agent_name)

def enhance_all_agents_from_documentation() -> Dict[str, bool]:
    """Enhance all documented agents."""
    enhancer = AgentEnhancer()
    return enhancer.enhance_all_documented_agents()

if __name__ == "__main__":
    # CLI interface for agent enhancement
    import sys
    
    if len(sys.argv) > 1:
        agent_name = sys.argv[1]
        success = enhance_agent_from_documentation(agent_name)
        sys.exit(0 if success else 1)
    else:
        results = enhance_all_agents_from_documentation()
        total = len(results)
        successful = sum(results.values())
        print(f"\n📊 Enhancement Results: {successful}/{total} agents successfully enhanced")
        
        failed = [name for name, success in results.items() if not success]
        if failed:
            print(f"❌ Failed: {', '.join(failed)}")
