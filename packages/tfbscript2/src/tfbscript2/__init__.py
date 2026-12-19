from . import typeregistry as _tr

if _tr.TYPE_REGISTRY_INIT is None:
    _tr.TYPE_REGISTRY_INIT = _tr.TypeRegistryInit()

__all__ = [
]
