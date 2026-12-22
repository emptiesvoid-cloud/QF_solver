"""Resource-origin checks without a mechanical solve."""
import solveur.paths as paths
import solveur.verification.traceability as traceability


def test_source_package_uses_its_own_checkout(tmp_path):
    checkout = tmp_path / "source"
    package = checkout / "src" / "solveur"
    package.mkdir(parents=True)
    (checkout / "pyproject.toml").write_text("[project]\nname='example'\n")
    unrelated = tmp_path / "another"
    unrelated.mkdir()
    assert paths._root_for_package(package, [tmp_path / "site-packages"], unrelated) == checkout


def test_installed_package_does_not_borrow_checkout_resources(tmp_path, monkeypatch):
    checkout = tmp_path / "checkout"
    (checkout / "src" / "solveur").mkdir(parents=True)
    (checkout / "docs").mkdir()
    (checkout / "pyproject.toml").write_text("[project]\nname='other'\n")
    (checkout / "docs" / "critical.md").write_text("example section\n")
    prefix = checkout / ".venv"
    site = prefix / "site-packages"
    package = site / "solveur"
    package.mkdir(parents=True)
    monkeypatch.chdir(checkout)
    monkeypatch.setattr(paths, "PACKAGE_ROOT", package)
    monkeypatch.setattr(paths, "PACKAGE_PARENT", site)
    monkeypatch.setattr(paths.sys, "prefix", str(prefix))
    monkeypatch.setattr(paths.sysconfig, "get_path", lambda name: str(site))
    assert paths.project_root() == prefix
    assert traceability._resolve_link("docs/critical.md") is None
    record = {"document": "docs/critical.md", "section": "example section", "code": [],
              "functions": [], "tests": [], "reference": "docs/critical.md", "reference_id": "example",
              "requirement": "REQ"}
    issues = traceability.FormulaRegistry._record_issues(record, {"REQ"})
    assert "missing document 'docs/critical.md'" in issues
    (prefix / "docs").mkdir()
    (prefix / "docs" / "critical.md").write_text("example section\n")
    assert traceability._resolve_link("docs/critical.md") == prefix / "docs" / "critical.md"
