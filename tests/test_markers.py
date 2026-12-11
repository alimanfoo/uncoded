"""Marker completeness: the code map, the stubs and the skills carry the marker.

The docs maps' marker is checked in test_docs_map.py.
"""

from uncoded.code_map import build_code_maps
from uncoded.extract import PythonFile, _extract_python_file
from uncoded.markers import GENERATED_MARKER
from uncoded.skill import _SKILLS, _render_content
from uncoded.stubs import _render_stub


class TestMarkerCompleteness:
    def test_code_maps_carry_marker(self):
        python_file = _extract_python_file(source="x = 1\n", rel_path="src/x.py")
        project, directories = build_code_maps(python_files=[python_file])
        assert directories
        assert all(
            GENERATED_MARKER in text for text in (project, *directories.values())
        )

    def test_stub_carries_marker(self):
        assert GENERATED_MARKER in _render_stub(python_file=PythonFile(rel_path="x.py"))

    def test_skill_carries_marker(self):
        assert GENERATED_MARKER in _render_content(skill=_SKILLS[0])
