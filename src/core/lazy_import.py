"""Delay a module until its first runtime attribute access."""
import importlib
class LazyModule:
    def __init__(self,name):self._name=name;self._module=None
    def __getattr__(self,name):
        if self._module is None:self._module=importlib.import_module(self._name)
        return getattr(self._module,name)
