# ojuny-liveimg mechanism

Status: implementation in progress. Date: 2026-12-13.

## Purpose

`ojuny-liveimg` turns a configured ojuny template into a bootable USB image.
The flow is: configure the template (user, hostname, apps, settings), then
build the image from that template and write it to a USB. `/home` lives on a
separate partition so a new image replaces the operating system without
touching user data.

The image carries the template's user and hostname. The tool does not create a
neutral account or first-boot setup step. The template's own first-boot wizard
stays. The builtin template needs a user; the build copies the template and runs
its `prepare-repo` application to write the single user, its home-manager block
and `ojuny.primaryUser`. A custom template is built as-is unless user flags are
passed.

## Artifacts

- The OS image is a GPT disk image with EF02, ESP and an ext4 OS root labelled
  `ojuny-os`.
- The home partition is not part of the OS image. The installer writes the image
  and applies the same disko disk layout, settings and partition numbering to
  create and format `ojuny-home`.
- Updating writes only EF02, ESP and the OS root. The GPT and the home
  partition are left untouched.

## USB layout

| # | partition | size | filesystem / label | in OS image |
|---|-----------|------|---------------------|-------------|
| 1 | BIOS boot | 1M | EF02 | yes |
| 2 | ESP | 4G | vfat `ojuny-boot` | yes |
| 3 | OS root | `--root-size` | ext4 `ojuny-os` | yes |
| 4 | home | `--home-size` | ext4 `ojuny-home` | no |

## Runtime model

- `/` is tmpfs.
- `/nix/.ro-store` is the read-only OS partition.
- `/nix/.rw-store` is tmpfs.
- `/nix/store` is an overlay with lower `/nix/.ro-store/nix/store` and a tmpfs
  upper.
- `/home` is the `ojuny-home` partition, mounted from initrd with
  `neededForBoot = true` before activation and the greeter.
- Impermanence persists `/var/lib/nixos` from `/home/.ojuny-persist`.
- `/home` and `/var/lib/nixos` survive OS updates.
- NixOS `users` activation creates each normal user's home directory with the
  correct owner, so `/home/<name>` is writable on the first boot and on updates.
- The liveimg activation marks the first-boot wizard complete for each normal
  user under `/home/<name>/.config/ojuny-welcome/config.json`.
- The current boot journal is written to
  `/home/.ojuny-liveimg-logs/boot.log`, with the previous boot in
  `boot.previous.log`. Periodic diagnostics are written to
  `/home/.ojuny-liveimg-logs/diagnostics.txt`. The `ojuny-liveimg-diagnostics`
  command updates the diagnostics snapshot on demand. Mount the `ojuny-home`
  partition on another system to read the files after a boot failure.
- `ojuny-liveimg-preload` resolves the desktop applications and common commands
  from the system and user profiles, expands their Nix store closures, and
  touches those closures into memory with `vmtouch` before the greeter starts.
- Both ext4 filesystems are created with lazy inode and journal initialization
  disabled so no `ext4lazyinit` runs on the slow USB during boot, and `/home`
  is mounted with `noatime`.

## Sizing

- `--size` is the total planned USB layout, minimum 16G.
- `--root-size` sets the OS root explicitly.
- `--home-size` sets the home partition explicitly.
- Without an explicit split, root is half of the usable space with an 8G floor
  and home takes the remainder with a 2G floor.
- Explicit sizes override the derived split and must fit inside `--size`.
- The installer writes the image and applies the same layout settings to create
  the home partition.

## Template contract

Every relevant template ships a backend file that declares
`flake.modules.nixos.liveimg-base`. See `template-contract.md`. The builder
stops with a named error when the module is missing. There is no fallback.
User preparation uses the template's `prepare-repo` application.

## Multi-system outputs

`flake.nix` declares `x86_64-linux` and `aarch64-linux`. The image and the CLI
are exposed per system. Building an image for the other architecture uses the
normal Nix cross or remote-builder path. The template and its packages must
support the target system; otherwise the evaluation stops with the package that
does not.

## Bootloader

GRUB with removable EFI and the BIOS path, matching the earlier persistent
image.

## Limits

- The OS partition size is fixed at first install. An update must use the same
  `--root-size` as the installed stick.
- Updating the USB the machine booted from is not possible. The updater runs
  from a host system or a second live medium.
- Package installs and system changes outside `/home` and `/var/lib/nixos` are
  transient.
