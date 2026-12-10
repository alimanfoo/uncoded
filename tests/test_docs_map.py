from pathlib import Path

import yaml

from uncoded import docs_map, map_tree
from uncoded.docs_map import (
    _extract_headings,
    _file_headings,
    _read_doc_files,
    build_docs_index,
)
from uncoded.markers import GENERATED_MARKER


class TestExtractHeadings:
    def test_empty_text(self):
        assert _extract_headings(text="") == []

    def test_h1_through_h6(self):
        text = "# One\n## Two\n### Three\n#### Four\n##### Five\n###### Six\n"
        assert _extract_headings(text=text) == [
            (1, "One"),
            (2, "Two"),
            (3, "Three"),
            (4, "Four"),
            (5, "Five"),
            (6, "Six"),
        ]

    def test_trailing_hashes_stripped(self):
        assert _extract_headings(text="## Closed ##\n") == [(2, "Closed")]

    def test_trailing_hashes_with_surrounding_spaces_stripped(self):
        assert _extract_headings(text="## Title ## \n") == [(2, "Title")]

    def test_trailing_hashes_multiple_stripped(self):
        assert _extract_headings(text="## Done ###\n") == [(2, "Done")]

    def test_hash_attached_to_word_preserved(self):
        assert _extract_headings(text="# C#\n") == [(1, "C#")]

    def test_multiple_hashes_attached_to_words_preserved(self):
        assert _extract_headings(text="## C# vs F#\n") == [(2, "C# vs F#")]

    def test_hash_attached_to_word_with_closing_sequence(self):
        assert _extract_headings(text="## C# intro ##\n") == [(2, "C# intro")]

    def test_seven_hashes_not_a_heading(self):
        assert _extract_headings(text="####### Too many\n") == []

    def test_no_space_after_hash_not_a_heading(self):
        assert _extract_headings(text="##NoSpace\n") == []

    def test_hash_only_not_a_heading(self):
        # A lone # with no space and no title.
        assert _extract_headings(text="#\n") == []

    def test_empty_title_not_a_heading(self):
        # Trailing-# strip leaves an empty title.
        assert _extract_headings(text="# #\n") == []

    def test_setext_underline_equals_not_a_heading(self):
        assert _extract_headings(text="Title\n=====\n") == []

    def test_setext_underline_dashes_not_a_heading(self):
        assert _extract_headings(text="Other\n-----\n") == []

    def test_backtick_fence_suppresses_headings(self):
        text = "# Before\n```\n# Inside\n```\n# After\n"
        assert _extract_headings(text=text) == [(1, "Before"), (1, "After")]

    def test_tilde_fence_suppresses_headings(self):
        text = "# Before\n~~~\n# Inside\n~~~\n# After\n"
        assert _extract_headings(text=text) == [(1, "Before"), (1, "After")]

    def test_fence_with_info_string(self):
        text = "# Before\n```python\n# Inside\n```\n# After\n"
        assert _extract_headings(text=text) == [(1, "Before"), (1, "After")]

    def test_shorter_fence_does_not_close_fence(self):
        text = "````\n```\n# Inside\n````\n# After\n"
        assert _extract_headings(text=text) == [(1, "After")]

    def test_fence_with_info_string_does_not_close_fence(self):
        text = "```\n```python\n# Inside\n```\n"
        assert _extract_headings(text=text) == []

    def test_unclosed_fence_suppresses_rest_of_file(self):
        text = "# Before\n```\n# Never seen\n"
        assert _extract_headings(text=text) == [(1, "Before")]

    def test_tilde_does_not_close_backtick_fence(self):
        text = "# Before\n```\n# Inside\n~~~\n# Still inside\n```\n# After\n"
        assert _extract_headings(text=text) == [(1, "Before"), (1, "After")]

    def test_backtick_does_not_close_tilde_fence(self):
        text = "# Before\n~~~\n# Inside\n```\n# Still inside\n~~~\n# After\n"
        assert _extract_headings(text=text) == [(1, "Before"), (1, "After")]

    def test_preserves_order(self):
        text = "# A\n## B\n# C\n"
        assert _extract_headings(text=text) == [(1, "A"), (2, "B"), (1, "C")]

    def test_title_with_special_chars(self):
        assert _extract_headings(text="## Hello, World!\n") == [(2, "Hello, World!")]

    def test_heading_indented_by_three_spaces(self):
        assert _extract_headings(text="   # Indented\n") == [(1, "Indented")]

    def test_heading_inside_html_comment_block_is_not_a_heading(self):
        text = "<!--\n# Inside\n-->\n# After\n"
        assert _extract_headings(text=text) == [(1, "After")]

    def test_yaml_front_matter_has_no_heading(self):
        text = "---\ntitle: Example\n---\n"
        assert _extract_headings(text=text) == []


