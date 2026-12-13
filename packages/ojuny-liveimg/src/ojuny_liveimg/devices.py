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
        "NAME,PATH,SIZE,TYPE,TRAN,ROTA,MOUNTPOINTS,FSTYPE,LABEL,PARTLABEL",
    ]
    if path:
        argv.append(path)
    output = subprocess.check_output(argv, text=True)
    return json.loads(output).get("blockdevices", [])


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
    if require_usb and device.get("tran") != "usb":
        raise DeviceError(f"{path} is not a USB device")
    if require_usb and device.get("rota") == "1":
        raise DeviceError(f"{path} is a rotational disk")
    for child in device.get("children") or []:
        if any(child.get("mountpoints") or []):
            raise DeviceError(f"{path} has a mounted partition")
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
