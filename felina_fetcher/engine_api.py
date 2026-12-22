"""Public Lindo API 3 for Felina engine authors.

Descriptors and identity/path helpers are importable without Qt.
The host constructs the workspace; engines supply a descriptor and controller.
"""
from .core.payload import API_VERSION
from .core.workspace_spec import (ActionSpec, ActionGroupSpec, MenuSpec, SourceSpec, FieldSpec, ConfigurationSpec, ReviewSpec, PreviewSpec, StatusSpec, WorkspaceSpec)
from .core.product import engine_identity
from .core.paths import worker_command, host_entrypoint
