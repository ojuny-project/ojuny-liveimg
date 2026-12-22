import json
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


def _write_disk_config(root, layout, device):
    settings = layout.settings()
    config = Path(root) / "disk-config.nix"
    config.write_text(
        """{{
  disko.devices.disk.main = {{
    device = {device};
    type = "disk";
    imageSize = {image_size};
    imageName = "ojuny-liveimg";
    content = {{
      type = "gpt";
      partitions = {{
        bios = {{
          size = {ef02_size};
          type = "EF02";
          priority = 1;
        }};
        esp = {{
          size = {esp_size};
          type = "EF00";
          priority = 2;
        }};
        root = {{
          size = {root_size};
          type = "8300";
          priority = 3;
        }};
        home = {{
          size = {home_size};
          type = "8300";
          priority = 4;
          content = {{
            type = "filesystem";
            format = "ext4";
            extraArgs = [ "-L" "ojuny-home" "-E" "lazy_itable_init=0,lazy_journal_init=0" ];
            preCreateHook = "wipefs -a /dev/disk/by-partlabel/gpt-main-home || true";
          }};
        }};
      }};
    }};
  }};
}}
""".format(
            device=json.dumps(device),
            size=json.dumps(settings["size"]),
            root_size=json.dumps(settings["rootSize"]),
            home_size=json.dumps(settings["homeSize"]),
            esp_size=json.dumps(settings["espSize"]),
            ef02_size=json.dumps(settings["ef02Size"]),
            image_size=json.dumps(settings["imageSize"]),
        )
    )
    return config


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
):
    if not runner.dry_run:
        if not yes:
            raise RuntimeError("install is destructive; pass --yes")
        if os.geteuid() != 0:
            raise RuntimeError("install must run as root; use sudo or the desktop entry")

    validate_usb(device)

    if device_size(device) < layout.required_size:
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

    with tempfile.TemporaryDirectory() as root:
        config = _write_disk_config(root, layout, device)
        runner.run(["disko", "--mode", "format", str(config)])

    home = _wait(partition_path(device, layout.home_partition), runner)
    runner.run(["sync"])
    _write_marker(home, layout, runner)

    print(f"installed {image} to {device}")
    print(f"root: {layout.root} bytes, home: {layout.home} bytes")
