"""API 3 contract and real Qt fixture; no network or known-engine assumptions."""
import ast
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from felina_fetcher.core.workspace_spec import *
from felina_fetcher.core.engine_registry import EngineRegistry, EngineSpec
from felina_fetcher.core.payload import API_VERSION, SUPPORTED_API_VERSIONS, code_directory

class FictionalController:
    def start(self):
        self.status_message.setText("Started")
    def stop(self):
        self.status_message.setText("Stopped")
    def noop(self): pass
    def selection(self):
        self.preview.setPlainText("Selected result")

def fixture(key="unseen"):
    return WorkspaceSpec(key, FictionalController,
        SourceSpec("Search archive:", "Example", on_submit="start"),
        ConfigurationSpec("OPTIONS", (
            FieldSpec("count_input", "Limit", "integer", minimum=1, maximum=99),
            FieldSpec("mode_input", "Mode", "choice", choices=("A", "B")),
            FieldSpec("include_input", "Include", "check"),
        )),
        (ReviewSpec("items", "Items", "table", "result_table", columns=("Name", "Type"),
             preview=PreviewSpec("preview", "Select an item", "selection")),
         ReviewSpec("activity", "Activity", "log", "log")),
        (ActionSpec("start_action", "Start Fetch", "start", "F5"),
         ActionSpec("stop_action", "Stop Fetch", "stop", "Shift+F5"),
         ActionSpec("open_folder_action", "Open", "noop"),
         ActionSpec("choose_folder_action", "Choose", "noop"),
         ActionSpec("clear_log_action", "Clear", "noop"),
         ActionSpec("export_action", "Export", "noop")),
        MenuSpec("&File", ("open_folder_action", "choose_folder_action")),
        MenuSpec("&Fetch", ("start_action", "stop_action", "clear_log_action",
                 MenuSpec("Export", ("export_action",), "export_logs_menu"))),
        (StatusSpec("total", "Results: 0"),), default_review="items")

class ContractTests(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(API_VERSION, 3)
        self.assertEqual(SUPPORTED_API_VERSIONS, (3,))
    def test_semantic_shortcut_order(self):
        self.assertEqual([(name, key) for _,name,key in LAYOUTS],
                         [("Top","Ctrl+1"),("Right Sidebar","Ctrl+2"),
                          ("Bottom","Ctrl+3"),("Left Sidebar","Ctrl+4")])
        self.assertEqual([m for m,_,_ in LAYOUTS], [1,4,2,3])
    def test_descriptor_identity(self):
        spec=fixture()
        self.assertIs(validate_workspace(spec,"unseen"),spec)
        with self.assertRaises(TypeError): validate_workspace(spec,"different")
        with self.assertRaises(TypeError): validate_workspace(object(),"unseen")
    def test_controller_guard_python_metadata_and_real_collision(self):
        class Framework:
            def _build_ui(self): self.field = 1
        class Controller:
            def operate(self): self.value = 2
        # On Python 3.13+ these attributes really occur in vars(); on older
        # Python simulate the exact names, to cover both runtimes.
        for name in ("__firstlineno__", "__static_attributes__"):
            if name not in vars(Framework):
                setattr(Framework,name,())
                setattr(Controller,name,())
        validate_controller_members(Controller,(Framework,))
        class Invalid(Controller):
            def _build_ui(self): pass
        with self.assertRaisesRegex(TypeError,"_build_ui"):
            validate_controller_members(Invalid,(Framework,))
        class InvalidConstructor(Controller):
            def __init__(self): pass
        class WithConstructor:
            def __init__(self): pass
        with self.assertRaisesRegex(TypeError,"__init__"):
            validate_controller_members(InvalidConstructor,(WithConstructor,))

    def test_typed_choices(self):
        self.assertEqual(list(choice_pairs(("A",("Shown",False),("Limit",42)))),
                         [("A","A"),("Shown",False),("Limit",42)])
        with self.assertRaises(ValueError): list(choice_pairs((("invalid",),)))

    def test_invalid_exclusive_groups(self):
        from dataclasses import replace
        spec=fixture()
        with self.assertRaises(ValueError):
            validate_workspace(replace(spec,action_groups=(ActionGroupSpec("group",(("a","start_action"),)),)),"unseen")
        with self.assertRaises(ValueError):
            validate_workspace(replace(spec,action_groups=(ActionGroupSpec("group",(("a","missing"),)),)),"unseen")

    def test_qrawlina_static_helpers_preserved(self):
        path=code_directory(Path(__file__).resolve().parents[1]/"engines/qrawlina")/"workspace.py"
        if not path.exists(): self.skipTest("external Qrawlina payload not staged")
        t=ast.parse(path.read_text())
        c=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=="QrawlinaOperations")
        static={m.name for m in c.body if isinstance(m,ast.FunctionDef)
                and any(isinstance(d,ast.Name) and d.id=="staticmethod" for d in m.decorator_list)}
        self.assertTrue({"_parse_download_types_setting","_format_file_size","_download_type",
                         "_is_download_tree_file","_lexical_path","_dialog_title"}.issubset(static))

    def test_youlina_no_independent_workspace(self):
        path=code_directory(Path(__file__).resolve().parents[1]/"engines/youlina")/"workspace.py"
        if not path.exists(): self.skipTest("external Youlina payload not staged")
        t=ast.parse(path.read_text())
        c=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=="YoulinaController")
        self.assertFalse(c.bases)
        self.assertFalse({"_build_ui","_make_view_menu","_build_log_panel","apply_layout_mode",
                          "_save_settings","show_source_dialog"} & {m.name for m in c.body if isinstance(m,ast.FunctionDef)})

    def test_generic_file_source_declarations(self):
        from dataclasses import replace
        from felina_fetcher.core.workspace_spec import SourceSpec
        spec=fixture()
        source=SourceSpec("Files", "Choose...", file_suffixes=(".csv",),
                          files_callback="noop", additional_actions=("open_folder_action",))
        valid=replace(spec, source=source, secondary_actions=("start_action",))
        self.assertIs(validate_workspace(valid,"unseen"),valid)
        for bad in (
            replace(valid,source=replace(source,files_callback="")),
            replace(valid,source=replace(source,normalize="noop")),
            replace(valid,source=replace(source,additional_actions=("unknown",))),
            replace(valid,secondary_actions=("unknown",)),
        ):
            with self.assertRaises(ValueError): validate_workspace(bad,"unseen")

    def test_sbooqydoo_no_independent_workspace(self):
        path=code_directory(Path(__file__).resolve().parents[1]/"engines/sbooqydoo")/"workspace.py"
        if not path.exists(): self.skipTest("external Sbooqydoo payload not staged")
        t=ast.parse(path.read_text())
        c=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=="SbooqydooController")
        self.assertFalse(c.bases)
        self.assertFalse({"_build_ui","_make_view_menu","_build_log_panel","apply_layout_mode",
                          "_save_settings","dragEnterEvent","dropEvent"} & {m.name for m in c.body if isinstance(m,ast.FunctionDef)})
        static={m.name for m in c.body if isinstance(m,ast.FunctionDef)
                and any(isinstance(d,ast.Name) and d.id=="staticmethod" for d in m.decorator_list)}
        self.assertTrue({"_insert_group_sorted","_safe_http_url"}.issubset(static))

    def test_framework_not_hardcoded(self):
        path=Path(__file__).resolve().parents[1]/"gui/universal_workspace.py"
        tree=ast.parse(path.read_text())
        strings=[n.value.lower() for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)]
        self.assertFalse(any(word in value for word in ("qrawlina","youlina","sbooqydoo","syndina") for value in strings if not value.startswith("framework-owned")))
    def test_controller_no_workspace(self):
        path=code_directory(Path(__file__).resolve().parents[1]/"engines/qrawlina")/"workspace.py"
        if not path.exists(): self.skipTest("external Qrawlina payload not staged")
        t=ast.parse(path.read_text())
        classes=[n for n in t.body if isinstance(n,ast.ClassDef) and n.name.startswith("Qrawlina")]
        self.assertTrue(classes)
        self.assertFalse(any(isinstance(b,ast.Name) and b.id=="QWidget" for n in classes for b in n.bases))
        forbidden={"_build_ui","_build_workflow_panel","_build_log_panel","_make_view_menu","apply_layout_mode","show_keyboard_shortcuts"}
        self.assertFalse(forbidden & {m.name for n in classes for m in n.body if isinstance(m,ast.FunctionDef)})

