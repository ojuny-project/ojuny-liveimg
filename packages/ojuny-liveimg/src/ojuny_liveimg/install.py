import os
import tempfile
from pathlib import Path

from .devices import device_size, partition_path, validate_usb


def _wait(partition, runner):
    runner.run(["udevadm", "settle"])
    if runner.dry_run:
        return partition
    if not os.path.exists(partition):
        raise RuntimeError(f"{partition} did not appear")
    return partition


def _write_marker(partition, layout, runner):
    with tempfile.TemporaryDirectory() as root:
        runner.run(["mount", partition, root])
        try:
            Path(root, ".ojuny-liveimg").write_text(
                f"root={layout.root}\nhome={layout.home}\n"
            )
        finally:
            runner.run(["umount", root])


def install(
    image,
    device,
    layout,
    runner,
    yes=False,
    force=False,
    explicit_home=False,
):
    if not runner.dry_run:
        if not yes:
            raise RuntimeError("install is destructive; pass --yes")
        if os.geteuid() != 0:
            raise RuntimeError("install must run as root; use sudo or the desktop entry")

    validate_usb(device, require_usb=not force)

    if device_size(device) < layout.image_size + layout.home:
        raise RuntimeError(f"{device} is too small for the selected layout")

    runner.run(
        [
            "dd",
            f"if={image}",
            f"of={device}",
            "bs=4M",
            "status=progress",
            "conv=fsync",
        ]
    )
    runner.run(["sgdisk", "-e", device])

    if explicit_home:
        sector_size_text = runner.run(["blockdev", "--getss", device], capture=True)
        sector_size = int(sector_size_text) if sector_size_text else 512
        sectors = (layout.home + sector_size - 1) // sector_size
        new_partition = f"--new=4:0:+{sectors}"
    else:
        new_partition = "--new=4:0:0"

    runner.run(
        [
            "sgdisk",
            new_partition,
            "--typecode=4:8300",
            "--change-name=4:ojuny-home",
            device,
        ]
    )
    runner.run(["partprobe", device])

    home = _wait(partition_path(device, 4), runner)
    runner.run(["mkfs.ext4", "-L", "ojuny-home", home])
    runner.run(["sync"])
    _write_marker(home, layout, runner)

    print(f"installed {image} to {device}")
    print(f"root: {layout.root} bytes, home: {layout.home} bytes")
