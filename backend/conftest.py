import sys
import importlib

# Disable broken system plugins before they load
_broken_plugins = ["langsmith"]
for _name in _broken_plugins:
    sys.modules.setdefault(_name, type(sys)(_name))
