"""API 3 declarative workspace contract; importable without Qt."""
from dataclasses import dataclass

@dataclass(frozen=True)
class ActionSpec:
    key: str
    label: str
    callback: str
    shortcut: str = ""
    checkable: bool = False
    arguments: tuple = ()
    additional_shortcuts: tuple[str, ...] = ()

@dataclass(frozen=True)
class ActionGroupSpec:
    """Exclusive actions exposed by semantic value, not by engine identity."""
    key: str
    members: tuple  # (value, action key) pairs

@dataclass(frozen=True)
class MenuSpec:
    label: str
    entries: tuple  # action keys, None separators, or nested MenuSpec
    key: str = ""

@dataclass(frozen=True)
class SourceSpec:
    label: str
    placeholder: str
    key: str = "source_edit"
    tooltip: str = ""
    on_submit: str = ""
    normalize: str = ""
    on_drop: str = ""
    object_name: str = "sourceEntry"
    browse_action: str = ""
    normalize_dialog: bool = True
    additional_actions: tuple = ()
    status_key: str = ""
    change_callback: str = ""
    file_suffixes: tuple = ()
    files_callback: str = ""
    files_available_callback: str = ""
    selector_key: str = ""
    selector_label: str = ""
    selector_action: str = ""
    selector_activated: str = ""
    selector_submit: str = ""
    text_changed_callback: str = ""

@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    kind: str
    choices: tuple = ()
    minimum: int = 0
    maximum: int = 100
    tooltip: str = ""
    action: str = ""
    object_name: str = ""
    change_callback: str = ""
    suffix: str = ""

@dataclass(frozen=True)
class ConfigurationSpec:
    heading: str
    fields: tuple[FieldSpec, ...]
    destination_label: str = "Current save path:"
    folder_actions: tuple[str, str] = ("open_folder_action", "choose_folder_action")
    clear_action: str = "clear_log_action"
    export_menu: str = "export_logs_menu"
    export_label: str = "Export Logs"
    destination_key: str = "download_folder"
    destination_edit_key: str = ""
    auxiliary_heading: str = "LOGS"

@dataclass(frozen=True)
class PreviewSpec:
    key: str
    placeholder: str = ""
    selection_callback: str = ""
    external_links: bool = False
    plain_text: bool = False
    maximum_blocks: int = 20000
    stretch_factors: tuple[int, int] = (2, 1)

@dataclass(frozen=True)
class ReviewSpec:
    key: str
    label: str
    kind: str
    widget_key: str
    search_key: str = ""
    search_placeholder: str = ""
    search_callback: str = ""
    columns: tuple[str, ...] = ()
    widths: tuple[int, ...] = ()
    placeholder: str = ""
    preview: PreviewSpec | None = None
    object_name: str = ""
    search_object_name: str = ""
    sorting_enabled: bool = True
    context_callback: str = ""
    extended_selection: bool = False
    selection_callback: str = ""
    double_click_callback: str = ""
    flat_tree: bool = False
    alternating_rows: bool = False
    all_columns_focus: bool = False

@dataclass(frozen=True)
class StatusSpec:
    key: str
    text: str

@dataclass(frozen=True)
class WorkspaceSpec:
    engine_id: str
    controller: type
    source: SourceSpec
    configuration: ConfigurationSpec
    review: tuple[ReviewSpec, ...]
    actions: tuple[ActionSpec, ...]
    file_menu: MenuSpec
    operation_menu: MenuSpec
    status: tuple[StatusSpec, ...]
    start_action: str = "start_action"
    stop_action: str = "stop_action"
    default_review: str = ""
    action_groups: tuple[ActionGroupSpec, ...] = ()
    help_entries: tuple = ()
    secondary_actions: tuple = ()
    review_heading_key: str = ""
    review_heading_text: str = ""
    review_search_key: str = ""
    review_search_placeholder: str = ""
    review_search_callback: str = ""
    review_changed_callback: str = ""
    view_entries: tuple = ()
    progress_text_visible: bool = False

LAYOUTS = ((1, "Top", "Ctrl+1"), (4, "Right Sidebar", "Ctrl+2"),
           (2, "Bottom", "Ctrl+3"), (3, "Left Sidebar", "Ctrl+4"))


