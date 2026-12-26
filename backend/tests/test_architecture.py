import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"


def _imports(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


def test_legacy_layer_directories_are_removed():
    for legacy in ("routers", "services", "infra", "schemas", "models", "security"):
        assert not (APP_DIR / legacy).exists(), legacy


def test_core_never_imports_business_modules():
    for path in (APP_DIR / "core").rglob("*.py"):
        for imported in _imports(path):
            assert not imported.startswith("app.modules"), f"{path} imports {imported}"


def test_modules_only_cross_module_import_public_interfaces():
    violations = []
    modules_dir = APP_DIR / "modules"
    for module_dir in sorted(p for p in modules_dir.iterdir() if p.is_dir() and p.name != "__pycache__"):
        for path in module_dir.rglob("*.py"):
            for imported in _imports(path):
                if not imported.startswith("app.modules."):
                    continue
                parts = imported.split(".")
                target = parts[2] if len(parts) > 2 else ""
                if target != module_dir.name:
                    allowed = len(parts) >= 4 and parts[3] == "public"
                    if not allowed:
                        violations.append((str(path.relative_to(APP_DIR)), imported))
    assert violations == []


def test_services_do_not_import_other_modules_services_or_repositories():
    for module_dir in sorted(
        p for p in (APP_DIR / "modules").iterdir() if p.is_dir() and p.name != "__pycache__"
    ):
        service = module_dir / "service.py"
        if not service.exists():
            continue
        for imported in _imports(service):
            if imported.startswith("app.modules.") and not imported.startswith(
                f"app.modules.{module_dir.name}"
            ):
                assert imported.endswith(".public"), f"{service} imports {imported}"


ALL_TABLES = {
    "users",
    "knowledge_nodes",
    "learning_resources",
    "learning_events",
    "learning_mistakes",
    "questions",
    "submissions",
    "student_scores",
    "forum_posts",
    "forum_replies",
    "knowledge_cards",
    "knowledge_card_revisions",
    "study_sessions",
    "study_steps",
    "user_ai_settings",
    "ai_tasks",
}
OWNED_TABLES = {
    "identity_access": {"users"},
    "learning_content": {"knowledge_nodes", "learning_resources"},
    "learning_archive": {"learning_events", "learning_mistakes"},
    "weekly_practice": {"questions", "submissions", "student_scores"},
    "knowledge_commons": {"forum_posts", "forum_replies", "knowledge_cards", "knowledge_card_revisions"},
    "interactive_study": {"study_sessions", "study_steps"},
    "supermath_ai": {"user_ai_settings", "ai_tasks"},
    "media_upload": set(),
}


def _sql_tables(source: str):
    import re

    pattern = re.compile(r"(?i)\b(?:FROM|JOIN|INTO|UPDATE)\s+`?([a-z_][a-z0-9_]*)`?")
    for match in pattern.finditer(source):
        name = match.group(1)
        if name in ALL_TABLES:
            yield name


def test_modules_only_reference_owned_sql_tables():
    violations = []
    for module_dir in sorted(p for p in (APP_DIR / "modules").iterdir() if p.is_dir()):
        for path in module_dir.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for table in _sql_tables(node.value):
                        if table not in OWNED_TABLES[module_dir.name]:
                            violations.append((str(path.relative_to(APP_DIR)), table))
    assert violations == []


def test_module_public_dependency_graph_is_acyclic():
    graph: dict[str, set[str]] = {name: set() for name in OWNED_TABLES}
    for module_dir in sorted(p for p in (APP_DIR / "modules").iterdir() if p.is_dir()):
        for path in module_dir.rglob("*.py"):
            for imported in _imports(path):
                if imported.startswith("app.modules."):
                    parts = imported.split(".")
                    if len(parts) >= 4 and parts[3] == "public" and parts[2] != module_dir.name:
                        graph[module_dir.name].add(parts[2])
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            raise AssertionError(f"module dependency cycle at {node}: {graph}")
        if node in visited:
            return
        visiting.add(node)
        for dep in graph[node]:
            visit(dep)
        visiting.remove(node)
        visited.add(node)

    for name in graph:
        visit(name)


def test_services_do_not_mutate_dependencies_after_construction():
    offenders = []
    for path in (APP_DIR / "modules").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("configure_"):
                offenders.append((str(path.relative_to(APP_DIR)), node.name))
    container = (APP_DIR / "container.py").read_text(encoding="utf-8")
    assert ".configure_" not in container
    assert offenders == []


def test_read_models_only_use_public_module_apis_and_no_sql():
    read_models = APP_DIR / "read_models"
    for path in read_models.rglob("*.py"):
        for imported in _imports(path):
            if imported.startswith("app.modules."):
                assert imported.endswith(".public"), f"{path} imports {imported}"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert list(_sql_tables(node.value)) == [], f"{path} contains SQL access"
