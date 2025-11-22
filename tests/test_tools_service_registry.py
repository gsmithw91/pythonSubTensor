import inspect
import types

from tools.tools_service_registry import get_service_registry_tools

def test_get_service_registry_tools_returns_list():
    tools = get_service_registry_tools()
    assert isinstance(tools, list)
    assert len(tools) >= 1
    for t in tools:
        assert callable(t)
        # Ensure they are functions or wrapped callables
        assert isinstance(t, (types.FunctionType, types.BuiltinFunctionType)) or hasattr(t, "__call__")
        # Docstrings are optional but recommended
        assert isinstance(getattr(t, "__doc__", None), (str, type(None)))