try:
    from PyQt6.QtWidgets import QApplication, QTableWidgetItem, QWidget
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import Qt
except ImportError:
    QApplication=None

@unittest.skipIf(QApplication is None,"PyQt6 unavailable")
class NativeFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_unknown_engine_and_shared_presentation(self):
        from felina_fetcher.gui.main_window import LindoMainWindow
        from felina_fetcher.gui.universal_workspace import UniversalWorkspace
        with tempfile.TemporaryDirectory() as d, patch("felina_fetcher.gui.main_window.discover_specs") as discover:
            specs=tuple(EngineSpec(id=key,name=key.title(),version="0.0.1",logo=Path(d)/"missing.png",
                       describe_workspace=lambda key=key: fixture(key),contract_version=3) for key in ("unseen","another"))
            discover.return_value=specs
            host=LindoMainWindow(Path(d))
            try:
                host.show(); self.app.processEvents()
                self.assertTrue(host.activate_engine("unseen"))
                w=host.active_workspace
                self.assertIsInstance(w,UniversalWorkspace)
                self.assertEqual(w.result_table.columnCount(),2)
                self.assertEqual(w.count_input.maximum(),99)
                self.assertTrue(w.log_tabs.isMovable())
                w.result_table.setRowCount(1)
                w.result_table.setItem(0,0,QTableWidgetItem("Example"))
                w.result_table.selectRow(0)
                self.assertEqual(w.preview.toPlainText(),"Selected result")
                for mode,_,key in LAYOUTS:
                    self.assertEqual(w.layout_actions[mode].shortcut().toString(),key)
                    w.layout_actions[mode].trigger()
                    self.app.processEvents()
                    self.assertEqual(w.layout_mode,mode)
                w.start_action.trigger()
                self.assertEqual(w.status_message.text(),"Started")
                self.assertTrue(host.activate_engine("another"))
                other=host.active_workspace
                self.assertEqual(other.layout_mode,3)
                self.assertTrue(w.layout_actions[3].shortcut().isEmpty())
                self.assertEqual(other.layout_actions[3].shortcut().toString(),"Ctrl+4")
                self.assertIs(type(other)._build_ui, type(w)._build_ui)
                self.assertIsInstance(other,UniversalWorkspace)
            finally:
                host.finish_workers(self.app)
                host.close()
                self.app.processEvents()

    def test_reject_widget_controller(self):
        from dataclasses import replace
        from felina_fetcher.gui.universal_workspace import create_bound_workspace
        with self.assertRaises(TypeError):
            create_bound_workspace(None,replace(fixture(),controller=QWidget),"unseen")

if __name__=="__main__": unittest.main(verbosity=2)