class TestReadDocFiles:
    def test_single_file_root(self, *, tmp_path):
        md = tmp_path / "README.md"
        md.write_text("# Hello\n", encoding="utf-8")
        results, _skipped = _read_doc_files(doc_roots=[md], project_directory=tmp_path)
        assert results == {"README.md": {"Hello": None}}

    def test_directory_walk_sorted(self, *, tmp_path):
        (tmp_path / "z.md").write_text("z", encoding="utf-8")
        (tmp_path / "a.md").write_text("a", encoding="utf-8")
        results, _skipped = _read_doc_files(
            doc_roots=[tmp_path], project_directory=tmp_path
        )
        assert list(results) == ["a.md", "z.md"]

    def test_directory_excludes_non_md(self, *, tmp_path):
        (tmp_path / "guide.md").write_text("# Guide\n", encoding="utf-8")
        (tmp_path / "notes.txt").write_text("some text", encoding="utf-8")
        results, _skipped = _read_doc_files(
            doc_roots=[tmp_path], project_directory=tmp_path
        )
        assert list(results) == ["guide.md"]

    def test_directory_nested_subdir(self, *, tmp_path):
        sub = tmp_path / "docs"
        sub.mkdir()
        (sub / "guide.md").write_text("# Guide\n", encoding="utf-8")
        results, _skipped = _read_doc_files(
            doc_roots=[tmp_path], project_directory=tmp_path
        )
        assert list(results) == ["docs/guide.md"]

    def test_lists_file_relative_to_project_directory(self, *, tmp_path):
        docs = tmp_path / "docs"
        docs.mkdir()
        (docs / "a.md").write_text("", encoding="utf-8")
        results, _skipped = _read_doc_files(
            doc_roots=[docs], project_directory=tmp_path
        )
        assert list(results) == ["docs/a.md"]

    def test_skips_non_utf8_file(self, *, tmp_path):
        # A file with invalid UTF-8 bytes must be skipped; other files in the
        # same directory must still be read.
        guide = tmp_path / "docs" / "guide"
        guide.mkdir(parents=True)
        (guide / "good.md").write_text("# Good\n", encoding="utf-8")
        (guide / "bad.md").write_bytes(b"\xff\xfe not utf-8")
        results, skipped = _read_doc_files(
            doc_roots=[tmp_path / "docs"], project_directory=tmp_path
        )
        assert list(results) == ["docs/guide/good.md"]
        assert list(skipped) == ["docs/guide/bad.md"]

    def test_skips_unreadable_file_with_reason(self, *, tmp_path):
        # A directory whose name ends in .md cannot be read as a file. The
        # reason leaves out the error's own copy of the path, which would use
        # the system's separator.
        (tmp_path / "docs" / "notes.md").mkdir(parents=True)
        results, skipped = _read_doc_files(
            doc_roots=[tmp_path / "docs"], project_directory=tmp_path
        )
        assert results == {}
        assert list(skipped) == ["docs/notes.md"]
        assert skipped["docs/notes.md"]
        assert str(tmp_path) not in skipped["docs/notes.md"]

    def test_single_file_root_unreadable_is_skipped(self, *, tmp_path):
        # When the single-file root itself is unreadable, nothing is read and
        # the root is skipped under its project-relative path.
        (tmp_path / "docs").mkdir()
        bad = tmp_path / "docs" / "bad.md"
        bad.write_bytes(b"\xff\xfe not utf-8")
        results, skipped = _read_doc_files(doc_roots=[bad], project_directory=tmp_path)
        assert results == {}
        assert list(skipped) == ["docs/bad.md"]

    def test_bom_prefixed_file_heading_appears(self, *, tmp_path):
        # A UTF-8 BOM before the first heading must not suppress it.
        bom = b"\xef\xbb\xbf"
        (tmp_path / "guide.md").write_bytes(bom + b"# Guide\n")
        results, _skipped = _read_doc_files(
            doc_roots=[tmp_path], project_directory=tmp_path
        )
        assert results == {"guide.md": {"Guide": None}}


