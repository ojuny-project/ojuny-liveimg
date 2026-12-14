{
  inputs,
  self,
  lib,
  system,
  settings,
  modules ? [ ],
}:
let
  template = inputs.ojuny-template;

  base =
    if template ? modules.nixos.liveimg-base then
      template.modules.nixos.liveimg-base
    else
      throw ''
        ojuny-liveimg: the template does not provide flake.modules.nixos.liveimg-base.
        Add modules/backend/liveimg.nix to the template. See docs/template-contract.md.
      '';
in
lib.nixosSystem {
  inherit system;

  specialArgs = {
    inherit
      inputs
      self
      ;
    liveimgSettings = settings;
  };

  modules = [
    base
    ../modules/liveimg.nix
    ../modules/boot.nix
    ../modules/hardware.nix
    ../modules/disko.nix
    ../modules/settings.nix
    ../modules/user.nix
  ] ++ modules;
}
