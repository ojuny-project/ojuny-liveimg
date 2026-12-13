import sys

from .build import build_image
from .devices import list_devices
from .install import install
from .runner import Runner
from .size import compute_layout
from .update import update


def _ask(prompt, default=None):
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or default


def _pick_device(devices):
    if not devices:
        raise RuntimeError("no ojuny-liveimg USB found; run 'ojuny-liveimg list'")
    for index, line in enumerate(devices, 1):
        print(f"{index}. {line}")
    choice = input("device number: ").strip()
    return devices[int(choice) - 1].split()[0]


def main(argv=None):
    argv = argv or sys.argv[1:]
    action = argv[0] if argv else "install"

    device = _pick_device(list_devices())
    size = _ask("total size", "32G")
    root = _ask("root size", None)
    home = _ask("home size", None)
    template = _ask("template (empty for default)", None)

    layout = compute_layout(size, root, home)
    confirm = input(f"write to {device}? type the device path: ").strip()
    if confirm != device:
        raise SystemExit("aborted")

    runner = Runner()
    image = build_image(layout, template=template, runner=runner)

    if action == "update":
        update(image, device, layout, runner, yes=True)
    else:
        install(
            image,
            device,
            layout,
            runner,
            yes=True,
            explicit_home=home is not None,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
