"""Marker completeness: the code map, the stubs and the skills carry the marker.

The docs maps' marker is checked in test_docs_map.py.
"""

from uncoded.code_map import render_code_map
from uncoded.extract import PythonFile
from uncoded.markers import GENERATED_MARKER
from uncoded.skill import _SKILLS, _render_content
from uncoded.stubs import _render_stub


class TestMarkerCompleteness:
    def test_code_map_carries_marker(self):
        assert GENERATED_MARKER in render_code_map(mapping={})

    def test_stub_carries_marker(self):
        assert GENERATED_MARKER in _render_stub(python_file=PythonFile(rel_path="x.py"))

    def test_skill_carries_marker(self):
        assert GENERATED_MARKER in _render_content(skill=_SKILLS[0])
