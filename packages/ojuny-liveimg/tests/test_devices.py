from ojuny_liveimg import devices
from ojuny_liveimg.devices import partition_path


def test_partition_path_disk():
    assert partition_path("/dev/sda", 1) == "/dev/sda1"


def test_partition_path_digit_disk():
    assert partition_path("/dev/nvme0n1", 2) == "/dev/nvme0n1p2"


def test_mount_source_strips_subvolume_suffix(monkeypatch):
    monkeypatch.setattr(
        devices.subprocess,
        "check_output",
        lambda *args, **kwargs: "/dev/nvme0n1p2[/nix/store]\n",
    )
    assert devices._mount_source("/nix/store") == "/dev/nvme0n1p2"


def test_live_medium_disks_uses_parent_disk(monkeypatch):
    def check_output(argv, **kwargs):
        if argv[0] == "findmnt" and argv[-1] == "/nix/store":
            return "/dev/nvme0n1p2[/nix/store]\n"
        if argv[0] == "findmnt":
            raise devices.subprocess.CalledProcessError(1, argv)
        if argv[0] == "lsblk":
            return "nvme0n1\n"
        raise AssertionError(argv)

    monkeypatch.setattr(devices.subprocess, "check_output", check_output)
    assert devices._live_medium_disks() == {"/dev/nvme0n1"}


def test_root_disk_uses_parent_disk(monkeypatch):
    def check_output(argv, **kwargs):
        if argv[0] == "findmnt":
            return "/dev/nvme0n1p2[/root]\n"
        if argv[0] == "lsblk":
            return "nvme0n1\n"
        raise AssertionError(argv)

    monkeypatch.setattr(devices.subprocess, "check_output", check_output)
    assert devices._root_disk() == "/dev/nvme0n1"
