import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from .runner import Runner

SETTINGS_FLAKE = """{{
  outputs = {{ self }}: {{
    settings = {{
      size = "{size}";
      rootSize = "{root}";
      homeSize = "{home}";
    }};
  }};
}}
"""


def host_system():
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return "x86_64-linux"
    if machine in ("aarch64", "arm64"):
        return "aarch64-linux"
    raise RuntimeError(f"unsupported host architecture: {machine}")


def source():
    return os.environ.get("OJUNY_LIVEIMG_SOURCE", os.getcwd())


def _write_settings(directory, layout):
    values = layout.settings()
    path = Path(directory) / "settings"
    path.mkdir()
    (path / "flake.nix").write_text(
        SETTINGS_FLAKE.format(
            size=values["size"],
            root=values["rootSize"],
            home=values["homeSize"],
        )
    )
    return path


def build_image(
    layout,
    template=None,
    system=None,
    runner=None,
    output=None,
    qcow2=False,
    build_memory=None,
):
    runner = runner or Runner()
    system = system or host_system()

    with tempfile.TemporaryDirectory() as tmp:
        settings = _write_settings(tmp, layout)
        argv = [
            "nix",
            "build",
            "--no-link",
            "--print-out-paths",
            f"{source()}#packages.{system}.image",
            "--override-input",
            "settings",
            f"path:{settings}",
        ]
        if template:
            argv += ["--override-input", "ojuny-template", template]

        script = runner.run(argv, capture=True)
        if runner.dry_run:
            return None

        build_dir = Path(tmp) / "build"
        build_dir.mkdir()
        script_argv = [script]
        if build_memory:
            script_argv += ["--build-memory", str(build_memory)]
        runner.run(script_argv, cwd=build_dir)

        raw = next(build_dir.glob("*.raw"), None)
        if raw is None:
            raise RuntimeError("the image builder produced no .raw file")

        target = Path(output or "ojuny-liveimg.img")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(raw), target)

        if qcow2:
            subprocess.run(
                [
                    "qemu-img",
                    "convert",
                    "-f",
                    "raw",
                    "-O",
                    "qcow2",
                    str(target),
                    str(target.with_suffix(".qcow2")),
                ],
                check=True,
            )

        print(f"image: {target}")
        print(f"size: {target.stat().st_size} bytes")
        subprocess.run(["sha256sum", str(target)], check=True)
        return target
