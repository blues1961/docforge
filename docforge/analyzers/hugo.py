from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from docforge.models import Project


@dataclass(slots=True)
class HugoFacts:
    config_file: str | None = None
    site_title: str | None = None
    base_url: str | None = None
    language_code: str | None = None
    content_sections: list[str] = field(default_factory=list)
    taxonomies: list[str] = field(default_factory=list)
    layout_directories: list[str] = field(default_factory=list)
    asset_directories: list[str] = field(default_factory=list)
    static_directories: list[str] = field(default_factory=list)
    build_command: str | None = None
    deploy_script: str | None = None


class HugoAnalyzer:
    CONFIG_FILES = ("hugo.toml", "hugo.yaml", "hugo.yml", "hugo.json")

    def analyze(self, project: Project) -> HugoFacts:
        facts = HugoFacts(
            content_sections=self._children(project, "content"),
            layout_directories=self._children(project, "layouts"),
            asset_directories=self._children(project, "assets"),
            static_directories=self._children(project, "static"),
        )
        config_path = next(
            (path for path in project.files if Path(path).name in self.CONFIG_FILES),
            None,
        )
        if config_path is not None:
            facts.config_file = config_path
            if Path(config_path).suffix == ".toml":
                self._read_toml(project.root / config_path, facts)

        deploy_path = "deploy.sh"
        if deploy_path in project.files:
            facts.deploy_script = deploy_path
            try:
                content = (project.root / deploy_path).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                content = ""
            if any(line.strip() == "hugo" for line in content.splitlines()):
                facts.build_command = "hugo"
        return facts

    @staticmethod
    def _children(project: Project, parent: str) -> list[str]:
        prefix = f"{parent}/"
        return sorted(
            {path[len(prefix):].split("/", 1)[0] for path in project.directories if path.startswith(prefix)}
        )

    @staticmethod
    def _read_toml(path: Path, facts: HugoFacts) -> None:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            return
        for key, attribute in (("title", "site_title"), ("baseURL", "base_url"), ("languageCode", "language_code")):
            value = data.get(key)
            if isinstance(value, str) and value:
                setattr(facts, attribute, value)
        taxonomies = data.get("taxonomies")
        if isinstance(taxonomies, dict):
            facts.taxonomies = sorted(str(name) for name in taxonomies)
