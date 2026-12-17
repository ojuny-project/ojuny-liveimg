import json
import os
import stat
import subprocess


class DeviceError(RuntimeError):
    pass


def _lsblk(path=None):
    argv = [
        "lsblk",
        "-J",
        "-b",
        "-o",
        "NAME,PATH,SIZE,TYPE,RO,RM,TRAN,ROTA,MOUNTPOINTS,FSTYPE,LABEL,PARTLABEL",
    ]
    if path:
        argv.append(path)
    output = subprocess.check_output(argv, text=True)
    return json.loads(output).get("blockdevices", [])


def _mounted_sources():
    sources = set()
    try:
        with open("/proc/mounts", encoding="utf-8") as handle:
            for line in handle:
                fields = line.split()
                if fields:
                    sources.add(os.path.realpath(fields[0]))
    except OSError:
        pass
    return sources


def _is_mounted(device):
    return os.path.realpath(device) in _mounted_sources()


def _root_disk():
    try:
        source = subprocess.check_output(
            ["findmnt", "-no", "SOURCE", "/"], text=True
        ).strip()
        if not source.startswith("/dev/"):
            return None
        parent = subprocess.check_output(
            ["lsblk", "-no", "PKNAME", source], text=True
        ).strip()
        target = f"/dev/{parent}" if parent else source
        return os.path.realpath(target)
    except (OSError, subprocess.CalledProcessError):
        return None


def _live_medium_disks():
    disks = set()
    for mountpoint in ("/iso", "/nix/.ro-store", "/nix/store"):
        try:
            source = subprocess.check_output(
                ["findmnt", "-no", "SOURCE", mountpoint], text=True
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            continue
        if not source.startswith("/dev/"):
            continue
        try:
            parents = subprocess.check_output(
                ["lsblk", "-no", "PKNAME", source], text=True
            ).splitlines()
        except (OSError, subprocess.CalledProcessError):
            parents = []
        if parents and parents[0].strip():
            disks.add(os.path.realpath(f"/dev/{parents[0].strip()}"))
        else:
            disks.add(os.path.realpath(source))
    return disks


def validate_usb(path, require_usb=True):
    if not os.path.exists(path):
        raise DeviceError(f"{path} does not exist")
    if not stat.S_ISBLK(os.stat(path).st_mode):
        raise DeviceError(f"{path} is not a block device")
    devices = _lsblk(path)
    if not devices:
        raise DeviceError(f"lsblk returned no device for {path}")
    device = devices[0]
    if device.get("type") != "disk":
        raise DeviceError(f"{path} is not a whole disk")
    if device.get("ro") in (True, "1", 1):
        raise DeviceError(f"{path} is a read-only disk")
    if require_usb and device.get("tran") != "usb":
        raise DeviceError(f"{path} is not a USB device")
    if _is_mounted(path) or any(device.get("mountpoints") or []):
        raise DeviceError(f"{path} is mounted")
    for child in device.get("children") or []:
        child_path = child.get("path")
        if (child_path and _is_mounted(child_path)) or any(
            child.get("mountpoints") or []
        ):
            raise DeviceError(f"{path} has a mounted partition")
    real = os.path.realpath(path)
    root = _root_disk()
    if root and real == root:
        raise DeviceError(f"{path} is the root disk")
    if real in _live_medium_disks():
        raise DeviceError(f"{path} is the live install medium")
    return device


def device_size(path):
    output = subprocess.check_output(["lsblk", "-b", "-dno", "SIZE", path], text=True)
    return int(output.strip())


def partition_path(device, number):
    if device[-1].isdigit():
        return f"{device}p{number}"
    return f"{device}{number}"


def list_devices():
    result = []
    for disk in _lsblk():
        if disk.get("tran") != "usb":
            continue
        labels = {part.get("partlabel") for part in (disk.get("children") or [])}
        if "ojuny-os" in labels or "ojuny-home" in labels:
            names = ",".join(sorted(label for label in labels if label))
            result.append(f"{disk.get('path')} {disk.get('size')} {names}")
    return result


def describe_device(path):
    device = validate_usb(path, require_usb=False)
    lines = [f"{path} {device.get('size')}"]
    for child in device.get("children") or []:
        lines.append(
            f"  {child.get('path')} {child.get('size')} "
            f"{child.get('fstype', '')} {child.get('label', '')} "
            f"{child.get('partlabel', '')}"
        )
    return "\n".join(lines)
