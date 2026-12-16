"""The ChatGPT Desktop plugin archive matches the Agent Plugins layout.

ChatGPT answers an invalid archive with only "Couldn't add plugin. Try
again.", so these checks name the problem instead. No network.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import scripts.build_chatgpt_plugin as build_plugin

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "smartschool"


def _load(name: str) -> dict:
    return json.loads((PLUGIN / name).read_text(encoding="utf-8"))


def test_manifests_follow_the_agent_plugins_schema() -> None:
    assert build_plugin.manifest_problems(_load("plugin.json"), _load("mcp.json")) == []


def test_a_skills_key_in_the_manifest_is_rejected() -> None:
    manifest = _load("plugin.json") | {"skills": "./skills/"}

    problems = build_plugin.manifest_problems(manifest, _load("mcp.json"))

    assert any("skills" in problem for problem in problems)


def test_default_prompt_must_be_a_list() -> None:
    manifest = _load("plugin.json")
    manifest["extensions"]["com.openai"]["interface"]["defaultPrompt"] = "Help me"

    problems = build_plugin.manifest_problems(manifest, _load("mcp.json"))

    assert any("defaultPrompt" in problem for problem in problems)


def test_a_git_source_is_rejected() -> None:
    mcp = _load("mcp.json")
    mcp["mcpServers"]["smartschool"]["args"] = [
        "--from",
        "git+https://github.com/example/Smartschool-MCP.git",
        "smartschool-mcp",
    ]

    problems = build_plugin.manifest_problems(_load("plugin.json"), mcp)

    assert any("mcp.json" in problem for problem in problems)


def test_archive_pins_the_server_to_this_release(tmp_path: Path) -> None:
    output = tmp_path / "smartschool.zip"

    build_plugin.build(output)

    mcp = json.loads(zipfile.ZipFile(output).read("mcp.json"))
    version = build_plugin.project_version()
    assert mcp["mcpServers"]["smartschool"]["args"] == [f"smartschool-mcp@{version}"]
    assert build_plugin.manifest_problems(_load("plugin.json"), _load("mcp.json")) == []


def test_archive_has_the_manifest_at_its_root(tmp_path: Path) -> None:
    output = tmp_path / "smartschool.zip"

    build_plugin.build(output)

    names = zipfile.ZipFile(output).namelist()
    assert "plugin.json" in names
    assert "mcp.json" in names
    assert "skills/smartschool/SKILL.md" in names
    assert "assets/icon.png" in names
    assert not any(name.endswith(".DS_Store") for name in names)


def test_build_accepts_explicit_release_tag(tmp_path: Path) -> None:
    output = tmp_path / "smartschool.zip"

    build_plugin.build(output, version="v0.3.1")

    mcp = json.loads(zipfile.ZipFile(output).read("mcp.json"))
    assert mcp["mcpServers"]["smartschool"]["args"] == ["smartschool-mcp@0.3.1"]


def test_release_workflow_names_asset_from_release_tag() -> None:
    workflow = (ROOT / ".github" / "workflows" / "chatgpt-plugin.yml").read_text(
        encoding="utf-8"
    )

    assert "github.event.release.tag_name" in workflow
    assert "plugin.json" not in workflow
