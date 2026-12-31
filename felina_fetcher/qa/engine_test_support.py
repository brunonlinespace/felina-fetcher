"""Load an explicitly installed engine for retained white-box QA."""
from felina_fetcher.core.discovery import discover_specs, _load_package
from felina_fetcher.core.payload import validate, code_directory


def load_engine(engine_id):
    spec = next((s for s in discover_specs() if s.id == engine_id), None)
    if spec is None:
        raise RuntimeError(f"Install the {engine_id} engine before running this test")
    metadata, fingerprint = validate(spec.source_directory)
    _load_package(spec.source_directory, metadata, fingerprint)
    return code_directory(spec.source_directory)
