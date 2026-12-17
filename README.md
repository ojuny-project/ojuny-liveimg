# ojuny-liveimg

Build a bootable persistent USB image from a configured ojuny template.

## How it works

- The OS image is a GPT disk with a BIOS boot partition, an ESP and an ext4 OS
  root labelled `ojuny-os`.
- `/home` is a separate ext4 partition labelled `ojuny-home`.
- The OS runs from a tmpfs root, a read-only OS partition and an overlay nix
  store. Impermanence persists `/home` and `/var/lib/nixos`.
- Replacing the OS image updates the system. The home partition is not touched.
- The image carries the template's user and hostname. Configure the template,
  then build the USB from it.

## Requirements

- Nix with `nix-command` and `flakes`.
- `x86_64-linux` or `aarch64-linux`. The template and its packages must support
  the target system.
- A template that exposes `flake.modules.nixos.liveimg-base`. See
  [docs/template-contract.md](docs/template-contract.md).
- A USB device. The installer refuses internal disks and mounted devices.

## Build

```sh
nix run .#build -- --size 32G
```

The image is written to `ojuny-liveimg.img`. Add `--root-size` or `--home-size`
to set the split explicitly, `--template` to build a custom template and
`--branch` to pick a template branch.

```sh
nix run .#build -- \
  --template github:you/ojuny-template \
  --size 64G \
  --root-size 32G \
  --home-size 24G \
  --output ~/images/ojuny.img
```

A GitHub web URL is converted to a flake reference, so
`https://github.com/you/ojuny-template` becomes
`github:you/ojuny-template`.

The builtin template needs a user. Pass `--username` and `--hashed-password`,
plus `--hostname` and `--fullname` when needed. The build copies the template and
runs the template's `prepare-repo` app to generate one user with its
home-manager wiring. A custom template is built as-is unless the user flags are
passed.

Add `--branch` to build a branch of the template repository:

```sh
nix run .#build -- \
  --template github:you/ojuny-template \
  --branch device/laptop \
  --output ~/images/laptop.img
```

The branch is appended to `github:` and `gitlab:` references, for example
`github:you/ojuny-template` becomes `github:you/ojuny-template/device/laptop`.
For `git+`, `http`, `https`, `ssh` and `git@` references it is added as a
`ref` query parameter. `path:` and local templates cannot select a branch; use
a git reference instead.

## One fork, several devices

Keep one fork of the template and a branch per device. Each branch carries that
device's hostname, users and packages, so the branches stay independent while
the repository stays shared.

```sh
git clone git@github.com:you/ojuny-template.git
cd ojuny-template
git checkout -b device/laptop
# configure the laptop hostname and user, then commit and push
git push -u origin device/laptop

nix run .#build -- \
  --template github:you/ojuny-template \
  --branch device/laptop \
  --output ~/images/laptop.img

nix run .#build -- \
  --template github:you/ojuny-template \
  --branch device/desktop \
  --output ~/images/desktop.img
```

Each device updates with the image built from its own branch.

## Interactive

Run with no arguments to walk through the choices:

```sh
nix run .#default
```

It asks for the action (build, install or update), the template (builtin or
custom), the template branch, the builtin user name and password, the sizes, the
output and the USB device. The builtin template needs that user because its
default account has no password. A custom template keeps its own user.

For a custom git template the wizard runs `git ls-remote --heads` and lists the
repository branches. Pick one by number or name, or type any other branch. Leave
the branch empty to use the template's default branch.

The builtin template also prompts from the `build` command when it runs on a
terminal. For non-interactive use, pass `--username` and `--hashed-password`.

## Install

```sh
sudo nix run .#install -- \
  --device /dev/sdX \
  --image ojuny-liveimg.img \
  --size 32G \
  --yes
```

The installer writes the image and applies the same disko disk layout to create
and format `ojuny-home`. Pass `--home-size` to set the home partition explicitly.

## Update

```sh
sudo nix run .#update -- \
  --device /dev/sdX \
  --image ojuny-liveimg.img \
  --size 32G \
  --root-size 32G \
  --yes
```

The updater verifies the `ojuny-os` and `ojuny-home` layout and the marker on
the home partition, then writes only the BIOS boot, ESP and OS root partitions.
The GPT and the home partition are left untouched.

## Sizing

- `--size` is the total planned layout, minimum 16G.
- `--root-size` sets the OS root partition.
- `--home-size` sets the home partition.
- Without an explicit split, root is half of the usable space with an 8G floor
  and home takes the remainder with a 2G floor.
- An update must use the same `--root-size` as the installed stick.

## Template

A template ships a backend file, for example
`modules/backend/liveimg.nix`, that declares
`flake.modules.nixos.liveimg-base`. The module imports the configured system
minus build-host hardware and the ordinary install layout. The liveimg layer
adds filesystems, bootloader, portable hardware and impermanence.

User preparation uses the template's `prepare-repo` application from
`docs/12-flake-module-contract.md`. The liveimg copies the template and runs
`prepare-repo` with `--root`, `--template`, `--username`, `--hashed-password`,
`--hostname` and `--non-interactive`. The template's `prepare-repo` writes the
single user, its home-manager block and `ojuny.primaryUser`.

## Multi-architecture

`flake.nix` declares `x86_64-linux` and `aarch64-linux`. The image and CLI are
exposed for both. Building the other architecture uses the normal Nix cross or
remote-builder path. The template and its packages must support the target
system; otherwise the platform check stops with the target system.

## Built-in apps

The flake exposes `apps.build`, `apps.install` and `apps.update`. The image
also carries `ojuny-liveimg` and `ojuny-liveimg-tui`. The TUI is a desktop
entry that runs the no-argument wizard through `pkexec`: template, builtin user,
sizes, device and build plus install or update.

## Limits

- The OS partition size is fixed at first install.
- Updating the USB the machine booted from is not possible. Use a host system
  or a second live medium.
- Package installs and system changes outside `/home` and `/var/lib/nixos` are
  transient.

## Documentation

- [docs/mechanism.md](docs/mechanism.md): the storage, runtime and update model.
- [docs/template-contract.md](docs/template-contract.md): the required
  `liveimg-base` module.

## License

GPL-3.0. See [LICENSE](LICENSE).
