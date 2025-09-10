"""
Tool Factory - Documentation-Driven Tool Enhancement and Management

This module implements a system where tool specifications in .md files drive
tool documentation enhancement, function optimization, and integration improvements.
"""

import os
import re
import json
import ast
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass

@dataclass
class ToolSpec:
    """Tool specification parsed from markdown documentation."""
    name: str
    module: str
    type: str  # Core/Specialized/Utility
    status: str  # Production/Development/Deprecated
    priority: str  # High/Medium/Low
    langchain_integration: bool
    purpose: str
    core_functions: List[str]
    langchain_tools: List[str]
    function_guidelines: List[str]
    agent_integration: Dict[str, List[str]]
    dependencies: Dict[str, List[str]]
    configuration: Dict[str, Any]
    examples: List[str]
    
class ToolSpecParser:
    """Parse tool specifications from markdown files."""
    
    def __init__(self, tool_docs_dir: str = "tools/tool_docs"):
        self.base_dir = Path(tool_docs_dir)
        
    def parse_tool_spec(self, md_file_path: str) -> Optional[ToolSpec]:
        """Parse a single tool specification from markdown."""
        try:
            with open(md_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract metadata section
            metadata = self._extract_section(content, "Tool Metadata")
            name = self._extract_field(metadata, "Name")
            module = self._extract_field(metadata, "Module")
            tool_type = self._extract_field(metadata, "Type")
            status = self._extract_field(metadata, "Status")
            priority = self._extract_field(metadata, "Priority")
            langchain_integration = self._extract_field(metadata, "LangChain Integration").lower() == "yes"
            
            # Extract purpose
            purpose = self._extract_section(content, "Purpose & Scope")
            
            # Extract core functions
            functions_section = self._extract_section(content, "Core Functions")
            core_functions = self._extract_function_names(functions_section)
            
            # Extract LangChain tools
            tools_section = self._extract_section(content, "LangChain Tools")
            langchain_tools = self._extract_tool_names(tools_section)
            
            # Extract function guidelines
            guidelines_section = self._extract_section(content, "Function Documentation Guidelines")
            function_guidelines = self._extract_list_items(guidelines_section)
            
            # Extract agent integration
            agent_section = self._extract_section(content, "Agent Integration")
            agent_integration = self._extract_agent_usage(agent_section)
            
            # Extract dependencies
            deps_section = self._extract_section(content, "Dependencies")
            dependencies = self._extract_dependencies(deps_section)
            
            # Extract configuration
            config_section = self._extract_section(content, "Configuration")
            configuration = self._extract_configuration(config_section)
            
            # Extract examples
            examples_section = self._extract_section(content, "Usage Examples")
            examples = self._extract_code_examples(examples_section)
            
            return ToolSpec(
                name=name,
                module=module,
                type=tool_type,
                status=status,
                priority=priority,
                langchain_integration=langchain_integration,
                purpose=purpose,
                core_functions=core_functions,
                langchain_tools=langchain_tools,
                function_guidelines=function_guidelines,
                agent_integration=agent_integration,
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
    
    def _extract_function_names(self, section: str) -> List[str]:
        """Extract function names from core functions section."""
        functions = []
        lines = section.split('\n')
        for line in lines:
            if line.strip().startswith('- **'):
                # Extract function name from markdown
                match = re.search(r'- \*\*(.*?)\*\*:', line)
                if match:
                    functions.append(match.group(1).strip())
        return functions
    
    def _extract_tool_names(self, section: str) -> List[str]:
        """Extract tool names from LangChain tools section."""
        tools = []
        lines = section.split('\n')
        for line in lines:
            if '`' in line and '()' in line:
                # Extract function names in backticks
                tool_matches = re.findall(r'`([^`]+\(\))`', line)
                for match in tool_matches:
                    tools.append(match.replace('()', ''))
        return tools
    
    def _extract_agent_usage(self, section: str) -> Dict[str, List[str]]:
        """Extract agent usage information."""
        usage = {"used_by": [], "dependencies": []}
        current_subsection = None
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Used By Agents' in line:
                current_subsection = "used_by"
            elif 'Tool Dependencies' in line:
                current_subsection = "dependencies"
            elif current_subsection and line.startswith('- '):
                item = line[2:].split(':')[0].strip()
                usage[current_subsection].append(item)
                
        return usage
    
    def _extract_dependencies(self, section: str) -> Dict[str, List[str]]:
        """Extract dependencies from dependencies section."""
        deps = {"external": [], "internal": []}
        current_category = None
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Required Libraries' in line:
                current_category = "external"
            elif 'Internal Dependencies' in line:
                current_category = "internal"
            elif current_category and line.startswith('- '):
                dep = line[2:].split(':')[0].strip()
                deps[current_category].append(dep)
                
        return deps
    
    def _extract_configuration(self, section: str) -> Dict[str, Any]:
        """Extract configuration from configuration section."""
        config = {"env_vars": [], "parameters": []}
        current_subsection = None
        lines = section.split('\n')
        
        for line in lines:
            line = line.strip()
            if 'Environment Variables' in line:
                current_subsection = "env_vars"
            elif 'Parameters' in line:
                current_subsection = "parameters"
            elif current_subsection and line.startswith('- '):
                item = line[2:].split(':')[0].strip()
                config[current_subsection].append(item)
                
        return config
    
    def _extract_code_examples(self, section: str) -> List[str]:
        """Extract code examples from examples section."""
        examples = []
        lines = section.split('\n')
        in_code_block = False
        current_example = []
        
        for line in lines:
            if line.strip().startswith('```'):
                if in_code_block:
                    # End of code block
                    if current_example:
                        examples.append('\n'.join(current_example))
                        current_example = []
                    in_code_block = False
                else:
                    # Start of code block
                    in_code_block = True
            elif in_code_block:
                current_example.append(line)
                
        return examples

class ToolEnhancer:
    """Enhance existing tools based on documentation specifications."""
    
    def __init__(self, tools_dir: str = "tools"):
        self.tools_dir = Path(tools_dir)
        self.parser = ToolSpecParser()
        
    def enhance_tool_from_spec(self, tool_name: str) -> bool:
        """Enhance a tool based on its .md specification."""
        try:
            spec_file = self.tools_dir / "tool_docs" / f"{tool_name}.md"
            tool_file = self.tools_dir / f"{tool_name}.py"
            
            if not spec_file.exists():
                print(f"Specification file not found: {spec_file}")
                return False
                
            if not tool_file.exists():
                print(f"Tool file not found: {tool_file}")
                return False
            
            # Parse specification
            spec = self.parser.parse_tool_spec(str(spec_file))
            if not spec:
                print(f"Failed to parse specification for {tool_name}")
                return False
            
            # Read current tool file
            with open(tool_file, 'r', encoding='utf-8') as f:
                tool_content = f.read()
            
            # Enhance module docstring
            enhanced_content = self._enhance_module_docstring(tool_content, spec)
            
            # Enhance function docstrings
            enhanced_content = self._enhance_function_docstrings(enhanced_content, spec)
            
            # Add documentation reference
            enhanced_content = self._add_documentation_reference(enhanced_content, spec_file)
            
            # Write enhanced tool
            with open(tool_file, 'w', encoding='utf-8') as f:
                f.write(enhanced_content)
            
            print(f"✅ Enhanced {tool_name} from specification")
            return True
            
        except Exception as e:
            print(f"❌ Error enhancing {tool_name}: {e}")
            return False
    
    def _enhance_module_docstring(self, content: str, spec: ToolSpec) -> str:
        """Enhance the module-level docstring."""
        enhanced_docstring = f'"""\n{spec.name} - {spec.purpose}\n\n'
        
        if spec.core_functions:
            enhanced_docstring += "Core Functions:\n"
            for func in spec.core_functions:
                enhanced_docstring += f"- {func}\n"
            enhanced_docstring += "\n"
        
        if spec.langchain_tools:
            enhanced_docstring += "LangChain Tools:\n"
            for tool in spec.langchain_tools:
                enhanced_docstring += f"- {tool}()\n"
            enhanced_docstring += "\n"
        
        enhanced_docstring += f"Type: {spec.type}\n"
        enhanced_docstring += f"Status: {spec.status}\n"
        enhanced_docstring += f"Priority: {spec.priority}\n"
        
        if spec.agent_integration.get("used_by"):
            enhanced_docstring += f"Used by: {', '.join(spec.agent_integration['used_by'])}\n"
        
        enhanced_docstring += '"""'
        
        # Replace existing module docstring or add new one
        docstring_pattern = r'^("""[\s\S]*?""")'
        match = re.search(docstring_pattern, content, re.MULTILINE)
        
        if match:
            return re.sub(docstring_pattern, enhanced_docstring, content, count=1, flags=re.MULTILINE)
        else:
            # Add after imports
            import_pattern = r'((?:from|import).*\n)(?=\n*class|\n*def|\n*[A-Z])'
            if re.search(import_pattern, content):
                return re.sub(import_pattern, r'\1\n' + enhanced_docstring + '\n\n', content)
        
        return content
    
    def _enhance_function_docstrings(self, content: str, spec: ToolSpec) -> str:
        """Enhance function docstrings based on guidelines."""
        # This would analyze the AST and enhance individual function docstrings
        # For now, we'll add a comment about enhancement guidelines
        if spec.function_guidelines:
            guidelines_comment = "\n# Function Documentation Guidelines:\n"
            for guideline in spec.function_guidelines:
                guidelines_comment += f"# - {guideline}\n"
            
            # Add after module docstring
            docstring_end = content.find('"""', content.find('"""') + 3) + 3
            if docstring_end > 2:
                return content[:docstring_end] + guidelines_comment + content[docstring_end:]
        
        return content
    
    def _add_documentation_reference(self, content: str, spec_file: Path) -> str:
        """Add reference to documentation file in module docstring."""
        doc_ref = f'\n\nDocumentation: {spec_file.name}'
        
        # Find module docstring
        docstring_pattern = r'("""[\s\S]*?""")'
        match = re.search(docstring_pattern, content)
        
        if match:
            existing_doc = match.group(1)
            if doc_ref.strip() not in existing_doc:
                # Add documentation reference to existing docstring
                new_doc = existing_doc[:-3] + doc_ref + '\n"""'
                return content.replace(existing_doc, new_doc)
        
        return content
    
    def enhance_all_documented_tools(self) -> Dict[str, bool]:
        """Enhance all tools that have documentation."""
        results = {}
        docs_dir = self.tools_dir / "tool_docs"
        
        if not docs_dir.exists():
            print("❌ Tool docs directory not found")
            return results
        
        # Find all .md files except template
        md_files = docs_dir.glob("*.md")
        tool_specs = [f for f in md_files if f.stem not in ['TOOL_TEMPLATE']]
        
        for spec_file in tool_specs:
            tool_name = spec_file.stem
            print(f"🔄 Enhancing {tool_name}...")
            results[tool_name] = self.enhance_tool_from_spec(tool_name)
        
        return results

# Factory functions for easy import
def enhance_tool_from_documentation(tool_name: str) -> bool:
    """Enhance a single tool from its documentation."""
    enhancer = ToolEnhancer()
    return enhancer.enhance_tool_from_spec(tool_name)

def enhance_all_tools_from_documentation() -> Dict[str, bool]:
    """Enhance all documented tools."""
    enhancer = ToolEnhancer()
    return enhancer.enhance_all_documented_tools()

if __name__ == "__main__":
    # CLI interface for tool enhancement
    import sys
    
    if len(sys.argv) > 1:
        tool_name = sys.argv[1]
        success = enhance_tool_from_documentation(tool_name)
        sys.exit(0 if success else 1)
    else:
        results = enhance_all_tools_from_documentation()
        total = len(results)
        successful = sum(results.values())
        print(f"\n📊 Enhancement Results: {successful}/{total} tools successfully enhanced")
        
        failed = [name for name, success in results.items() if not success]
        if failed:
            print(f"❌ Failed: {', '.join(failed)}")
