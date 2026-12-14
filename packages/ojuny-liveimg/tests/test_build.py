import pytest

from ojuny_liveimg.build import apply_branch, build_image, normalize_template
from ojuny_liveimg.size import compute_layout


class RecordingRunner:
    def __init__(self):
        self.commands = []
        self.dry_run = True

    def run(self, argv, capture=False, cwd=None, check=True):
        self.commands.append(list(argv))
        return ""


def test_normalize_template_passthrough():
    assert normalize_template(None) is None
    assert (
        normalize_template("github:you/ojuny-template") == "github:you/ojuny-template"
    )
    assert (
        normalize_template("git+https://example.com/template.git")
        == "git+https://example.com/template.git"
    )
    assert normalize_template("path:./template") == "path:./template"


def test_normalize_template_github_url():
    assert (
        normalize_template("https://github.com/you/ojuny-template")
        == "github:you/ojuny-template"
    )
    assert (
        normalize_template("https://github.com/you/ojuny-template.git/")
        == "github:you/ojuny-template"
    )


def test_apply_branch_github():
    assert (
        apply_branch("github:you/ojuny-template", "dev")
        == "github:you/ojuny-template/dev"
    )


def test_apply_branch_gitlab():
    assert (
        apply_branch("gitlab:you/ojuny-template", "dev")
        == "gitlab:you/ojuny-template/dev"
    )


def test_apply_branch_git_plus():
    assert (
        apply_branch("git+https://example.com/template.git", "dev")
        == "git+https://example.com/template.git?ref=dev"
    )
    assert (
        apply_branch("git+https://example.com/template.git?dir=modules", "dev")
        == "git+https://example.com/template.git?dir=modules&ref=dev"
    )


def test_apply_branch_remote_urls():
    assert (
        apply_branch("https://example.com/template.git", "dev")
        == "https://example.com/template.git?ref=dev"
    )
    assert (
        apply_branch("ssh://git@example.com/template.git", "dev")
        == "ssh://git@example.com/template.git?ref=dev"
    )
    assert (
        apply_branch("git@github.com:you/template.git", "dev")
        == "git@github.com:you/template.git?ref=dev"
    )


def test_apply_branch_with_slash():
    assert (
        apply_branch("github:you/ojuny-template", "feature/device")
        == "github:you/ojuny-template/feature/device"
    )
    assert (
        apply_branch("git+https://example.com/template.git", "feature/device")
        == "git+https://example.com/template.git?ref=feature/device"
    )


def test_apply_branch_local():
    with pytest.raises(RuntimeError):
        apply_branch("path:./template", "dev")
    with pytest.raises(RuntimeError):
        apply_branch("/home/you/ojuny-template", "dev")


def test_apply_branch_without_branch():
    assert apply_branch("github:you/ojuny-template", None) == "github:you/ojuny-template"
    assert apply_branch(None, None) is None


def test_build_image_forwards_branch():
    runner = RecordingRunner()
    build_image(
        compute_layout(size="32G"),
        template="https://github.com/you/ojuny-template",
        branch="feature/device",
        runner=runner,
        system="x86_64-linux",
    )
    argv = runner.commands[0]
    index = argv.index("ojuny-template")
    assert argv[index + 1] == "github:you/ojuny-template/feature/device"
