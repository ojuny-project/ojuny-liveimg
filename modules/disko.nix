{ inputs, lib, liveimgSettings, ... }:
let
  sizes = import ../lib/size.nix { inherit lib; };
in
{
  imports = [
    inputs.disko.nixosModules.disko
  ];

  disko.devices.disk.main = {
    device = "/dev/vda";
    type = "disk";
    imageSize = sizes.imageSize liveimgSettings;
    imageName = "ojuny-liveimg";

    content = {
      type = "gpt";
      partitions = {
        bios = {
          size = "1M";
          type = "EF02";
        };

        esp = {
          size = "4G";
          type = "EF00";
          content = {
            type = "filesystem";
            format = "vfat";
            extraArgs = [
              "-n"
              "ojuny-boot"
            ];
            mountpoint = "/boot";
            mountOptions = [ "umask=0077" ];
          };
        };

        root = {
          size = liveimgSettings.rootSize;
          type = "8300";
          content = {
            type = "filesystem";
            format = "ext4";
            extraArgs = [
              "-L"
              "ojuny-os"
            ];
            mountpoint = "/";
          };
        };
      };
    };
  };
}
