"""Public Lindo API 2/3 for Felina engine authors.

Import the Qt mixin only when building a workspace; lightweight entry and
metadata parsing must not start work or import Qt during discovery.
"""
from .core.payload import API_VERSION
from .core.workspace_spec import (ActionSpec, ActionGroupSpec, MenuSpec, SourceSpec, FieldSpec, ConfigurationSpec, ReviewSpec, PreviewSpec, StatusSpec, WorkspaceSpec)
from .core.product import engine_identity
from .core.paths import worker_command, host_entrypoint


def __getattr__(name):
    if name == 'EngineWorkspaceMixin':
        from .core.engine_contract import EngineWorkspaceMixin
        return EngineWorkspaceMixin
    raise AttributeError(name)
