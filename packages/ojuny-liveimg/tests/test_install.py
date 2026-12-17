import ojuny_liveimg.install as install_module
import ojuny_liveimg.update as update_module
from ojuny_liveimg.size import compute_layout


class FakeRunner:
    def __init__(self, loop="/dev/loop0"):
        self.commands = []
        self.loop = loop
        self.dry_run = False

    def run(self, argv, capture=False, cwd=None, check=True):
        self.commands.append(list(argv))
        if capture and argv[0] == "losetup":
            return self.loop
        return ""


def test_install_sequence(monkeypatch, tmp_path):
    monkeypatch.setattr(install_module.os, "geteuid", lambda: 0)
    monkeypatch.setattr(install_module, "validate_usb", lambda *a, **k: {})
    monkeypatch.setattr(install_module, "device_size", lambda *a, **k: 64 * 1024**3)
    monkeypatch.setattr(install_module, "_wait", lambda partition, runner: partition)
    monkeypatch.setattr(
        install_module, "_write_marker", lambda partition, layout, runner: None
    )

    layout = compute_layout(size="32G")
    runner = FakeRunner()
    image = tmp_path / "image.img"
    image.write_bytes(b"")

    install_module.install(str(image), "/dev/sda", layout, runner, yes=True)

    assert [
        "dd",
        f"if={image}",
        "of=/dev/sda",
        "bs=4M",
        "status=progress",
        "conv=fsync",
    ] in runner.commands
    assert any(
        command[:3] == ["disko", "--mode", "format"]
        for command in runner.commands
    )
    assert not any(command[0] == "sgdisk" for command in runner.commands)
    assert not any(command[0] == "mkfs.ext4" for command in runner.commands)


def test_update_sequence(monkeypatch):
    monkeypatch.setattr(update_module.os, "geteuid", lambda: 0)
    monkeypatch.setattr(update_module, "validate_usb", lambda *a, **k: {})
    monkeypatch.setattr(
        update_module, "_check_marker", lambda device, layout, runner: None
    )
    monkeypatch.setattr(update_module, "_size_of", lambda path: 1024)

    layout = compute_layout(size="32G")
    runner = FakeRunner()

    update_module.update("image.img", "/dev/sda", layout, runner, yes=True)

    assert [
        "dd",
        "if=/dev/loop0p1",
        "of=/dev/sda1",
        "bs=4M",
        "status=progress",
        "conv=fsync",
    ] in runner.commands
    assert ["losetup", "-d", "/dev/loop0"] in runner.commands
