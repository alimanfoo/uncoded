import textwrap
from pathlib import Path

import pytest

from uncoded.extract import (
    AssignmentSymbol,
    ClassSymbol,
    FunctionSymbol,
    Parameter,
    PropertySymbol,
    PythonFile,
    TypeAliasSymbol,
    _extract_python_file,
)
from uncoded.markers import GENERATED_MARKER
from uncoded.stubs import _render_stub, render_stubs


class TestRenderStubs:
    def test_mirrors_project_relative_paths(self):
        modules = [
            PythonFile(rel_path="src/pkg/mod.py", symbols=[FunctionSymbol(name="f")]),
            PythonFile(rel_path="tests/mod.py", symbols=[FunctionSymbol(name="g")]),
        ]

        assert render_stubs(python_files=modules) == {
            Path("src/pkg/mod.pyi"): _render_stub(python_file=modules[0]),
            Path("tests/mod.pyi"): _render_stub(python_file=modules[1]),
        }


class TestRenderStub:
    def test_header_contains_path(self):
        module = PythonFile(rel_path="src/pkg/mod.py")
        lines = _render_stub(python_file=module).splitlines()
        assert lines[0] == f"# {GENERATED_MARKER}"
        assert lines[1] == "# src/pkg/mod.py"

    def test_imports_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            imports=["import os", "from pathlib import Path"],
        )
        output = _render_stub(python_file=module)
        assert "import os\nfrom pathlib import Path\n" in output

    def test_rendered_stub_has_no_line_range_comments(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[
                AssignmentSymbol(name="VALUE", value="1"),
                FunctionSymbol(name="run"),
                ClassSymbol(
                    name="Worker",
                    members=[
                        FunctionSymbol(
                            name="work",
                            params=[Parameter("self")],
                        )
                    ],
                ),
            ],
        )
        output = _render_stub(python_file=module)
        assert "VALUE = 1\n" in output
        assert "def run(): ...\n" in output
        assert "class Worker:\n    def work(self): ...\n" in output
        assert "# L" not in output

    def test_async_function_prefix(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[FunctionSymbol(name="fetch", is_async=True)],
        )
        assert "async def fetch(): ...\n" in _render_stub(python_file=module)

    @pytest.mark.parametrize(
        ("params", "expected"),
        [
            pytest.param(
                [Parameter("x")],
                "def f(x):",
                id="regular_positional_bare",
            ),
            pytest.param(
                [Parameter("x", "str")],
                "def f(x: str):",
                id="regular_positional_annotated",
            ),
            pytest.param(
                [Parameter("*args")],
                "def f(*args):",
                id="varargs_bare",
            ),
            pytest.param(
                [Parameter("*args", "str")],
                "def f(*args: str):",
                id="varargs_annotated",
            ),
            pytest.param(
                [Parameter("**kwargs")],
                "def f(**kwargs):",
                id="kwargs_bare",
            ),
            pytest.param(
                [Parameter("**kwargs", "int")],
                "def f(**kwargs: int):",
                id="kwargs_annotated",
            ),
            pytest.param(
                [Parameter("/")],
                "def f(/):",
                id="positional_only_separator",
            ),
            pytest.param(
                [Parameter("*")],
                "def f(*):",
                id="keyword_only_separator",
            ),
        ],
    )
    def test_renders_each_kind_of_parameter(self, *, params, expected):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[FunctionSymbol(name="f", params=params)],
        )
        assert expected in _render_stub(python_file=module)

    def test_return_annotation_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[FunctionSymbol(name="f", return_annotation="str")],
        )
        assert "def f() -> str:" in _render_stub(python_file=module)

    def test_class_with_bases(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[ClassSymbol(name="Dog", bases=["Animal"])],
        )
        assert "class Dog(Animal): ...\n" in _render_stub(python_file=module)

    def test_class_with_no_members_renders_body(self):
        # A class with no members needs an explicit
        # body so the rendered stub is valid Python.
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[ClassSymbol(name="Sentinel")],
        )
        output = _render_stub(python_file=module)
        assert "class Sentinel: ...\n" in output
        compile(output, "pkg/mod.pyi", "exec")

    def test_class_assignment_with_annotation(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[
                ClassSymbol(
                    name="Record",
                    members=[AssignmentSymbol("name", annotation="str")],
                )
            ],
        )
        assert "class Record:\n    name: str\n" in _render_stub(python_file=module)

    def test_method_indented(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[
                ClassSymbol(
                    name="Foo",
                    members=[
                        FunctionSymbol(
                            name="bar",
                            params=[Parameter("self")],
                        )
                    ],
                )
            ],
        )
        output = _render_stub(python_file=module)
        assert "class Foo:\n    def bar(self): ...\n" in output

    def test_ends_with_newline(self):
        module = PythonFile(rel_path="pkg/mod.py")
        assert _render_stub(python_file=module).endswith("\n")

    def test_property_rendered_with_annotation(self):
        source = textwrap.dedent("""\
            class Config:
                @property
                def path(self) -> Path:
                    return self._path

                @path.setter
                def path(self, value: Path) -> None:
                    self._path = value
        """)
        module = _extract_python_file(source=source, rel_path="pkg/cfg.py")
        output = _render_stub(python_file=module)
        assert "class Config:\n    path: Path\n" in output
        assert "def path" not in output

    def test_property_without_annotation_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[
                ClassSymbol(
                    name="Config",
                    members=[PropertySymbol("path")],
                )
            ],
        )
        assert "class Config:\n    path\n" in _render_stub(python_file=module)

    def test_assignment_with_value_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[AssignmentSymbol(name="TIMEOUT", value="30")],
        )
        assert "TIMEOUT = 30\n" in _render_stub(python_file=module)

    def test_assignment_annotated_with_value_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[
                AssignmentSymbol(
                    name="MAX",
                    annotation="int",
                    value="3",
                )
            ],
        )
        assert "MAX: int = 3\n" in _render_stub(python_file=module)

    def test_assignment_value_too_long_elided(self):
        long_list = "[" + ", ".join(f'"item{i}"' for i in range(50)) + "]"
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[AssignmentSymbol(name="BIG", value=long_list)],
        )
        assert "BIG = ...\n" in _render_stub(python_file=module)

    def test_assignment_bare_annotation_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[AssignmentSymbol(name="FOO", annotation="int")],
        )
        output = _render_stub(python_file=module)
        assert "FOO: int\n" in output
        assert "FOO: int = " not in output

    def test_type_alias_pep695_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[TypeAliasSymbol(name="UserId", value="int")],
        )
        assert "type UserId = int\n" in _render_stub(python_file=module)

    def test_unannotated_class_assignment_rendered(self):
        module = PythonFile(
            rel_path="pkg/mod.py",
            symbols=[
                ClassSymbol(
                    name="Registry",
                    members=[AssignmentSymbol("items", value="[]")],
                )
            ],
        )
        output = _render_stub(python_file=module)
        assert "class Registry:\n    items = []\n" in output
        assert "# L" not in output

    def test_renders_valid_python_for_representative_source(self):
        source = textwrap.dedent("""\
            import os
            from pathlib import Path

            MAX: int = 3
            TIMEOUT = 30
            type Ids = list[int]

            def greet(name: str) -> str:
                return f"hi {name}"

            async def fetch(url: str) -> bytes:
                return b""

            def build(*args: str, **kwargs: int) -> None:
                pass

            def collect(*args, **kwargs):
                pass

            def separators(x, /, *, y):
                pass

            def configure(retries: int = 3) -> None:
                pass

            class Record:
                name: str
                value: int

                @property
                def display(self) -> str:
                    return self.name

                def save(self) -> None:
                    pass

            class Sentinel:
                pass

            class Dog(Animal):
                pass
        """)
        module = _extract_python_file(source=source, rel_path="pkg/representative.py")
        output = _render_stub(python_file=module)
        compile(output, "pkg/representative.pyi", "exec")

    def test_leaves_out_decorators_docstrings_and_bodies(self):
        source = textwrap.dedent("""\
            import functools

            @functools.cache
            def area(width: int, height: int = 1) -> int:
                '''Return the area.'''
                return width * height

            class Shape:
                '''A shape.'''

                @staticmethod
                def unit() -> "Shape":
                    '''Return the unit shape.'''
                    return Shape()
        """)

        output = _render_stub(
            python_file=_extract_python_file(source=source, rel_path="pkg/m.py")
        )

        assert output == (
            f"# {GENERATED_MARKER}\n"
            "# pkg/m.py\n"
            "\n"
            "import functools\n"
            "\n"
            "def area(width: int, height: int) -> int: ...\n"
            "\n"
            "class Shape:\n"
            "    def unit() -> 'Shape': ...\n"
        )

    def test_shows_each_definition_of_a_name_defined_twice(self):
        source = textwrap.dedent("""\
            def area(width): ...
            def area(width, height): ...
        """)

        output = _render_stub(
            python_file=_extract_python_file(source=source, rel_path="m.py")
        )

        assert output.endswith("def area(width): ...\ndef area(width, height): ...\n")

    def test_writes_a_redefinition_after_the_definition_it_redefines(self):
        source = textwrap.dedent("""\
            class A:
                x = 1

            A = 5
        """)

        output = _render_stub(
            python_file=_extract_python_file(source=source, rel_path="m.py")
        )

        assert output.endswith("class A:\n    x = 1\n\nA = 5\n")

    def test_writes_a_class_body_in_source_order(self):
        source = textwrap.dedent("""\
            class C:
                def x(self): pass
                x = 1
                @property
                def y(self) -> int: pass
                def z(self): pass
        """)

        output = _render_stub(
            python_file=_extract_python_file(source=source, rel_path="m.py")
        )

        assert output.endswith(
            "class C:\n"
            "    def x(self): ...\n"
            "    x = 1\n"
            "    y: int\n"
            "    def z(self): ...\n"
        )

    def test_separates_blocks_by_blank_lines_as_ruff_does(self):
        source = textwrap.dedent("""\
            import os
            X = 1
            def f(): pass
            Y = 2
            type T = int
            class A: pass
            class B: pass
            def g(): pass
            async def h(): pass
            class C:
                x = 1
                def m(self): pass
                y: int
            class D:
                z = 2
            class E: pass
            W = 3
        """)

        output = _render_stub(
            python_file=_extract_python_file(source=source, rel_path="m.py")
        )

        assert output == (
            f"# {GENERATED_MARKER}\n"
            "# m.py\n"
            "\n"
            "import os\n"
            "\n"
            "X = 1\n"
            "\n"
            "def f(): ...\n"
            "\n"
            "Y = 2\n"
            "type T = int\n"
            "\n"
            "class A: ...\n"
            "class B: ...\n"
            "\n"
            "def g(): ...\n"
            "async def h(): ...\n"
            "\n"
            "class C:\n"
            "    x = 1\n"
            "    def m(self): ...\n"
            "    y: int\n"
            "\n"
            "class D:\n"
            "    z = 2\n"
            "\n"
            "class E: ...\n"
            "\n"
            "W = 3\n"
        )
