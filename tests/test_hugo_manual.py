from pathlib import Path

from docforge.knowledge import ProjectKnowledgeBuilder
from docforge.manual_service import ManualPreparationService
from docforge.profiles import ProfileDetector
from docforge.scanners import FileSystemScanner
from docforge.detectors import TechnologyDetector


def _create_hugo_site(root: Path) -> None:
    (root / "hugo.toml").write_text(
        '''baseURL = "https://example.test/"
languageCode = "fr-ca"
title = "Site exemple"

[taxonomies]
tag = "tags"
category = "categories"
''',
        encoding="utf-8",
    )
    for directory in (
        "content/posts", "content/notes", "layouts/partials",
        "assets/sass", "static/images",
    ):
        (root / directory).mkdir(parents=True)
    (root / "deploy.sh").write_text("#!/usr/bin/env bash\nhugo\n", encoding="utf-8")


def test_hugo_facts_are_centralized_in_project_knowledge(tmp_path: Path) -> None:
    _create_hugo_site(tmp_path)
    project = FileSystemScanner().scan(tmp_path)
    TechnologyDetector().detect(project)
    knowledge = ProjectKnowledgeBuilder().build(project)

    assert knowledge.profile.name == "hugo-static"
    assert knowledge.hugo.site_title == "Site exemple"
    assert knowledge.hugo.content_sections == ["notes", "posts"]
    assert knowledge.hugo.taxonomies == ["category", "tag"]
    assert knowledge.hugo.build_command == "hugo"
    assert knowledge.hugo.deploy_script == "deploy.sh"


def test_hugo_manual_preparation_builds_two_deterministic_guides(tmp_path: Path) -> None:
    _create_hugo_site(tmp_path)

    result = ManualPreparationService().prepare(tmp_path, clean=True, mode="sections")

    assert [document.identifier for document in result.documents] == [
        "hugo-contributor-guide", "hugo-operator-guide",
    ]
    for document in result.documents:
        assert document.blueprint.profile_name == "hugo-static"
        assert all(artifact.deterministic_file is not None for artifact in document.section_artifacts)

    contributor = result.documents[0].section_artifacts[1].deterministic_file
    operator = result.documents[1].section_artifacts[2].deterministic_file
    assert contributor is not None
    assert operator is not None
    assert "`posts`" in contributor.read_text(encoding="utf-8")
    assert "`deploy.sh`" in operator.read_text(encoding="utf-8")


def test_hugo_operator_guide_accepts_configured_site_url(tmp_path: Path) -> None:
    _create_hugo_site(tmp_path)
    result = ManualPreparationService().prepare(tmp_path, clean=True, mode="sections")
    operator = result.documents[1]
    from docforge.manual_deterministic import ManualDeterministicContentBuilder
    from docforge.validators import ManualMarkdownValidator
    from docforge.manual_knowledge import ManualKnowledgeBuilder

    project = FileSystemScanner().scan(tmp_path)
    TechnologyDetector().detect(project)
    knowledge = ProjectKnowledgeBuilder().build(project)
    manual = ManualKnowledgeBuilder().build(
        project_root=tmp_path,
        knowledge=knowledge,
        profile_instance=ProfileDetector().resolve(project),
    )
    markdown = "# Guide d’exploitation Hugo de " + manual.project.name + "\n\n"
    renderer = ManualDeterministicContentBuilder()
    for section in operator.blueprint.sections:
        markdown += "## " + section.title + "\n\n" + renderer.render_section(manual, section.identifier) + "\n"
    diagnostics = ManualMarkdownValidator().validate(
        markdown=markdown,
        knowledge=manual.to_dict(),
        blueprint=operator.blueprint,
    )
    assert not [item for item in diagnostics if item.severity == "error"]
