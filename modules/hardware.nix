{ lib, pkgs, ... }:
{
  hardware.enableAllHardware = lib.mkForce true;

  hardware.cpu.intel.updateMicrocode =
    lib.mkIf (!pkgs.stdenv.hostPlatform.isx86_64) (lib.mkForce false);
  hardware.cpu.amd.updateMicrocode =
    lib.mkIf (!pkgs.stdenv.hostPlatform.isx86_64) (lib.mkForce false);
}
