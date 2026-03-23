from __future__ import annotations

import os
from pathlib import Path

import yaml

from skilmd.models import SkilmdConfig

CONFIG_FILE = "skilmd.yml"

DEFAULT_CONFIG_YAML = """\
# skilmd configuration
# Run `skilmd init` to generate this file

project_name: ""
language: auto   # auto | cpp | python | go | rust | typescript

include_paths:
  - .

exclude_paths:
  - .git
  - __pycache__
  - .venv
  - node_modules
  - thirdparty
  - third_party
  - vendor
  - build
  - dist

output_file: SKILL.md

# Model for full synthesis (use a powerful model here)
synthesis_provider: openai      # openai | anthropic | gemini
synthesis_model: gpt-4o-mini
synthesis_api_key_env: OPENAI_API_KEY

# Model for incremental updates (can use cheaper/faster model)
inc_provider: openai
inc_model: gpt-4o-mini
inc_api_key_env: OPENAI_API_KEY

# Behaviour
max_file_size_kb: 100
max_tokens_per_file: 4000
skill_depth: 2
git_hook: false   # set to true to auto-install post-commit hook
"""


def load_config(project_root: Path) -> SkilmdConfig:
    config_path = project_root / CONFIG_FILE
    if not config_path.exists():
        return SkilmdConfig(project_root=str(project_root))

    with open(config_path) as f:
        data = yaml.safe_load(f) or {}

    config = SkilmdConfig(project_root=str(project_root))
    for key, value in data.items():
        if hasattr(config, key) and value is not None:
            setattr(config, key, value)

    # Auto-detect project name from directory if not set
    if not config.project_name:
        config.project_name = project_root.name

    return config


def write_default_config(project_root: Path) -> Path:
    config_path = project_root / CONFIG_FILE
    with open(config_path, "w") as f:
        f.write(DEFAULT_CONFIG_YAML)
    return config_path


def resolve_api_key(env_var: str) -> str | None:
    return os.getenv(env_var)
