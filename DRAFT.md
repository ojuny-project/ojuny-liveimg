# ojuny-liveimg mechanism draft

Status: draft, not implemented. Date: 2026-12-13.

## 1. Purpose

`ojuny-liveimg` turns a configured ojuny template into a bootable USB image.
The flow is: configure the template (user, hostname, apps, settings), then
build the image from that template and write it to a USB. `/home` lives on a
separate partition so a new image replaces the operating system without
touching user data.

The image carries the template's user and hostname. The tool does not create a
neutral account or first-boot setup step.

## 2. What exists

- `core/ojuny-liveimg` is a stub: `README.md`, `.gitignore`, `LICENSE`.
- The current persistent image lives in `mainline/ojuny-installer`:
  - `nixos/persistent.nix` builds a raw GPT disk image at
    `imageSize = "32G"`.
  - Layout: EF02 (1M), ESP vfat 4G, root ext4 `100%` labelled
    `ojuny-persist`.
  - Runtime: `/` tmpfs, `/persist` is the root partition, `/nix/store` is an
    overlay with lower `/persist/nix/store` and a tmpfs upper. `/home` is
    persisted by impermanence from `/persist/home`, together with
    `/var/lib/nixos`.
  - `/home` is inside the image, so replacing the image replaces `/home`.
  - `flake.nix:201` exposes `ojuny-image-persistent`; `flake.nix:224`
    exposes `apps.make-persistent-image`; `scripts/make-persistent-image.sh`
    renames the disko `.raw` output to `.img`.
  - `docs/persistent-image.md` documents the runtime model.
- The template module contract is
  `mainline/ojuny-template/docs/12-flake-module-contract.md`. A template
  exposes `flake.modules.nixos.host-imports` and
  `flake.nixosConfigurations.<host>`.
- `docs/00-overview.md:98` states the template has no disko and uses a
  generated `hardware.nix`. `docs/13-external-media.md` defines the
  removable-media sync guarantees.
- The installer second-drive `/home` plan
  `AI-output/ojuny/installer/plans/second-drive-home-install-2026-12-13.md`
  covers install ISOs and explicitly excludes `ojuny-image-persistent`.

## 3. Target model

The image is the operating system only. `/home` is a separate partition on the
same USB, outside the OS image. Updating means writing a new OS image over the
OS partitions and leaving the home partition untouched.

The image stays USB-bootable: GPT, BIOS and UEFI, tmpfs root, read-only OS
partition, overlay nix store, and impermanence for the non-home state.

## 4. USB layout

| # | partition | size | filesystem / label | in OS image |
|---|-----------|------|---------------------|-------------|
| 1 | BIOS boot | 1M | EF02 | yes |
| 2 | ESP | 4G | vfat `ojuny-boot` | yes |
| 3 | OS root | `--root-size` | ext4 `ojuny-os` | yes |
| 4 | home | `--home-size` or remainder | ext4 `ojuny-home` | no |

The OS image is a full GPT image with partitions 1 to 3. The installer writes
the image and creates partition 4 in the remaining space. The updater writes
only partitions 1 to 3 and never touches the GPT or partition 4.

## 5. Build mechanism

- Flake inputs: `nixpkgs`, `ojuny-template` (default), `disko`,
  `impermanence`, and a local `settings` input for build parameters.
- Image system = the template's `flake.modules.nixos.liveimg-base` plus a
  `liveimg` layer.
- The `liveimg` layer forces:
  - `fileSystems."/"` tmpfs and `/nix/.rw-store` tmpfs.
  - `/nix/.ro-store` = OS partition by label, read-only.
  - `/nix/store` overlay with lower `/nix/.ro-store` and a tmpfs upper.
  - `/home` = home partition by label.
  - `/var/lib/nixos` and `/etc/machine-id` persisted on the home partition so
    they survive updates.
  - `boot.loader.grub` removable EFI plus the BIOS path, matching
    `persistent.nix:138-143`.
  - A portable hardware layer instead of the build host's generated hardware.
- The layer does not override `users.users`, `networking.hostName`, the display
  manager, or auto-login. The template's values are kept.
- Output: raw image renamed `.img`, with size and sha256 printed. Optional
  `.qcow2` as today.
- Build arguments: `--template`, `--size`, `--root-size`, `--home-size`,
  `--output`, `--qcow2`, `--build-memory`.

## 6. Runtime model

- `/` tmpfs. Writes outside persisted paths are lost on reboot.
- `/nix/store` overlay. The lower layer is the read-only OS partition; the
  upper layer is tmpfs. Package installs and system updates are transient.
