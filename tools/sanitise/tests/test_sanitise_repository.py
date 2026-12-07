"""This repository passes its own public scan, as CI runs it on every push."""


def test_the_repository_passes_the_public_checks(kit, run):
    result = run("--public", cwd=kit.repo_root)
    assert result.code == 0, result.output
