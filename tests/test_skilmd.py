from __future__ import annotations

from pathlib import Path
import textwrap
import pytest


# ── Parser tests ──────────────────────────────────────────────────────────────

def test_parse_cpp_classes():
    from skilmd.parser import _parse_cpp
    content = textwrap.dedent("""\
        class TaskManager {
        public:
            int add_task(const std::string& title);
        };
        struct Task {
            int id;
        };
        enum class Priority { LOW, MEDIUM, HIGH };
    """)
    signal = _parse_cpp(content, "src/task_manager.hpp")
    assert "TaskManager" in signal.classes
    assert "Task" in signal.classes
    assert "Priority" in signal.enums


def test_parse_cpp_includes():
    from skilmd.parser import _parse_cpp
    content = '#include <string>\n#include "task.hpp"\n'
    signal = _parse_cpp(content, "src/main.cpp")
    assert "string" in signal.includes
    assert "task.hpp" in signal.includes


def test_parse_python_classes():
    from skilmd.parser import _parse_python
    content = textwrap.dedent("""\
        class TaskManager:
            def add_task(self, title: str) -> int:
                pass
            def remove_task(self, id: int) -> bool:
                pass
        def helper():
            pass
    """)
    signal = _parse_python(content, "task_manager.py")
    assert "TaskManager" in signal.classes
    assert "add_task" in signal.functions
    assert "helper" in signal.functions


def test_detect_language_cpp(tmp_path):
    from skilmd.parser import detect_language
    (tmp_path / "main.cpp").write_text("int main(){}")
    (tmp_path / "task.hpp").write_text("struct Task{};")
    assert detect_language(tmp_path) == "cpp"


def test_is_test_file():
    from skilmd.parser import is_test_file
    assert is_test_file(Path("tests/test_task.cpp"))
    assert is_test_file(Path("test_manager.py"))
    assert not is_test_file(Path("src/task.cpp"))


# ── Diff parser tests ─────────────────────────────────────────────────────────

SAMPLE_DIFF = textwrap.dedent("""\
    diff --git a/src/task.hpp b/src/task.hpp
    index 1234567..abcdefg 100644
    --- a/src/task.hpp
    +++ b/src/task.hpp
    @@ -10,6 +10,8 @@ struct Task {
         std::string title;
    +    std::string tags;
    +    bool is_pinned;
         Priority priority;
    diff --git a/src/task_manager.cpp b/src/task_manager.cpp
    index 1234567..abcdefg 100644
    --- a/src/task_manager.cpp
    +++ b/src/task_manager.cpp
    @@ -1,5 +1,10 @@
     #include "task_manager.hpp"
    +
    +std::vector<Task> TaskManager::get_pinned_tasks() const {
    +    std::vector<Task> result;
    +    for (const auto& task : tasks_) {
    +        if (task.is_pinned) result.push_back(task);
    +    }
    +    return result;
    +}
""")


def test_diff_parser_detects_modified_files():
    from skilmd.parser.diff_parser import parse_diff
    signal = parse_diff(SAMPLE_DIFF)
    assert any("task" in f for f in signal.modified_files)


def test_diff_parser_detects_added_symbols():
    from skilmd.parser.diff_parser import parse_diff
    signal = parse_diff(SAMPLE_DIFF)
    # get_pinned_tasks should be detected as added
    all_symbols = signal.added_symbols + signal.modified_symbols
    assert any("pinned" in s.lower() or "get_pinned" in s for s in all_symbols)


def test_diff_infers_affected_sections():
    from skilmd.parser.diff_parser import parse_diff
    signal = parse_diff(SAMPLE_DIFF)
    assert len(signal.affected_sections) > 0


# ── Config tests ──────────────────────────────────────────────────────────────

def test_load_config_defaults(tmp_path):
    from skilmd.config import load_config
    config = load_config(tmp_path)
    assert config.synthesis_provider == "openai"
    assert config.output_file == "SKILL.md"
    assert ".git" in config.exclude_paths


def test_write_and_load_config(tmp_path):
    from skilmd.config import write_default_config, load_config
    write_default_config(tmp_path)
    config = load_config(tmp_path)
    assert config.output_file == "SKILL.md"
    assert config.language == "auto"


def test_config_project_name_from_dir(tmp_path):
    from skilmd.config import load_config
    config = load_config(tmp_path)
    assert config.project_name == tmp_path.name


# ── Scan codebase tests ───────────────────────────────────────────────────────

def test_scan_codebase_finds_cpp_files(tmp_path):
    from skilmd.parser import scan_codebase
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "task.hpp").write_text("struct Task { int id; };")
    (tmp_path / "src" / "main.cpp").write_text("int main() { return 0; }")
    (tmp_path / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.14)")

    files, entry_points, build_files, test_files = scan_codebase(
        project_root=tmp_path,
        include_paths=["."],
        exclude_paths=[".git"],
        language="cpp",
    )

    assert len(files) >= 2
    assert any("main.cpp" in e for e in entry_points)
    assert any("CMakeLists" in b for b in build_files)


def test_scan_codebase_excludes_paths(tmp_path):
    from skilmd.parser import scan_codebase
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "task.cpp").write_text("// real code")
    (tmp_path / "thirdparty").mkdir()
    (tmp_path / "thirdparty" / "vendor.cpp").write_text("// vendor")

    files, _, _, _ = scan_codebase(
        project_root=tmp_path,
        include_paths=["."],
        exclude_paths=["thirdparty"],
        language="cpp",
    )

    paths = [f.path for f in files]
    assert not any("thirdparty" in p for p in paths)
    assert any("task.cpp" in p for p in paths)