- `/home` is a real ext4 mount from `ojuny-home` and survives OS updates.
- `/var/lib/nixos` and `/etc/machine-id` persist on the home partition.
- Impermanence remains the mechanism for the tmpfs root and the explicit
  persisted paths.
- This replaces the current `/persist/home` bind. `/home` is no longer inside
  the OS image.

## 7. Sizing

- `--size` is the total planned USB layout, minimum 16G.
- `--root-size` sets the OS root partition explicitly.
- `--home-size` sets the home partition explicitly.
- Without an explicit split, the tool derives root and home from `--size`
  with a root floor and a home floor.
- Explicit sizes override the derived split. If both are given they must fit
  with EF02 and ESP inside `--size`. If one is given, the other is derived
  from `--size`. A total below 16G is rejected.

## 8. Install mechanism

`ojuny-liveimg install`:

1. Resolve and validate the target: USB, not the root disk, not the live
   medium, not mounted, and capable of holding the OS image plus the home
   partition.
2. Write the OS image to the start of the device.
3. Move the backup GPT to the device end and create `ojuny-home` in the
   remainder at `--home-size` or the available space.
4. Format the home partition and wait for its node.
5. Sync and report the device, labels and sizes.

## 9. Update mechanism

`ojuny-liveimg update`:

1. Build or accept a new OS image whose partitions 1 to 3 match the installed
   stick.
2. Verify the target is an ojuny-liveimg stick by its labels and a marker file
   on the home partition.
3. Write EF02, ESP and the OS root from the new image at the offsets already
   on the stick.
4. Leave the GPT and the home partition untouched.
5. Sync and report.

The OS partition size is fixed at first install. An update built with a
different `--root-size` cannot be applied by partition content swap alone,
because the home partition start would move. Updates must use the same
`--root-size` as the installed layout. Resizing is a separate operation.

## 10. Template compatibility

- A build without `--template` uses `ojuny-template`.
- A build with `--template <flake-ref>` uses that template via
  `--override-input`.
- Every relevant template must ship a new backend file, for example
  `modules/backend/liveimg.nix` in `ojuny-template`.
- The file declares `flake.modules.nixos.liveimg-base`.
- `liveimg-base` imports the template modules the live image needs and
  excludes build-host hardware, bootloader and partitioning.
- The liveimg layer supplies filesystems, bootloader, portable hardware and
  impermanence on top of `liveimg-base`.
- `docs/12-flake-module-contract.md` gains a `liveimg-base` row with no
  fallback. The builder reports a template without the module instead of
  falling back to `host-imports`.
- The default `ojuny-template` gets `modules/backend/liveimg.nix`; each other
  relevant template adds its own.

## 11. Portable hardware

`liveimg-base` excludes the generated `system-hardware`, `system-bootloader`
and build-host `facter.json` profile. The liveimg layer supplies a portable
hardware configuration: broad initrd kernel modules, `hardware.enableAllHardware`,
a generic platform, and a safe GPU default.

## 12. Built-in apps

- New package `ojuny-liveimg` with `build`, `install`, `update`, `list`,
  `status`.
- Flake apps: `apps.build`, `apps.install`, `apps.update`.
- A desktop entry and settings page that call the CLI, so a user plugs in a USB
  and runs the installer or updater without a terminal.
- The image carries `ojuny-liveimg`, so a booted live USB can create or update
  another USB.
- Updating the USB the machine booted from is not possible. The updater runs
  from a host system or a second live medium.

## 13. Decisions recorded

- `--size` is total size. `--root-size` and `--home-size` set the split.
- The template must expose `flake.modules.nixos.liveimg-base`, added as a
  backend file such as `modules/backend/liveimg.nix`.
- The image carries the template's user and hostname. The flow is configure the
  template, then build and write the live USB.
- GRUB removable EFI plus BIOS is the proposed bootloader default.

## 14. References

- `mainline/ojuny-installer/nixos/persistent.nix`
- `mainline/ojuny-installer/scripts/make-persistent-image.sh`
- `mainline/ojuny-installer/docs/persistent-image.md`
- `mainline/ojuny-installer/flake.nix`
- `mainline/ojuny-template/docs/12-flake-module-contract.md`
- `mainline/ojuny-template/docs/00-overview.md`
- `mainline/ojuny-template/docs/13-external-media.md`
- `mainline/ojuny-template/modules/07-system/00-imports.nix`
- `mainline/ojuny-template/modules/07-system/00-host.nix`
- `AI-output/ojuny/installer/plans/second-drive-home-install-2026-12-13.md`