def validate_workspace(spec, engine_id):
    if type(spec) is not WorkspaceSpec or spec.engine_id != engine_id:
        raise TypeError("API 3 requires a WorkspaceSpec for the selected engine")
    if not isinstance(spec.controller, type):
        raise TypeError("Controller must be a class")
    keys = [p.key for p in spec.review]
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("Review pages require unique stable keys")
    if spec.default_review and spec.default_review not in keys:
        raise ValueError("Unknown default review page")
    if any(p.kind not in ("tree", "table", "log") for p in spec.review):
        raise ValueError("Unsupported review kind")
    if any(f.kind not in ("choice", "integer_choice", "integer", "check", "text", "action") for f in spec.configuration.fields):
        raise ValueError("Unsupported configuration field")
    action_keys = [a.key for a in spec.actions]
    if len(set(action_keys)) != len(action_keys):
        raise ValueError("Duplicate action key")
    if not {spec.start_action, spec.stop_action}.issubset(action_keys):
        raise ValueError("Missing primary start/stop actions")
    by_key = {a.key: a for a in spec.actions}
    source_actions = tuple(filter(None, (spec.source.browse_action, spec.source.selector_action, *spec.source.additional_actions)))
    if not set((*source_actions, *spec.secondary_actions)).issubset(by_key):
        raise ValueError("Unknown source or secondary action")
    if not set(spec.view_entries).issubset(by_key):
        raise ValueError("Unknown view action")
    if (spec.source.selector_action or spec.source.selector_activated or spec.source.selector_submit) and not spec.source.selector_key:
        raise ValueError("Source selector requires a widget key")
    if spec.review_search_callback and not spec.review_search_key:
        raise ValueError("Shared review search requires a widget key")
    if bool(spec.source.file_suffixes) != bool(spec.source.files_callback):
        raise ValueError("Local file source requires suffixes and a callback")
    if spec.source.file_suffixes and spec.source.normalize:
        raise ValueError("A local file source cannot also be a URL source")
    if spec.source.file_suffixes and any(not isinstance(s, str) or not s.startswith(".") for s in spec.source.file_suffixes):
        raise ValueError("Invalid local file source suffix")
    grouped_actions = set()
    grouped_keys = set()
    for group in spec.action_groups:
        if not group.key or group.key in grouped_keys or group.key in by_key:
            raise ValueError("Duplicate or empty action-group key")
        grouped_keys.add(group.key)
        values = set()
        if not group.members:
            raise ValueError("Empty action group")
        for value, action_key in group.members:
            if value in values or action_key in grouped_actions:
                raise ValueError("Duplicate action-group value or member")
            if action_key not in by_key or not by_key[action_key].checkable:
                raise ValueError("Action groups require declared checkable actions")
            values.add(value)
            grouped_actions.add(action_key)
    return spec


# CPython 3.13+ inserts the last two metadata entries even in plain classes.
# Treat only interpreter-owned metadata as non-overrides; do not exempt arbitrary dunders.
_CLASS_METADATA = frozenset({
    "__module__", "__doc__", "__dict__", "__weakref__", "__annotations__",
    "__qualname__", "__firstlineno__", "__static_attributes__",
})


def validate_controller_members(controller, framework_classes, *, ignored_classes=()):
    """Dependency-free guard; actual framework methods remain protected."""
    protected = set().union(*(vars(cls) for cls in framework_classes))
    for cls in controller.__mro__:
        if cls is object or cls in ignored_classes:
            continue
        overlap = (protected & vars(cls).keys()) - _CLASS_METADATA
        if overlap:
            raise TypeError(f"Controller overrides framework presentation: {sorted(overlap)}")


def choice_pairs(choices):
    """A plain label retains the API 3 string semantics; a pair carries typed data."""
    for choice in choices:
        if isinstance(choice, (tuple, list)):
            if len(choice) != 2:
                raise ValueError("A choice pair must be (label, value)")
            label, value = choice
        else:
            label, value = str(choice), str(choice)
        yield str(label), value
