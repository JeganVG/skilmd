from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


ModelProvider = Literal["openai", "anthropic", "gemini"]


@dataclass
class SkilmdConfig:
    # Project
    project_root: str = "."
    project_name: str = ""
    language: str = "auto"  # auto | cpp | python | go | rust | typescript

    # Paths
    include_paths: list[str] = field(default_factory=lambda: ["."])
    exclude_paths: list[str] = field(default_factory=lambda: [
        ".git", "__pycache__", ".venv", "node_modules",
        "thirdparty", "third_party", "vendor", "build", "dist"
    ])
    output_file: str = "SKILL.md"

    # Model - synthesis (full codebase scan, needs powerful model)
    synthesis_provider: ModelProvider = "openai"
    synthesis_model: str = "gpt-4o-mini"
    synthesis_api_key_env: str = "OPENAI_API_KEY"

    # Model - incremental (diff only, can use cheaper/faster model)
    inc_provider: ModelProvider = "openai"
    inc_model: str = "gpt-4o-mini"
    inc_api_key_env: str = "OPENAI_API_KEY"

    # Behaviour
    max_file_size_kb: int = 100   # skip files larger than this
    max_tokens_per_file: int = 4000
    skill_depth: int = 2           # how deep to go in subdirectory analysis
    git_hook: bool = False          # auto-install post-commit hook


@dataclass
class FileSignal:
    """Signals extracted from a single source file."""
    path: str
    language: str
    classes: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    enums: list[str] = field(default_factory=list)
    includes: list[str] = field(default_factory=list)
    namespaces: list[str] = field(default_factory=list)
    summary: str = ""


@dataclass
class CodebaseSnapshot:
    """Full codebase signals used for synthesis."""
    project_name: str
    language: str
    files: list[FileSignal] = field(default_factory=list)
    entry_points: list[str] = field(default_factory=list)
    build_files: list[str] = field(default_factory=list)
    test_files: list[str] = field(default_factory=list)
    domain_concepts: list[str] = field(default_factory=list)


@dataclass
class DiffSignal:
    """Signals extracted from a patch/diff."""
    added_files: list[str] = field(default_factory=list)
    removed_files: list[str] = field(default_factory=list)
    modified_files: list[str] = field(default_factory=list)
    added_symbols: list[str] = field(default_factory=list)
    removed_symbols: list[str] = field(default_factory=list)
    modified_symbols: list[str] = field(default_factory=list)
    raw_diff: str = ""
    affected_sections: list[str] = field(default_factory=list)
