{ lib, pkgs, ... }:
{
  hardware.enableAllHardware = lib.mkForce true;

  hardware.cpu.intel.updateMicrocode =
    lib.mkIf (!pkgs.stdenv.hostPlatform.isx86_64) (lib.mkForce false);
  hardware.cpu.amd.updateMicrocode =
    lib.mkIf (!pkgs.stdenv.hostPlatform.isx86_64) (lib.mkForce false);

  hardware.graphics.enable = lib.mkForce true;
  hardware.graphics.enable32Bit =
    lib.mkIf pkgs.stdenv.hostPlatform.isx86_64 (lib.mkForce true);
  hardware.graphics.extraPackages = lib.mkAfter (
    [
      pkgs.mesa
      pkgs.libva
      pkgs.vulkan-loader
    ]
    ++ lib.optionals pkgs.stdenv.hostPlatform.isx86_64 [
      pkgs.intel-media-driver
      pkgs.libva-vdpau-driver
      pkgs.libvdpau-va-gl
    ]
  );

  services.xserver.videoDrivers = lib.mkForce [ "modesetting" ];

  environment.sessionVariables = {
    LIBGL_ALWAYS_SOFTWARE = lib.mkForce null;
    GALLIUM_DRIVER = lib.mkForce null;
    MESA_LOADER_DRIVER_OVERRIDE = lib.mkForce null;
    GSK_RENDERER = lib.mkForce null;
    WEBKIT_DISABLE_COMPOSITING_MODE = lib.mkForce null;
    VK_DRIVER_FILES = lib.mkForce null;
    QSG_RENDER_LOOP = lib.mkForce "threaded";
  };
}
