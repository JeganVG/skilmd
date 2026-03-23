from __future__ import annotations

import json
import re
from pathlib import Path

from skilmd.models import CodebaseSnapshot, DiffSignal, FileSignal
from skilmd.models.llm import LLMClient


# ── Prompts ────────────────────────────────────────────────────────────────────

SYNTHESIS_SYSTEM = """\
You are an expert software engineer writing a SKILL.md file for an AI coding agent.
SKILL.md is a structured guide that tells an AI agent everything it needs to know about
a codebase BEFORE writing any code — so the agent never has to explore from scratch.

Your output must be a complete, well-structured markdown document with these sections:

# {project_name} — Agent Skill Guide

## What This Project Is
(1-3 sentences, what it does, what it is NOT)

## Project Structure
(annotated directory tree with purpose of each file/folder)

## Core Domain Concepts
(for each major class/struct/enum: name, purpose, key fields, key methods, what NOT to do with it)

## Patterns to Follow
(concrete code patterns for common tasks: adding a class, adding a method, extending an enum, etc.)

## Writing Tests
(test framework used, file location, naming conventions, example test skeleton)

## Build & Test
(exact commands to build and run tests)

## What NOT to Do
(anti-patterns specific to THIS codebase, not generic advice)

Rules:
- Be specific to THIS codebase — no generic advice
- Include real class names, real method signatures, real file paths
- Every pattern should show actual code from this project
- If something doesn't exist in the codebase, don't mention it
- Keep it concise but complete — an agent should be able to write correct code after reading this
"""

SYNTHESIS_USER = """\
Generate a complete SKILL.md for this codebase.

Project: {project_name}
Language: {language}
Build files: {build_files}
Entry points: {entry_points}
Test files: {test_files}

Source files and their signals:
{file_signals}

Write the complete SKILL.md now. Be specific, concrete, and grounded in the actual code.
"""

INCREMENTAL_SYSTEM = """\
You are an expert software engineer maintaining a SKILL.md file for an AI coding agent.
A patch has been applied to the codebase. Your job is to update ONLY the affected sections
of the existing SKILL.md to reflect the changes — without touching unaffected sections.

Rules:
- Update only sections affected by the diff
- Preserve all existing content that is still accurate
- Add new symbols, remove deleted ones, update changed signatures
- Keep the same markdown structure and tone
- Return the COMPLETE updated SKILL.md — not just the changed sections
- Do not invent information not present in the diff
"""

INCREMENTAL_USER = """\
Here is the current SKILL.md:

{current_skill_md}

---

Here is the patch that was just applied:

{diff}

---

Affected areas:
- Modified files: {modified_files}
- Added symbols: {added_symbols}
- Removed symbols: {removed_symbols}
- Modified symbols: {modified_symbols}
- Sections likely needing update: {affected_sections}

Update the SKILL.md to reflect these changes. Return the complete updated document.
"""

VERIFY_SYSTEM = """\
You are a code reviewer checking whether a SKILL.md accurately describes a codebase.
For each claim in the SKILL.md (class name, method name, file path, code pattern),
verify whether it exists in the provided source signals.

Return a JSON object with this structure:
{
  "valid": [...],      // claims that are accurate
  "stale": [...],      // claims that were once true but no longer are
  "hallucinated": [...] // claims that never existed in the codebase
}
"""

VERIFY_USER = """\
Current SKILL.md:
{skill_md}

Current codebase signals:
{signals}

Verify every factual claim in the SKILL.md against the codebase signals.
"""


# ── Helpers ────────────────────────────────────────────────────────────────────

def _format_file_signals(files: list[FileSignal]) -> str:
    lines = []
    for f in files:
        parts = [f"### {f.path} ({f.language})"]
        if f.classes:
            parts.append(f"  classes: {', '.join(f.classes)}")
        if f.enums:
            parts.append(f"  enums: {', '.join(f.enums)}")
        if f.functions:
            # Only show first 10 functions to keep token count manageable
            fns = f.functions[:10]
            parts.append(f"  functions: {', '.join(fns)}")
        if f.namespaces:
            parts.append(f"  namespaces: {', '.join(f.namespaces)}")
        if f.includes:
            parts.append(f"  includes: {', '.join(f.includes[:5])}")
        lines.append("\n".join(parts))
    return "\n\n".join(lines)


# ── Public API ────────────────────────────────────────────────────────────────

def generate_skill_md(snapshot: CodebaseSnapshot, client: LLMClient) -> str:
    """Run full synthesis — generate SKILL.md from scratch."""
    file_signals_text = _format_file_signals(snapshot.files)

    user_prompt = SYNTHESIS_USER.format(
        project_name=snapshot.project_name,
        language=snapshot.language,
        build_files=", ".join(snapshot.build_files) or "none detected",
        entry_points=", ".join(snapshot.entry_points) or "none detected",
        test_files=", ".join(snapshot.test_files) or "none detected",
        file_signals=file_signals_text,
    )

    system_prompt = SYNTHESIS_SYSTEM.format(project_name=snapshot.project_name)

    return client.complete(system=system_prompt, user=user_prompt, max_tokens=6000)


def update_skill_md(
    current_skill_md: str,
    diff_signal: DiffSignal,
    client: LLMClient,
) -> str:
    """Incremental update — patch SKILL.md based on a diff."""
    user_prompt = INCREMENTAL_USER.format(
        current_skill_md=current_skill_md,
        diff=diff_signal.raw_diff[:8000],  # cap diff size
        modified_files=", ".join(diff_signal.modified_files) or "none",
        added_symbols=", ".join(diff_signal.added_symbols) or "none",
        removed_symbols=", ".join(diff_signal.removed_symbols) or "none",
        modified_symbols=", ".join(diff_signal.modified_symbols) or "none",
        affected_sections=", ".join(diff_signal.affected_sections) or "unknown",
    )

    return client.complete(system=INCREMENTAL_SYSTEM, user=user_prompt, max_tokens=6000)


def verify_skill_md(
    skill_md: str,
    snapshot: CodebaseSnapshot,
    client: LLMClient,
) -> dict:
    """Verify SKILL.md against actual codebase — detect stale/hallucinated claims."""
    signals_text = _format_file_signals(snapshot.files)

    user_prompt = VERIFY_USER.format(
        skill_md=skill_md,
        signals=signals_text,
    )

    raw = client.complete(system=VERIFY_SYSTEM, user=user_prompt, max_tokens=2000)

    # Parse JSON response
    try:
        # Strip markdown fences if present
        clean = re.sub(r"```(?:json)?\n?", "", raw).strip()
        return json.loads(clean)
    except Exception:
        return {"valid": [], "stale": [], "hallucinated": [], "raw": raw}
