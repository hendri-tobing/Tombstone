import ast
import json
import textwrap

import pytest

from tombstone import surgery
from tombstone.scanner import scan_repository


def scan_and_cut(tmp_path, source, filename="m.py"):
    path = tmp_path / filename
    path.write_text(textwrap.dedent(source), encoding="utf-8")
    cands = [c for c in scan_repository(tmp_path).candidates if c.file == str(path)]
    return path, cands, surgery.apply_to_text(str(path), path.read_text(), cands)


def test_decorators_comments_and_spacing(tmp_path):
    _, cands, new = scan_and_cut(tmp_path, """
        import functools


        def keep(): return 1


        # explains the dead one
        @functools.lru_cache()
        def dead(): return 2


        def also_keep(): return 3

        print(keep(), also_keep())
    """)
    assert [c.name for c in cands] == ["dead"]
    assert "dead" not in new and "explains" not in new and "lru_cache" not in new
    assert "\n\n\n\n" not in new
    assert "def also_keep" in new
    ast.parse(new)


def test_whole_file_of_dead_code(tmp_path):
    _, cands, new = scan_and_cut(tmp_path, """
        class Box:
            def only(self): ...

        def dead(): ...
    """)
    assert {c.name for c in cands} == {"Box", "dead"}
    assert new.strip() == ""



def test_class_left_with_only_dead_methods_gets_pass(tmp_path):
    (tmp_path / "sub").mkdir()
    path, cands, new = scan_and_cut(tmp_path / "sub", """
        class Box:
            def gone(self): ...
        b = Box()
    """)
    assert [c.name for c in cands] == ["Box.gone"]
    assert "pass" in new and "gone" not in new
    ast.parse(new)


def test_partial_import_rewrite(tmp_path):
    _, cands, new = scan_and_cut(tmp_path, """
        import os, sys
        from collections import OrderedDict, defaultdict
        print(sys, defaultdict)
    """)
    assert {c.name for c in cands} == {"os", "OrderedDict"}
    assert "import sys" in new and "import os" not in new
    assert "from collections import defaultdict" in new
    assert "OrderedDict" not in new


def test_stale_scan_is_refused(tmp_path):
    path, cands, _ = scan_and_cut(tmp_path, "def dead(): ...\n")
    with pytest.raises(surgery.SurgeryError):
        surgery.apply_to_text(str(path), "x = 1\n\n\ndef dead(): ...\n", cands)


def test_json_comma_handling(tmp_path):
    path = tmp_path / "package.json"
    text = '{\n  "dependencies": {\n    "a": "1",\n    "b": "1"\n  }\n}\n'
    path.write_text(text)
    (tmp_path / "x.js").write_text("require('a')\n")
    cands = [c for c in scan_repository(tmp_path).candidates]
    assert [c.name for c in cands] == ["b"]
    new = surgery.apply_to_text(str(path), text, cands)
    assert json.loads(new) == {"dependencies": {"a": "1"}}
    assert '"a": "1"\n' in new  # trailing comma removed, indentation untouched


def test_dry_run_diff():
    diff = surgery.build_diff("/x/m.py", "a\nb\n", "a\n")
    assert "-b" in diff and "a/m.py" in diff
