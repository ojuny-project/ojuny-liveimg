import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .runner import Runner

SETTINGS_FLAKE = """{{
  outputs = {{ self }}: {{
    settings = {{
      size = "{size}";
      rootSize = "{root}";
      homeSize = "{home}";
      espSize = "{esp}";
      ef02Size = "{ef02}";
      imageSize = "{image}";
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


def normalize_template(value):
    if not value:
        return None
    if value.startswith(("github:", "git+", "path:", "file:", "flake:")):
        return value
    match = re.fullmatch(r"https?://github\.com/([^/]+)/([^/#?]+)/?", value)
    if match:
        owner, repo = match.group(1), match.group(2)
        if repo.endswith(".git"):
            repo = repo[:-4]
        return f"github:{owner}/{repo}"
    return value


REMOTE_PREFIXES = ("git+", "git://", "http://", "https://", "ssh://", "git@")
LOCAL_PREFIXES = ("path:", "file:", "/", "./", "../", "~")


def apply_branch(template, branch):
    if not branch:
        return template
    if not template:
        raise RuntimeError("--branch needs a template")
    if template.startswith(("github:", "gitlab:")):
        return f"{template.rstrip('/')}/{branch}"
    if template.startswith(REMOTE_PREFIXES):
        separator = "&" if "?" in template else "?"
        return f"{template}{separator}ref={branch}"
    if template.startswith(LOCAL_PREFIXES):
        raise RuntimeError(
            f"--branch does not apply to the local template {template!r}; "
            "use a github:, gitlab:, git+, http, https, ssh or git@ reference"
        )
    raise RuntimeError(
        f"--branch does not apply to the template reference {template!r}; "
        "use a github:, gitlab:, git+, http, https, ssh or git@ reference"
    )


def _is_local(template):
    return template is not None and template.startswith(LOCAL_PREFIXES)


def _write_settings(directory, layout):
    values = layout.settings()
    path = Path(directory) / "settings"
    path.mkdir()
    (path / "flake.nix").write_text(
        SETTINGS_FLAKE.format(
            size=values["size"],
            root=values["rootSize"],
            home=values["homeSize"],
            esp=values["espSize"],
            ef02=values["ef02Size"],
            image=values["imageSize"],
        )
    )
    return path


def _prepare_template(tmp, template, system, user, hostname, fullname, runner):
    prepared = Path(tmp) / "prepared"

    if template is None:
        template_source = runner.run(
            [
                "nix",
                "build",
                "--no-link",
                "--print-out-paths",
                f"{source()}#packages.{system}.template-source",
            ],
            capture=True,
        )
        command = ["nix", "run", f"{source()}#prepare-repo", "--"]
    else:
        local = _is_local(template)
        metadata = ["nix", "flake", "metadata", "--json"]
        if not local:
            metadata.append("--refresh")
        metadata.append(template)
        template_source = json.loads(runner.run(metadata, capture=True))["path"]
        command = ["nix", "run"]
        if not local:
            command.append("--refresh")
        command += [f"{template}#prepare-repo", "--"]

    command += [
        "--root",
        str(prepared),
        "--template",
        template_source,
        "--username",
        user["name"],
        "--hashed-password",
        user["hashedPassword"],
        "--hostname",
        hostname,
        "--non-interactive",
    ]
    name = user.get("fullname") or fullname
    if name:
        command += ["--fullname", name]
    runner.run(command)
    return prepared


def build_image(
    layout,
    template=None,
    branch=None,
    user=None,
    hostname=None,
    fullname=None,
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
        template = apply_branch(normalize_template(template), branch)
        prepared = None
        if user is not None and not runner.dry_run:
            prepared = _prepare_template(
                tmp,
                template,
                system,
                user,
                hostname or "ojuny",
                fullname,
                runner,
            )
        if prepared is not None:
            template_override = f"path:{prepared}"
            refresh = False
        else:
            template_override = template
            refresh = template is not None and not _is_local(template)
        if template_override:
            argv += ["--override-input", "ojuny-template", template_override]
            if refresh:
                argv.append("--refresh")

        try:
            script = runner.run(argv, capture=True)
        except subprocess.CalledProcessError as error:
            for stream in (error.stdout, error.stderr):
                if stream:
                    print(stream, file=sys.stderr)
            raise RuntimeError(f"nix build failed with exit {error.returncode}") from error
        if runner.dry_run:
            return None

        build_dir = Path(tmp) / "build"
        build_dir.mkdir()
        script_argv = [script]
        if build_memory:
            script_argv += ["--build-memory", str(build_memory)]
        try:
            runner.run(script_argv, cwd=build_dir)
        except subprocess.CalledProcessError as error:
            raise RuntimeError(
                "the image builder failed; the OS root partition is probably too small "
                f"for the template closure (exit {error.returncode})"
            ) from error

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