class TestFileHeadings:
    def test_headingless_file_maps_to_null(self):
        assert _file_headings(text="no headings here") is None

    def test_nesting_parent_child(self):
        assert _file_headings(text="# Install\n## Steps\n") == {
            "Install": {"Steps": None}
        }

    def test_level_skip_attaches_to_nearest_shallower(self):
        assert _file_headings(text="## Config\n#### Advanced\n") == {
            "Config": {"Advanced": None}
        }

    def test_heading_returns_to_same_level(self):
        assert _file_headings(text="# A\n## Sub\n# B\n") == {
            "A": {"Sub": None},
            "B": None,
        }

    def test_heading_not_starting_at_h1(self):
        assert _file_headings(text="## Setup\n### Detail\n") == {
            "Setup": {"Detail": None}
        }

    def test_duplicate_sibling_disambiguation(self):
        assert _file_headings(text="## Setup\n## Setup\n") == {
            "Setup": None,
            "Setup (2)": None,
        }

    def test_duplicate_increments_past_existing_suffix(self):
        assert _file_headings(text="## Setup\n## Setup (2)\n## Setup\n") == {
            "Setup": None,
            "Setup (2)": None,
            "Setup (3)": None,
        }


def _build_index(*, tmp_path, files):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    project_map, maps, skipped = build_docs_index(
        doc_roots=[tmp_path], project_directory=tmp_path
    )
    assert project_map is not None
    assert not skipped
    for content in [project_map, *maps.values()]:
        assert GENERATED_MARKER in content
        assert len(content.encode("utf-8")) <= map_tree._MAP_BUDGET
    return project_map, maps


def _set_budget(*, monkeypatch, mapping):
    content = map_tree.render_yaml_tree(header=docs_map._MAP_HEADER, mapping=mapping)
    monkeypatch.setattr(map_tree, "_MAP_BUDGET", len(content.encode("utf-8")))


