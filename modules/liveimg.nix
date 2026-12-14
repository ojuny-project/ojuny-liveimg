{ inputs, lib, config, pkgs, ... }:
{
  imports = [
    inputs.impermanence.nixosModules.impermanence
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

  system.activationScripts.ojuny-liveimg-home = {
    deps = [ "users" ];
    text = lib.concatStrings (
      lib.mapAttrsToList (
        name: user:
        let
          group = if user.group == null then "users" else user.group;
          home = lib.escapeShellArg user.home;
        in
        lib.optionalString (
          user.isNormalUser && user.home != null && lib.hasPrefix "/home/" user.home
        ) ''
          ${pkgs.coreutils}/bin/install -d -m 0700 -o ${name} -g ${group} ${home}
          ${pkgs.coreutils}/bin/chown ${name}:${group} ${home}
          ${pkgs.coreutils}/bin/chmod 0700 ${home}
          ${pkgs.coreutils}/bin/install -d -m 0700 -o ${name} -g ${group} ${home}/.config/ojuny-welcome
          ${pkgs.coreutils}/bin/printf '%s\n' '{"setup_completed":true,"completed_at":"0"}' > ${home}/.config/ojuny-welcome/config.json
          ${pkgs.coreutils}/bin/chown ${name}:${group} ${home}/.config/ojuny-welcome/config.json
          ${pkgs.coreutils}/bin/chmod 0600 ${home}/.config/ojuny-welcome/config.json
        ''
      ) config.users.users
    );
  };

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
    greetd.after = lib.mkAfter (
      lib.mapAttrsToList (name: _: "home-manager-${name}.service") config.home-manager.users
    );
  };
}
