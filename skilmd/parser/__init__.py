from __future__ import annotations

import re
from pathlib import Path

from skilmd.models import FileSignal


LANGUAGE_EXTENSIONS: dict[str, list[str]] = {
    "cpp": [".cpp", ".cc", ".cxx", ".c", ".hpp", ".h", ".hxx"],
    "python": [".py"],
    "go": [".go"],
    "rust": [".rs"],
    "typescript": [".ts", ".tsx"],
    "javascript": [".js", ".jsx"],
}

LANGUAGE_FROM_EXT: dict[str, str] = {
    ext: lang
    for lang, exts in LANGUAGE_EXTENSIONS.items()
    for ext in exts
}

BUILD_FILE_PATTERNS = [
    "CMakeLists.txt", "Makefile", "*.cmake",
    "pyproject.toml", "setup.py", "setup.cfg",
    "package.json", "Cargo.toml", "go.mod",
]

TEST_PATTERNS = [
    r"test_.*\.(cpp|cc|py|go|rs|ts)$",
    r".*_test\.(cpp|cc|py|go|rs|ts)$",
    r".*\.test\.(ts|js|tsx)$",
    r".*spec\.(ts|js|tsx)$",
    r"tests?/.*",
]


def detect_language(project_root: Path) -> str:
    """Auto-detect primary language from file extensions."""
    counts: dict[str, int] = {}
    for path in project_root.rglob("*"):
        if path.is_file():
            lang = LANGUAGE_FROM_EXT.get(path.suffix.lower())
            if lang:
                counts[lang] = counts.get(lang, 0) + 1
    if not counts:
        return "unknown"
    return max(counts, key=lambda k: counts[k])


def is_test_file(path: Path) -> bool:
    path_str = str(path).replace("\\", "/")
    return any(re.search(p, path_str) for p in TEST_PATTERNS)


def is_build_file(path: Path) -> bool:
    return path.name in BUILD_FILE_PATTERNS or path.suffix == ".cmake"


# ── Language-specific parsers ──────────────────────────────────────────────────

def _parse_cpp(content: str, path: str) -> FileSignal:
    signal = FileSignal(path=path, language="cpp")

    # Classes and structs
    signal.classes = re.findall(
        r"^(?:class|struct)\s+(\w+)\s*(?::|{|;)", content, re.MULTILINE
    )

    # Enums
    signal.enums = re.findall(
        r"^enum\s+(?:class\s+)?(\w+)", content, re.MULTILINE
    )

    # Namespaces
    signal.namespaces = re.findall(
        r"^namespace\s+(\w+)", content, re.MULTILINE
    )

    # Free functions and methods (public declarations in headers)
    signal.functions = re.findall(
        r"^\s*(?:(?:static|virtual|inline|explicit|constexpr)\s+)*"
        r"(?:\w+(?:::\w+)?(?:<[^>]*>)?[\s*&]+)+"
        r"(\w+)\s*\([^)]*\)\s*(?:const\s*)?(?:noexcept\s*)?(?:override\s*)?[;{]",
        content, re.MULTILINE
    )

    # Includes
    signal.includes = re.findall(r'#include\s+[<"]([^>"]+)[>"]', content)

    return signal


def _parse_python(content: str, path: str) -> FileSignal:
    signal = FileSignal(path=path, language="python")

    signal.classes = re.findall(r"^class\s+(\w+)", content, re.MULTILINE)
    signal.functions = re.findall(r"^def\s+(\w+)", content, re.MULTILINE)
    signal.enums = re.findall(
        r"^class\s+(\w+)\s*\(\s*(?:enum\.)?Enum\s*\)", content, re.MULTILINE
    )

    return signal


def _parse_rust(content: str, path: str) -> FileSignal:
    signal = FileSignal(path=path, language="rust")

    signal.classes = re.findall(r"^(?:pub\s+)?struct\s+(\w+)", content, re.MULTILINE)
    signal.classes += re.findall(r"^(?:pub\s+)?trait\s+(\w+)", content, re.MULTILINE)
    signal.enums = re.findall(r"^(?:pub\s+)?enum\s+(\w+)", content, re.MULTILINE)
    signal.functions = re.findall(r"^(?:pub\s+)?fn\s+(\w+)", content, re.MULTILINE)

    return signal


def _parse_go(content: str, path: str) -> FileSignal:
    signal = FileSignal(path=path, language="go")

    signal.classes = re.findall(r"^type\s+(\w+)\s+struct", content, re.MULTILINE)
    signal.classes += re.findall(r"^type\s+(\w+)\s+interface", content, re.MULTILINE)
    signal.functions = re.findall(r"^func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)", content, re.MULTILINE)

    return signal


def _parse_generic(content: str, path: str, language: str) -> FileSignal:
    return FileSignal(path=path, language=language)


PARSERS = {
    "cpp": _parse_cpp,
    "python": _parse_python,
    "rust": _parse_rust,
    "go": _parse_go,
}


def parse_file(path: Path, language: str | None = None) -> FileSignal | None:
    lang = language or LANGUAGE_FROM_EXT.get(path.suffix.lower())
    if not lang:
        return None

    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return None

    parser = PARSERS.get(lang, _parse_generic)
    if lang == "unknown":
        return _parse_generic(content, str(path), lang)
    return parser(content, str(path))


def scan_codebase(
    project_root: Path,
    include_paths: list[str],
    exclude_paths: list[str],
    language: str = "auto",
    max_file_size_kb: int = 100,
) -> tuple[list[FileSignal], list[str], list[str], list[str]]:
    """
    Returns (file_signals, entry_points, build_files, test_files)
    """
    if language == "auto":
        language = detect_language(project_root)

    file_signals: list[FileSignal] = []
    entry_points: list[str] = []
    build_files: list[str] = []
    test_files_found: list[str] = []

    exclude_set = set(exclude_paths)

    def is_excluded(path: Path) -> bool:
        for part in path.parts:
            if part in exclude_set:
                return True
        return False

    valid_exts = set(
        ext for lang in LANGUAGE_EXTENSIONS.values() for ext in lang
    )

    for path in sorted(project_root.rglob("*")):
        if not path.is_file():
            continue
        if is_excluded(path.relative_to(project_root)):
            continue

        # Build files
        if is_build_file(path):
            build_files.append(str(path.relative_to(project_root)))
            continue

        # Size check
        if path.stat().st_size > max_file_size_kb * 1024:
            continue

        # Only parse known source files
        if path.suffix.lower() not in valid_exts:
            continue

        # Test files
        if is_test_file(path.relative_to(project_root)):
            test_files_found.append(str(path.relative_to(project_root)))

        signal = parse_file(path, language)
        if signal:
            signal.path = str(path.relative_to(project_root))
            file_signals.append(signal)

        # Detect entry points
        if path.name == "main.cpp" or path.name == "main.py":
            entry_points.append(str(path.relative_to(project_root)))

    return file_signals, entry_points, build_files, test_files_found
