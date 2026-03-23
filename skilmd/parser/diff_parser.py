from __future__ import annotations

import re
from pathlib import Path

from skilmd.models import DiffSignal
from skilmd.parser import LANGUAGE_FROM_EXT, _parse_cpp, _parse_python, _parse_rust, _parse_go


def parse_diff(diff_content: str) -> DiffSignal:
    """Parse a unified diff and extract file and symbol level signals."""
    signal = DiffSignal(raw_diff=diff_content)

    # Try to use unidiff for structured parsing
    try:
        import unidiff
        patch = unidiff.PatchSet(diff_content)

        for patched_file in patch:
            source = patched_file.source_file.lstrip("a/")
            target = patched_file.target_file.lstrip("b/")

            if patched_file.is_added_file:
                signal.added_files.append(target)
            elif patched_file.is_removed_file:
                signal.removed_files.append(source)
            else:
                signal.modified_files.append(target)

            # Extract added/removed lines for symbol detection
            added_lines = "\n".join(
                str(line)[1:] for hunk in patched_file
                for line in hunk
                if line.is_added
            )
            removed_lines = "\n".join(
                str(line)[1:] for hunk in patched_file
                for line in hunk
                if line.is_removed
            )

            lang = LANGUAGE_FROM_EXT.get(Path(target).suffix.lower())
            if lang:
                added_syms = _extract_symbols(added_lines, lang)
                removed_syms = _extract_symbols(removed_lines, lang)
                signal.added_symbols.extend(added_syms)
                signal.removed_symbols.extend(removed_syms)

                # Symbols in both = modified
                modified = set(added_syms) & set(removed_syms)
                signal.modified_symbols.extend(list(modified))
                signal.added_symbols = [s for s in signal.added_symbols if s not in modified]
                signal.removed_symbols = [s for s in signal.removed_symbols if s not in modified]

    except ImportError:
        # Fallback: basic regex parsing
        _parse_diff_basic(diff_content, signal)

    # Determine affected SKILL.md sections from file paths
    signal.affected_sections = _infer_affected_sections(signal)

    return signal


def _extract_symbols(content: str, language: str) -> list[str]:
    """Extract class/function names from a block of source code."""
    symbols: list[str] = []

    if language == "cpp":
        parsed = _parse_cpp(content, "")
        symbols = parsed.classes + parsed.functions + parsed.enums
    elif language == "python":
        parsed = _parse_python(content, "")
        symbols = parsed.classes + parsed.functions
    elif language == "rust":
        parsed = _parse_rust(content, "")
        symbols = parsed.classes + parsed.functions + parsed.enums
    elif language == "go":
        parsed = _parse_go(content, "")
        symbols = parsed.classes + parsed.functions

    return [s for s in symbols if s and len(s) > 1]


def _parse_diff_basic(diff_content: str, signal: DiffSignal) -> None:
    """Basic fallback diff parser without unidiff."""
    for line in diff_content.splitlines():
        if line.startswith("--- "):
            path = line[4:].lstrip("a/").strip()
            if path != "/dev/null":
                signal.modified_files.append(path)
        elif line.startswith("+++ "):
            path = line[4:].lstrip("b/").strip()
            if path == "/dev/null":
                # previous --- was a deletion
                pass
        elif line.startswith("+") and not line.startswith("+++"):
            # Look for class/function patterns in added lines
            m = re.search(r"(?:class|struct|def|fn|func)\s+(\w+)", line)
            if m:
                signal.added_symbols.append(m.group(1))
        elif line.startswith("-") and not line.startswith("---"):
            m = re.search(r"(?:class|struct|def|fn|func)\s+(\w+)", line)
            if m:
                signal.removed_symbols.append(m.group(1))


def _infer_affected_sections(signal: DiffSignal) -> list[str]:
    """Guess which SKILL.md sections need updating based on changed files."""
    sections: set[str] = set()
    all_files = signal.added_files + signal.removed_files + signal.modified_files

    for path in all_files:
        p = path.lower().replace("\\", "/")

        if any(x in p for x in ["test", "spec"]):
            sections.add("Writing Tests")
        if any(x in p for x in ["main.cpp", "main.py", "cli", "cmd"]):
            sections.add("CLI / Entry Point")
        if any(x in p for x in ["storage", "persist", "db", "database"]):
            sections.add("Storage / Persistence")
        if any(x in p for x in ["cmake", "makefile", "build", "pyproject", "cargo"]):
            sections.add("Build & Test")
        if signal.added_symbols or signal.removed_symbols or signal.modified_symbols:
            sections.add("Core Domain Concepts")
            sections.add("Patterns to Follow")

    return list(sections)


def load_diff_file(diff_path: Path) -> str:
    """Load a diff file from disk."""
    return diff_path.read_text(encoding="utf-8", errors="ignore")
