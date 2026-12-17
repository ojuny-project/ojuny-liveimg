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

## User preparation

`ojuny-liveimg` uses the template's `prepare-repo` application from
`docs/12-flake-module-contract.md` when a user is supplied. The builtin template
always needs a user. A custom template is built as-is unless `--username` and
`--hashed-password` (and optionally `--hostname`, `--fullname`) are passed.

The liveimg copies the template and runs `prepare-repo --root <copy> --template
<source> --username ... --hashed-password ... --hostname ... --non-interactive`.
The template's `prepare-repo` writes one `users.users.<name>` account, its
`home-manager.users.<name>` and `ojuny.primaryUser`. It rewrites the template's
users module, so extra imports placed in that module must instead be added
conditionally by the template's own `prepare-repo`, or imported by a module that
`prepare-repo` does not rewrite.

## What belongs in `liveimg-base`

Include the modules that define the configured system: configuration,
networking, desktop, applications, users, updates and the first-boot wizard.

Exclude the modules that describe the build host or the ordinary install
layout:

- `system-hardware`
- `system-hardware-quirks`
- `system-facter` (the front page). Import `system-facter-backend` instead so
  the `ojuny.hardware.gpu` options exist; the generic GPU mode ignores the
  detected values and forces `hardware.facter.reportPath = null`.
- `system-bootloader`
- `system-bootloader-limits`
- `system-secureboot`
- `system-multiboot-backend`
- `system-recovery-backend`
- `system-bootorder`

Include `system-hardware-profile` for the `ojuny.hardware.detected*` option
declarations.

The liveimg layer supplies the filesystems, bootloader, portable hardware and
impermanence on top of `liveimg-base`. The template's `liveimg-base` pins its
own safe defaults where it defines them, for example
`ojuny.gpu = lib.mkForce "generic"` and `ojuny.patches = lib.mkForce true`. The
generic GPU mode uses Mesa and `modesetting` without the software environment,
facter detection or a facter report path.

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
