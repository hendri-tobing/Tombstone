import textwrap
from pathlib import Path

from tombstone.models import Kind, RiskLevel
from tombstone.scanner import scan_repository


def by_name(result):
    return {(c.name, c.kind): c for c in result.candidates}


def write(root: Path, name: str, body: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(body), encoding="utf-8")


def test_sample_repo_inventory(sandbox):
    found = by_name(scan_repository(sandbox))

    for imp in ("math", "os", "sys", "zlib"):
        assert found[(imp, Kind.IMPORT)].risk is RiskLevel.SAFE
    for name, kind in [
        ("calculate_tax_2021", Kind.FUNCTION),
        ("legacy_xml_backup_serializer", Kind.FUNCTION),
        ("AbandonedGateway", Kind.CLASS),
        ("Cache.purge_stale", Kind.METHOD),
        ("normalize_amount", Kind.FUNCTION),
    ]:
        assert found[(name, kind)].risk is RiskLevel.SAFE, name
    assert found[("dynamic_dispatch_worker", Kind.FUNCTION)].risk is RiskLevel.ELEVATED
    assert found[("on_refund", Kind.FUNCTION)].risk is RiskLevel.ELEVATED
    assert found[("pycryptodome", Kind.DEPENDENCY)].risk is RiskLevel.ZOMBIE_DEP
    assert found[("lodash.template", Kind.DEPENDENCY)].ecosystem == "js"
    assert len(found) == 13


def test_live_code_is_never_flagged(sandbox):
    names = {c.name for c in scan_repository(sandbox).candidates}
    for alive in ("calculate_active_order", "format_receipt", "round_cents", "process_all",
                  "Cache", "Cache.get", "register", "run_dynamic_action", "pytest",
                  "express", "left-pad"):
        assert alive not in names


def test_twin_names_are_resolved_per_module(sandbox):
    result = scan_repository(sandbox)
    twins = [c for c in result.candidates if c.name == "normalize_amount"]
    assert [Path(c.file).name for c in twins] == ["legacy_billing.py"]


def test_callbacks_decorators_and_all(tmp_path):
    write(tmp_path, "pkg/__init__.py", "")
    write(tmp_path, "pkg/api.py", """
        __all__ = ["public"]

        def public(): ...
        def helper(): ...
        def _cb(x): return x
        def runner(items): return list(map(_cb, items))
    """)
    write(tmp_path, "pkg/main.py", """
        from pkg.api import runner
        runner([1])
    """)
    names = {c.name for c in scan_repository(tmp_path).candidates}
    assert "helper" in names
    assert "public" not in names  # exported through __all__
    assert "_cb" not in names  # passed as a value
    assert "runner" not in names


def test_dead_chain_and_self_recursion(tmp_path):
    write(tmp_path, "m.py", """
        def a(): return b()
        def b(): return a()
        def loop(n): return loop(n - 1)
        def alive(): return 1
        print(alive())
    """)
    names = {c.name for c in scan_repository(tmp_path).candidates}
    assert {"a", "b", "loop"} <= names
    assert "alive" not in names


def test_import_forms(tmp_path):
    write(tmp_path, "util.py", "def f(): return 1\n")
    write(tmp_path, "m.py", """
        import util
        import json as j
        from util import f as ff
        from collections import OrderedDict, defaultdict
        print(util.f(), defaultdict)
    """)
    found = {c.name: c for c in scan_repository(tmp_path).candidates if c.kind is Kind.IMPORT}
    assert set(found) == {"j", "ff", "OrderedDict"}
    # ff is imported as an alias and unused; util.f stays alive via util.f()
    names = {c.name for c in scan_repository(tmp_path).candidates}
    assert "f" not in names


def test_reflection_is_generic_not_hardcoded(tmp_path):
    write(tmp_path, "m.py", """
        def cmd_start(): ...
        def cmd_stop(): ...
        def other(): ...
        def dispatch(name):
            return getattr(__import__(__name__), "cmd_" + name)()
        dispatch("start")
    """)
    risk = {c.name: c.risk for c in scan_repository(tmp_path).candidates}
    assert risk["cmd_start"] is RiskLevel.ELEVATED
    assert risk["cmd_stop"] is RiskLevel.ELEVATED
    assert risk["other"] is RiskLevel.SAFE


