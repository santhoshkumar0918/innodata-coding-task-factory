from pathlib import Path

from task_factory.map.mapper import map_python_package


def test_map_python_package_extracts_public_symbols(tmp_path: Path) -> None:
    pkg = tmp_path / "mypkg"
    pkg.mkdir()
    (pkg / "core.py").write_text(
        '''
class Group:
    """A command group."""
    def add_command(self, cmd, name=None):
        """Register command."""

    def _private(self):
        pass

def helper(x, *, flag=False):
    """Public helper."""

def _internal():
    pass
'''
    )
    (pkg / "formatting.py").write_text(
        '''
def format_usage(ctx):
    """Format usage."""
'''
    )

    out_json = tmp_path / "repo_map.json"
    rmap = map_python_package(pkg, out_path=out_json)

    assert out_json.exists()
    names = {s.qualname for s in rmap.symbols}
    assert "Group" in names
    assert "Group.add_command" in names
    assert "helper" in names
    assert "format_usage" in names
    assert "_internal" not in names
    assert "Group._private" not in names
    assert "formatting.format_usage" in rmap.extension_buckets["output_formatting"]
