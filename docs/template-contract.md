# Template contract

`ojuny-liveimg` requires the template to expose a NixOS module named
`flake.modules.nixos.liveimg-base`.

## Required file

Place the module in the template backend, for example:

- `ojuny-template`: `modules/backend/liveimg.nix`
- any other template: a file under its backend directory

The file declares:

```nix
{ self, inputs, ... }:
{
  flake.modules.nixos.liveimg-base = {
    imports = [ /* modules relevant to the live image */ ];
    home-manager.sharedModules = [ /* home modules relevant to the live image */ ];
  };
}
```

A ready copy for `ojuny-template` is in
`contrib/ojuny-template/modules/backend/liveimg.nix`.

## What belongs in `liveimg-base`

Include the modules that define the configured system: configuration,
networking, desktop, applications, users, updates and the first-boot wizard.

Exclude the modules that describe the build host or the ordinary install
layout:

- `system-hardware`
- `system-hardware-quirks`
- `system-facter` (the front page). Import `system-facter-backend` instead so
  the `ojuny.hardware.gpu` options exist, and force the build-host values off.
- `system-bootloader`
- `system-bootloader-limits`
- `system-secureboot`
- `system-multiboot-backend`
- `system-recovery-backend`
- `system-bootorder`

Include `system-hardware-profile` for the `ojuny.hardware.detected*` option
declarations, and force the detected values off in `liveimg-base`.

The liveimg layer supplies the filesystems, bootloader, portable hardware and
impermanence on top of `liveimg-base`. The template's `liveimg-base` pins its
own safe defaults where it defines them, for example
`ojuny.gpu = lib.mkForce "none"`, `ojuny.plymouth.enable = lib.mkForce false`
and `ojuny.patches = lib.mkForce true`.

## Builder behaviour

`lib/mk-image.nix` reads `inputs.ojuny-template.modules.nixos.liveimg-base`.
When the module is absent, the build stops with a message that names the
missing module and this file. There is no fallback to `host-imports`.

## Contract document update

`ojuny-template/docs/12-flake-module-contract.md` gains this row:

| Generated content | Module name | Fallback when no module exists |
| --- | --- | --- |
| Live image base | `flake.modules.nixos.liveimg-base` | none; required for `ojuny-liveimg` |

The module lives in the template backend, next to the other backend modules.
