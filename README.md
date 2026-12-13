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
to set the split explicitly, and `--template` to build a custom template.

```sh
nix run .#build -- \
  --template github:you/ojuny-template \
  --size 64G \
  --root-size 32G \
  --home-size 24G \
  --output ~/images/ojuny.img
```

## Install

```sh
sudo nix run .#install -- \
  --device /dev/sdX \
  --image ojuny-liveimg.img \
  --size 32G \
  --yes
```

The installer writes the image, expands the partition table, creates
`ojuny-home` and formats it. Pass `--home-size` to set the home partition
explicitly. Without it, the home partition fills the device remainder.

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

A ready copy for `ojuny-template` is in
`contrib/ojuny-template/modules/backend/liveimg.nix`.

## Multi-architecture

`flake.nix` declares `x86_64-linux` and `aarch64-linux`. The image and CLI are
exposed for both. Building the other architecture uses the normal Nix cross or
remote-builder path. The template and its packages must support the target
system; otherwise the platform check stops with the target system.

## Built-in apps

The flake exposes `apps.build`, `apps.install` and `apps.update`. The image
also carries `ojuny-liveimg` and `ojuny-liveimg-tui`. The TUI is a desktop
entry that lists attached ojuny-liveimg USBs, asks for the sizes, confirms the
device and runs build plus install or update through `pkexec`.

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