def test_string_literal_registry_marks_elevated(tmp_path):
    write(tmp_path, "m.py", """
        def handler(): ...
        ROUTES = {"/x": "handler"}
    """)
    risk = {c.name: c.risk for c in scan_repository(tmp_path).candidates}
    assert risk["handler"] is RiskLevel.ELEVATED


def test_method_rules(tmp_path):
    write(tmp_path, "m.py", """
        class Plain:
            def used(self): ...
            def unused(self): ...
        class Child(Exception):
            def unused_override(self): ...
        Plain().used()
        Child()
    """)
    risk = {c.name: c.risk for c in scan_repository(tmp_path).candidates}
    assert risk["Plain.unused"] is RiskLevel.SAFE
    assert risk["Child.unused_override"] is RiskLevel.ELEVATED
    assert "Plain.used" not in risk


def test_only_elevated_dependents_are_kept_alive(tmp_path):
    write(tmp_path, "m.py", """
        import functools

        def helper(): return 1

        @functools.singledispatch
        def maybe_alive(): return helper()
    """)
    names = {c.name: c.risk for c in scan_repository(tmp_path).candidates}
    assert "helper" not in names  # only used by a possibly-alive function


def test_python_deps_use_import_names_and_skip_tooling(tmp_path):
    write(tmp_path, "requirements.txt", """
        pyyaml==6.0
        requests>=2  # unused
        pytest-cov
        some-ghost-pkg[extra]==1.0 ; python_version > "3"
        -r other.txt
    """)
    write(tmp_path, "app.py", "import yaml\nprint(yaml)\n")
    deps = [c.name for c in scan_repository(tmp_path).candidates if c.kind is Kind.DEPENDENCY]
    assert deps == ["requests", "some-ghost-pkg"]


def test_js_deps_forms(tmp_path):
    write(tmp_path, "package.json", """\
        {
          "dependencies": {
            "a": "1",
            "@scope/b": "1",
            "c": "1",
            "d": "1",
            "e": "1",
            "dead": "1"
          }
        }
        """)
    write(tmp_path, "src/x.js", """
        const a = require('a');
        import b from '@scope/b/sub';
        const c = await import("c");
        import 'd';
        // require('dead')
    """)
    write(tmp_path, "src/y.ts", "export * from 'e';\n")
    deps = [c.name for c in scan_repository(tmp_path).candidates if c.kind is Kind.DEPENDENCY]
    assert deps == ["dead"]


def test_ambiguous_module_names_never_mark_live_code_dead(tmp_path):
    """Two projects in one repo both define `app.py`; imports could mean either."""
    for proj in ("old", "new"):
        write(tmp_path, f"{proj}/app.py", """
            def used(): return 1
            def truly_dead(): return 2
        """)
        write(tmp_path, f"{proj}/test_app.py", """
            from app import used
            def test_it(): assert used() == 1
        """)
    names = [c.name for c in scan_repository(tmp_path).candidates]
    assert "used" not in names
    assert names.count("truly_dead") == 2


def test_methods_of_a_rescued_class_still_protect_what_they_use(tmp_path):
    """A class only reachable through a possibly-alive command must not hide its methods' needs."""
    write(tmp_path, "cli.py", """
        def command(fn): return fn

        @command
        def ui():
            from app import App
            App().run()
    """)
    write(tmp_path, "screens.py", "class Screen: ...\n")
    write(tmp_path, "app.py", """
        from screens import Screen

        class Base: ...

        class App(Base):
            def run(self): ...
            def action_open(self): return Screen()
    """)
    names = {c.name for c in scan_repository(tmp_path).candidates}
    assert "Screen" not in names
    assert "App" not in names


def test_dead_class_with_dead_methods_is_one_entry(tmp_path):
    write(tmp_path, "m.py", """
        class Gone:
            def a(self): ...
            def b(self): ...
    """)
    names = [c.name for c in scan_repository(tmp_path).candidates]
    assert names == ["Gone"]
