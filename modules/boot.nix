{ lib, ... }:
{
  boot.loader.systemd-boot.enable = lib.mkForce false;
  boot.loader.grub.enable = lib.mkForce true;
  boot.loader.grub.efiSupport = lib.mkForce true;
  boot.loader.grub.efiInstallAsRemovable = lib.mkForce true;
  boot.loader.grub.devices = lib.mkForce [ "/dev/vda" ];
  boot.loader.efi.canTouchEfiVariables = lib.mkForce false;

  boot.initrd.availableKernelModules = lib.mkAfter [
    "ahci"
    "dm_mod"
    "hid_generic"
    "nvme"
    "sd_mod"
    "sr_mod"
    "usb_storage"
    "usbhid"
    "xhci_pci"
  ];
}
