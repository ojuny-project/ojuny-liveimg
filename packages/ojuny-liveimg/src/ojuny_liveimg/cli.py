import argparse
import sys

from .build import build_image
from .devices import DeviceError, describe_device, list_devices
from .install import install
from .runner import Runner
from .size import SizeError, compute_layout
from .update import update


def _size_arguments(parser):
    parser.add_argument("--size")
    parser.add_argument("--root-size")
    parser.add_argument("--home-size")


def _build_user(args, template):
    if args.username or args.hashed_password:
        if not (args.username and args.hashed_password):
            raise RuntimeError("--username and --hashed-password must be used together")
        return {
            "name": args.username,
            "fullname": args.fullname,
            "hashedPassword": args.hashed_password,
        }
    if template is None:
        if sys.stdin.isatty():
            from .interactive import ask_user

            return ask_user()
        raise RuntimeError(
            "the builtin template needs a user; pass --username and --hashed-password "
            "or run without arguments for the interactive mode"
        )
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        from .interactive import main as wizard

        return wizard()

    parser = argparse.ArgumentParser(prog="ojuny-liveimg")
    parser.add_argument("--dry-run", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)

    build = commands.add_parser("build")
    _size_arguments(build)
    build.add_argument("--template")
    build.add_argument("--branch")
    build.add_argument("--username")
    build.add_argument("--fullname")
    build.add_argument("--hashed-password")
    build.add_argument("--hostname", default="ojuny")
    build.add_argument("--system")
    build.add_argument("--output")
    build.add_argument("--qcow2", action="store_true")
    build.add_argument("--build-memory", type=int)

    install_parser = commands.add_parser("install")
    _size_arguments(install_parser)
    install_parser.add_argument("--device", required=True)
    install_parser.add_argument("--image", required=True)
    install_parser.add_argument("--yes", action="store_true")
    install_parser.add_argument("--force", action="store_true")

    update_parser = commands.add_parser("update")
    _size_arguments(update_parser)
    update_parser.add_argument("--device", required=True)
    update_parser.add_argument("--image", required=True)
    update_parser.add_argument("--yes", action="store_true")
    update_parser.add_argument("--force", action="store_true")

    commands.add_parser("list")

    status = commands.add_parser("status")
    status.add_argument("--device", required=True)

    args = parser.parse_args(argv)
    runner = Runner(dry_run=args.dry_run)

    try:
        if args.command == "build":
            layout = compute_layout(args.size, args.root_size, args.home_size)
            user = _build_user(args, args.template)
            build_image(
                layout,
                template=args.template,
                branch=args.branch,
                user=user,
                hostname=args.hostname,
                fullname=args.fullname,
                system=args.system,
                runner=runner,
                output=args.output,
                qcow2=args.qcow2,
                build_memory=args.build_memory,
            )
        elif args.command == "install":
            layout = compute_layout(args.size, args.root_size, args.home_size)
            install(
                args.image,
                args.device,
                layout,
                runner,
                yes=args.yes,
                force=args.force,
                explicit_home=args.home_size is not None,
            )
        elif args.command == "update":
            layout = compute_layout(args.size, args.root_size, args.home_size)
            update(
                args.image,
                args.device,
                layout,
                runner,
                yes=args.yes,
                force=args.force,
            )
        elif args.command == "list":
            for line in list_devices():
                print(line)
        elif args.command == "status":
            print(describe_device(args.device))
    except (SizeError, DeviceError, RuntimeError) as error:
        print(f"ojuny-liveimg: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