class TestBuildDocsIndex:
    def test_empty_doc_root_has_only_a_project_map(self, *, tmp_path):
        project_map, maps = _build_index(tmp_path=tmp_path, files={})
        assert yaml.safe_load(project_map) == {}
        assert maps == {}

    def test_complete_map_keeps_order_and_relative_keys(self, *, tmp_path):
        project_map, maps = _build_index(
            tmp_path=tmp_path,
            files={
                "ref.md": "no headings",
                "docs/ref/setup.md": "# Setup\n## Config\n",
                "docs/index.md": "# Guide\n",
            },
        )
        assert project_map.split("\n\n", maxsplit=1)[1] == (
            "docs/:\n  index.md:\n    Guide:\n"
            "  ref/:\n    setup.md:\n      Setup:\n        Config:\nref.md:\n"
        )
        assert list(maps) == [Path("docs.yaml"), Path("docs/ref.yaml")]
        assert (
            yaml.safe_load(maps[Path("docs.yaml")])
            == yaml.safe_load(project_map)["docs/"]
        )
        assert yaml.safe_load(maps[Path("docs/ref.yaml")]) == {
            "setup.md": {"Setup": {"Config": None}}
        }

    def test_folds_only_as_many_files_as_needed(self, *, tmp_path, monkeypatch):
        title = "A useful heading"
        expected = {
            "a.md": {"Home": None},
            "docs/": {"guide.md": "1 heading"},
        }
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        project_map, maps = _build_index(
            tmp_path=tmp_path,
            files={"docs/guide.md": f"# {title}", "a.md": "# Home"},
        )
        assert yaml.safe_load(project_map) == expected
        assert yaml.safe_load(maps[Path("docs.yaml")]) == {"guide.md": {title: None}}

    def test_folds_deepest_heading_by_nesting_inside_the_file(
        self, *, tmp_path, monkeypatch
    ):
        title = "a long heading " * 6 + "ends here"
        expected = {
            "docs/": {"ref/": {"guide.md": {"Guide": {"One": None, "Two": None}}}},
            "home.md": {"Home": {"Branch/": "1 heading"}},
        }
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        project_map, _ = _build_index(
            tmp_path=tmp_path,
            files={
                "docs/ref/guide.md": "# Guide\n## One\n## Two\n",
                "home.md": f"# Home\n### Branch/\n#### {title}\n",
            },
        )
        assert yaml.safe_load(project_map) == expected

    def test_ties_go_to_later_key_path_inside_files(self, *, tmp_path, monkeypatch):
        title = "a long heading " * 6 + "ends here"
        expected = {"doc.md": {"Zebra": "1 heading", "Alpha": {title: None}}}
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        project_map, _ = _build_index(
            tmp_path=tmp_path,
            files={"doc.md": f"# Zebra\n## {title}\n# Alpha\n## {title}\n"},
        )
        assert yaml.safe_load(project_map) == expected

    def test_counts_previously_folded_descendants(self, *, tmp_path, monkeypatch):
        expected = {"doc.md": {"First": "2 headings"}}
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        project_map, _ = _build_index(
            tmp_path=tmp_path, files={"doc.md": "# First\n## Child\n### x\n"}
        )
        assert yaml.safe_load(project_map) == expected

    def test_folds_eligible_directory_with_most_entries_then_later_path(
        self, *, tmp_path, monkeypatch
    ):
        long_name = "reference-" + "x" * 45
        expected = {
            "a/": {f"{long_name}-{index}.md": None for index in range(2)},
            "z/": "4 files",
        }
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        files = {
            f"{branch}/{long_name}-{index}.md": "No headings"
            for branch, count in (("a", 2), ("z/nested", 3))
            for index in range(count)
        }
        files[f"z/{long_name}.md"] = "No headings"
        project_map, maps = _build_index(tmp_path=tmp_path, files=files)
        assert yaml.safe_load(project_map) == expected
        assert yaml.safe_load(maps[Path("z.yaml")]) == {
            f"{long_name}.md": None,
            "nested/": "3 files",
        }

    def test_long_key_with_children_fits_at_its_rendered_size(
        self, *, tmp_path, monkeypatch
    ):
        title = "long heading " * 12 + "ends here"
        expected = {"doc.md": {title: {"Child": None}}}
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        project_map, _ = _build_index(
            tmp_path=tmp_path, files={"doc.md": f"# {title}\n## Child\n"}
        )
        assert f"  ? {title}\n  : Child:\n" in project_map
        assert yaml.safe_load(project_map) == expected

    def test_folded_long_key_fits_at_its_rendered_size(self, *, tmp_path, monkeypatch):
        title = "long heading " * 12 + "ends here"
        expected = {"doc.md": {title: "1 heading"}}
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        project_map, _ = _build_index(
            tmp_path=tmp_path,
            files={"doc.md": f"# {title}\n## {'§' * 40}\n"},
        )
        assert f"  ? {title}\n  : 1 heading\n" in project_map
        assert yaml.safe_load(project_map) == expected

    def test_counts_direct_files_and_keeps_zoomable_children(self, *, tmp_path):
        files = {
            f"docs/reference-{'x' * 100}-{index:03}.md": "# Entry"
            for index in range(220)
        }
        files["docs/example/index.md"] = "# Example"
        project_map, maps = _build_index(tmp_path=tmp_path, files=files)
        assert yaml.safe_load(project_map) == {"docs/": "221 files"}
        directory_map = maps[Path("docs.yaml")]
        assert "List the directory to find them" in directory_map
        assert yaml.safe_load(directory_map) == {
            "./": "220 files",
            "example/": "1 file",
        }
        assert yaml.safe_load(maps[Path("docs/example.yaml")]) == {
            "index.md": {"Example": None}
        }

    def test_counts_files_and_subdirectories_when_folds_exceed_budget(
        self, *, tmp_path, monkeypatch
    ):
        expected = {"./": "1 file, 20 subdirectories"}
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        files = {f"section-{index:03}/page.md": "# Page" for index in range(20)}
        files["readme.md"] = "# Read me"
        project_map, maps = _build_index(tmp_path=tmp_path, files=files)
        assert yaml.safe_load(project_map) == expected
        assert "List the directory to find them" in project_map
        assert len(maps) == 20
        assert yaml.safe_load(maps[Path("section-000.yaml")]) == {
            "page.md": {"Page": None}
        }

    def test_counts_subdirectories_without_direct_files(self, *, tmp_path, monkeypatch):
        expected = {"./": "0 files, 20 subdirectories"}
        _set_budget(monkeypatch=monkeypatch, mapping=expected)
        files = {f"section-{index:03}/page.md": "# Page" for index in range(20)}
        project_map, maps = _build_index(tmp_path=tmp_path, files=files)
        assert yaml.safe_load(project_map) == expected
        assert len(maps) == 20


def test_map_tree_keeps_an_empty_file_mapping_at_its_rendered_size(*, monkeypatch):
    tree = {"doc.md": {}}
    _set_budget(monkeypatch=monkeypatch, mapping=tree)
    project_map, _ = map_tree.build_maps(
        tree=tree, header=docs_map._MAP_HEADER, noun="heading"
    )
    assert yaml.safe_load(project_map) == tree
