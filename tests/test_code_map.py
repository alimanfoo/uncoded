import textwrap
from pathlib import Path

import yaml

from uncoded.code_map import _CODE_MAP_HEADER, build_code_maps
from uncoded.extract import _extract_python_file


def _maps(*, sources):
    """Build code maps from project-relative paths and Python source."""
    return build_code_maps(
        python_files=[
            _extract_python_file(source=textwrap.dedent(source), rel_path=rel_path)
            for rel_path, source in sources.items()
        ]
    )


def _map(*, sources):
    project, _ = _maps(sources=sources)
    return yaml.safe_load(project)


class TestBuildCodeMap:
    def test_single_file(self):
        result = _map(
            sources={
                "src/mypackage/core.py": """\
                class Engine:
                    def run(self): ...
                    def stop(self): ...

                def start(): ...
            """
            }
        )

        core = result["src/"]["mypackage/"]["core.py"]
        assert core["Engine"] == {"run": None, "stop": None}
        assert core["start"] is None

    def test_nested_subpackage(self):
        result = _map(
            sources={
                "src/mypackage/core.py": "def start(): ...\n",
                "src/mypackage/utils/helpers.py": "def format_output(): ...\n",
            }
        )

        pkg = result["src/"]["mypackage/"]
        assert pkg["core.py"] == {"start": None}
        assert pkg["utils/"]["helpers.py"] == {"format_output": None}

    def test_class_with_assignments_properties_and_methods(self):
        result = _map(
            sources={
                "src/pkg/models.py": """\
                class User:
                    def save(self): ...

                    name: str

                    @property
                    def email(self) -> str: ...
            """
            }
        )

        members = result["src/"]["pkg/"]["models.py"]["User"]
        assert list(members) == ["save", "name", "email"]
        assert all(value is None for value in members.values())

    def test_class_with_no_members(self):
        result = _map(sources={"src/pkg/types.py": "class Marker: ...\n"})

        assert result["src/"]["pkg/"]["types.py"]["Marker"] is None

    def test_lists_symbols_in_file_order(self):
        result = _map(
            sources={
                "src/pkg/settings.py": """\
                def load(): ...
                class Settings: ...
                TIMEOUT = 30
                type Ids = list[int]
                MAX_RETRIES: int
            """
            }
        )

        file_entry = result["src/"]["pkg/"]["settings.py"]
        assert list(file_entry) == ["load", "Settings", "TIMEOUT", "Ids", "MAX_RETRIES"]

    def test_name_defined_twice_is_listed_once(self):
        result = _map(
            sources={
                "src/shapes.py": """\
                class Shape:
                    def scale(self): ...
                    def scale(self, factor): ...

                def area(): ...
                def area(width): ...
            """
            }
        )

        assert result["src/"]["shapes.py"] == {"Shape": {"scale": None}, "area": None}

    def test_keeps_the_kind_of_the_later_definition(self):
        result = _map(
            sources={
                "redefined.py": """\
                class Shape:
                    def scale(self): ...

                Shape = 1

                def area(): ...

                class area:
                    def compute(self): ...

                class Point:
                    x = 0

                class Point:
                    y = 0
            """
            }
        )

        assert result["redefined.py"] == {
            "Shape": None,
            "area": {"compute": None},
            "Point": {"y": None},
        }


class TestCodeMapOutput:
    def test_preserves_insertion_order(self):
        project, _ = _maps(
            sources={
                "src/pkg/zebra.py": "def z_func(): ...\n",
                "src/pkg/alpha.py": "def a_func(): ...\n",
            }
        )
        assert project.index("zebra.py") < project.index("alpha.py")

    def test_function_renders_without_null(self):
        project, _ = _maps(sources={"src/pkg/utils.py": "def compute(): ...\n"})

        assert "compute:\n" in project

    def test_project_and_directory_maps_share_the_zoom_header(self):
        project, directories = _maps(
            sources={"src/pkg/utils.py": "def compute(): ...\n"}
        )
        for output in (project, *directories.values()):
            assert output.startswith(_CODE_MAP_HEADER)
            assert ".uncoded/code/<project-relative-directory>.yaml" in output
            assert "the file's stub under .uncoded/code/" in output

    def test_directory_maps_use_keys_relative_to_each_directory(self):
        _, directories = _maps(sources={"src/pkg/core.py": "def start(): ...\n"})

        assert directories.keys() == {Path("src.yaml"), Path("src/pkg.yaml")}
        assert yaml.safe_load(directories[Path("src.yaml")]) == {
            "pkg/": {"core.py": {"start": None}}
        }
        assert yaml.safe_load(directories[Path("src/pkg.yaml")]) == {
            "core.py": {"start": None}
        }

    def test_folds_class_members_into_a_symbol_count(self):
        methods = "".join(
            f"    def method_with_a_long_name_{i}(self): ...\n" for i in range(1_000)
        )
        result = _map(
            sources={"engine.py": f"class Engine:\n{methods}\ndef start(): ...\n"}
        )

        assert result == {"engine.py": {"Engine": "1000 symbols", "start": None}}

    def test_folds_a_whole_file_and_counts_members(self):
        functions = "".join(
            f"def function_with_a_long_name_{i}(): ...\n" for i in range(1_000)
        )
        result = _map(
            sources={
                "engine.py": f"class Engine:\n    def run(self): ...\n{functions}",
                "simple.py": "def start(): ...\n",
            }
        )

        assert result == {"engine.py": "1002 symbols", "simple.py": {"start": None}}
