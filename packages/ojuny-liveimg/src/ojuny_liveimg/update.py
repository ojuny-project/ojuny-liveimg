import os
import subprocess
import tempfile
from pathlib import Path

from .devices import partition_path, validate_usb


def _size_of(path):
    output = subprocess.check_output(["blockdev", "--getsize64", path], text=True)
    return int(output.strip())


def _check_marker(device, layout, runner):
    partition = partition_path(device, layout.home_partition)
    with tempfile.TemporaryDirectory() as root:
        runner.run(["mount", "-o", "ro", partition, root])
        try:
            if not Path(root, ".ojuny-liveimg").is_file():
                raise RuntimeError(f"{device} is not an ojuny-liveimg USB")
        finally:
            runner.run(["umount", root])


def update(image, device, layout, runner, yes=False, force=False):
    if not yes:
        raise RuntimeError("update is destructive; pass --yes")
    if os.geteuid() != 0:
        raise RuntimeError("update must run as root")

    validate_usb(device)
    _check_marker(device, layout, runner)

    loop = runner.run(["losetup", "-Pf", "--show", image], capture=True)
    try:
        for number in range(1, layout.home_partition):
            source = f"{loop}p{number}"
            target = partition_path(device, number)
            source_size = _size_of(source)
            target_size = _size_of(target)
            if source_size != target_size:
                raise RuntimeError(
                    f"partition {number} size mismatch: "
                    f"image {source_size} != device {target_size}"
                )
            runner.run(
                [
                    "dd",
                    f"if={source}",
                    f"of={target}",
                    "bs=4M",
                    "status=progress",
                    "conv=fsync",
                ]
            )
        runner.run(["sync"])
    finally:
        runner.run(["losetup", "-d", loop])

    print(f"updated {device} from {image}")
