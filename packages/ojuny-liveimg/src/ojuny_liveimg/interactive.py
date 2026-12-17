import getpass
import subprocess
import sys

from .build import build_image, normalize_template
from .devices import DeviceError, _lsblk
from .install import install
from .runner import Runner
from .size import SizeError, compute_layout
from .update import update


def _ask(prompt, default=None):
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or default


def _choice(prompt, choices, default):
    while True:
        for index, choice in enumerate(choices, 1):
            print(f"{index}. {choice}")
        value = _ask(prompt, default)
        if value in choices:
            return value
        if value.isdigit() and 1 <= int(value) <= len(choices):
            return choices[int(value) - 1]
        print(f"choose one of: {', '.join(choices)}")


def hash_password(password):
    result = subprocess.run(
        ["mkpasswd", "-m", "sha-512"],
        input=password,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


def ask_user(default_name="user"):
    name = _ask("username", default_name)
    fullname = _ask("full name", name)
    while True:
        first = getpass.getpass("password: ")
        second = getpass.getpass("password again: ")
        if first == second:
            return {
                "name": name,
                "fullname": fullname,
                "hashedPassword": hash_password(first),
            }
        print("passwords do not match")


def _remote_url(template):
    if not template:
        return None
    if template.startswith("github:"):
        path = template[len("github:") :].split("?")[0].rstrip("/")
        return f"https://github.com/{path}"
    if template.startswith("gitlab:"):
        path = template[len("gitlab:") :].split("?")[0].rstrip("/")
        return f"https://gitlab.com/{path}"
    if template.startswith("git+"):
        return template[len("git+") :]
    if template.startswith(("git://", "http://", "https://", "ssh://", "git@")):
        return template
    return None


def _branches(template):
    remote = _remote_url(template)
    if remote is None:
        return []
    try:
        result = subprocess.run(
            ["git", "ls-remote", "--heads", "--", remote],
            text=True,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    names = []
    for line in result.stdout.splitlines():
        _, _, name = line.partition("\trefs/heads/")
        if name:
            names.append(name)
    return sorted(names)


def ask_branch(template):
    branches = _branches(template)
    for index, name in enumerate(branches, 1):
        print(f"{index}. {name}")
    value = _ask("branch (empty for the default branch)")
    if value and value.isdigit() and 1 <= int(value) <= len(branches):
        return branches[int(value) - 1]
    return value or None


def _usb_disks():
    result = []
    for disk in _lsblk():
        if disk.get("type") == "disk" and disk.get("tran") == "usb":
            result.append(f"{disk.get('path')} {disk.get('size')}")
    return result


def _pick_device():
    devices = _usb_disks()
    if not devices:
        return _ask("device path")
    for index, line in enumerate(devices, 1):
        print(f"{index}. {line}")
    value = _ask("device number or path")
    if value.isdigit() and 1 <= int(value) <= len(devices):
        return devices[int(value) - 1].split()[0]
    return value


def _wizard():
    action = _choice("action", ["build", "install", "update"], "build")
    source = _choice("template", ["builtin", "custom"], "builtin")

    template = None
    branch = None
    user = None
    hostname = None
    if source == "custom":
        template = normalize_template(_ask("template flake"))
        branch = ask_branch(template)
    else:
        user = ask_user()
        hostname = _ask("hostname", "ojuny")

    size = _ask("total size", "32G")
    root = _ask("root size", None)
    home = _ask("home size", None)
    layout = compute_layout(size, root, home)
    output = _ask("image output", "ojuny-liveimg.img")

    runner = Runner()

    device = None
    if action in ("install", "update"):
        device = _pick_device()
        confirm = input(f"write to {device}? type the device path: ").strip()
        if confirm != device:
            raise SystemExit("aborted")

    image = build_image(
        layout,
        template=template,
        branch=branch,
        user=user,
        hostname=hostname,
        runner=runner,
        output=output,
    )

    if action in ("install", "update"):
        if action == "install":
            install(
                image,
                device,
                layout,
                runner,
                yes=True,
                force=True,
                explicit_home=home is not None,
            )
        else:
            update(image, device, layout, runner, yes=True, force=True)
    return 0


def main(argv=None):
    try:
        return _wizard()
    except (DeviceError, SizeError, RuntimeError) as error:
        print(f"ojuny-liveimg: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
