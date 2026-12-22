{ inputs, liveimgSettings, ... }:
{
  imports = [
    inputs.disko.nixosModules.disko
  ];

  disko.devices.disk.main = {
    device = "/dev/vda";
    type = "disk";
    imageSize = liveimgSettings.imageSize;
    imageName = "ojuny-liveimg";

    content = {
      type = "gpt";
      partitions = {
        bios = {
          size = liveimgSettings.ef02Size;
          type = "EF02";
          priority = 1;
        };

        esp = {
          size = liveimgSettings.espSize;
          type = "EF00";
          priority = 2;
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
          priority = 3;
          content = {
            type = "filesystem";
            format = "ext4";
            extraArgs = [
              "-L"
              "ojuny-os"
              "-E"
              "lazy_itable_init=0,lazy_journal_init=0"
            ];
            mountpoint = "/";
          };
        };
      };
    };
  };
}
