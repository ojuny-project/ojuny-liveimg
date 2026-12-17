{ inputs, lib, config, options, ... }:
{
  imports = [
    inputs.impermanence.nixosModules.impermanence
    (lib.mkIf (
      options.services ? ojuny-welcome && options.services.ojuny-welcome ? completed
    ) {
      services.ojuny-welcome.completed = true;
    })
  ];

  fileSystems."/" = lib.mkForce {
    device = "tmpfs";
    fsType = "tmpfs";
    options = [
      "mode=755"
      "size=4G"
    ];
  };

  fileSystems."/home" = lib.mkForce {
    device = "/dev/disk/by-label/ojuny-home";
    fsType = "ext4";
    neededForBoot = true;
  };

  fileSystems."/nix/.ro-store" = lib.mkForce {
    device = "/dev/disk/by-label/ojuny-os";
    fsType = "ext4";
    options = [ "ro" ];
    neededForBoot = true;
  };

  fileSystems."/nix/.rw-store" = lib.mkForce {
    device = "tmpfs";
    fsType = "tmpfs";
    neededForBoot = true;
    options = [ "mode=0755" ];
  };

  fileSystems."/nix/store" = lib.mkForce {
    overlay = {
      lowerdir = [ "/nix/.ro-store/nix/store" ];
      upperdir = "/nix/.rw-store/store";
      workdir = "/nix/.rw-store/work";
    };
    neededForBoot = true;
    depends = [
      "/nix/.ro-store"
      "/nix/.rw-store"
    ];
  };

  boot.zswap.enable = lib.mkForce false;

  environment.persistence."/home/.ojuny-persist" = {
    hideMounts = true;
    directories = [
      "/var/lib/nixos"
    ];
  };

  # /home is mounted from initrd, so the host has no home.mount unit for the
  # home-manager service's RequiresMountsFor to depend on.
  systemd.services = lib.optionalAttrs (config ? home-manager.users) (
    lib.mapAttrs' (
      name: _:
      lib.nameValuePair "home-manager-${name}" {
        unitConfig.RequiresMountsFor = lib.mkForce "";
      }
    ) config.home-manager.users
  ) // lib.optionalAttrs (
    config ? home-manager.users && config ? services.greetd.enable && config.services.greetd.enable
  ) {
    # Wait for the home-manager activation before showing the greeter.
    greetd.after = lib.mkAfter (
      lib.mapAttrsToList (name: _: "home-manager-${name}.service") config.home-manager.users
    );
  };
}
