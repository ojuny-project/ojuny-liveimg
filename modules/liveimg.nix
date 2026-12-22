{ inputs, lib, config, pkgs, ... }:
let
  preload = pkgs.writeShellApplication {
    name = "ojuny-liveimg-preload";
    runtimeInputs = [
      pkgs.coreutils
      pkgs.findutils
    ];
    text = ''
      preload_tree() {
        local path="$1"
        if [ -e "$path" ]; then
          find -L "$path" -type f -print0 2>/dev/null | xargs -0 -r cat > /dev/null
        fi
      }

      preload_tree /run/current-system/sw/bin
      preload_tree /run/current-system/sw/sbin
      preload_tree /run/current-system/sw/lib
      preload_tree /run/current-system/sw/libexec

      for profile in /etc/profiles/per-user/* /home/*/.nix-profile; do
        preload_tree "$profile/bin"
        preload_tree "$profile/lib"
        preload_tree "$profile/libexec"
      done
    '';
  };

  diagnostics = pkgs.writeShellApplication {
    name = "ojuny-liveimg-diagnostics";
    runtimeInputs = [
      pkgs.coreutils
      pkgs.procps
      pkgs.systemd
      pkgs.util-linux
    ];
    text = ''
      output="''${1:-/home/.ojuny-liveimg-logs/diagnostics.txt}"
      directory="$(dirname "$output")"
      temporary="$directory/.diagnostics.tmp"
      mkdir -p "$directory"
      {
        echo "time=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        echo "kernel=$(uname -a)"
        echo "cmdline=$(cat /proc/cmdline)"
        echo
        echo "== failed units =="
        systemctl --failed --no-pager --no-legend 2>&1 || true
        echo
        echo "== jobs =="
        systemctl list-jobs --no-pager --no-legend 2>&1 || true
        echo
        echo "== home-manager =="
        systemctl list-units 'home-manager-*.service' --all --no-pager --no-legend 2>&1 || true
        echo
        echo "== mounts =="
        findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS 2>&1 || true
        echo
        echo "== block devices =="
        lsblk -o NAME,PATH,SIZE,TYPE,TRAN,MOUNTPOINTS,FSTYPE,LABEL,PARTLABEL 2>&1 || true
        echo
        echo "== memory =="
        free -h 2>&1 || true
        echo
        echo "== processes =="
        ps -eo pid,ppid,user,stat,comm,args --sort=pid 2>&1 || true
      } > "$temporary"
      mv -f "$temporary" "$output"
    '';
  };
in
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
    options = [ "noatime" ];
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

  environment.systemPackages = [ diagnostics ];

  system.activationScripts.ojuny-liveimg-nix-db = {
    deps = [ "users" ];
    text = ''
      if [ ! -e /nix/var/nix/db/db.sqlite ]; then
        ${pkgs.coreutils}/bin/mkdir -p /nix/var/nix
        ${pkgs.coreutils}/bin/cp -a /nix/.ro-store/nix/var/nix/db /nix/var/nix/
        ${pkgs.coreutils}/bin/cp -a /nix/.ro-store/nix/var/nix/profiles /nix/var/nix/
        ${pkgs.coreutils}/bin/cp -a /nix/.ro-store/nix/var/nix/gcroots /nix/var/nix/
      fi
    '';
  };

  system.activationScripts.ojuny-liveimg-home = {
    deps = [ "users" ];
    text = ''
      ${pkgs.coreutils}/bin/install -d -m 0755 /home/.ojuny-liveimg-logs
      if [ -f /home/.ojuny-liveimg-logs/boot.log ]; then
        ${pkgs.coreutils}/bin/mv -f /home/.ojuny-liveimg-logs/boot.log /home/.ojuny-liveimg-logs/boot.previous.log
      fi
      : > /home/.ojuny-liveimg-logs/boot.log
      ${pkgs.coreutils}/bin/chmod 0644 /home/.ojuny-liveimg-logs/boot.log
    '' + lib.concatStrings (
      lib.mapAttrsToList (
        name: user:
        let
          group = if user.group == null then "users" else user.group;
          home = lib.escapeShellArg user.home;
        in
        lib.optionalString (
          user.isNormalUser && user.home != null && lib.hasPrefix "/home/" user.home
        ) ''
          ${pkgs.coreutils}/bin/install -d -m 0700 -o ${name} -g ${group} ${home}/.config
          ${pkgs.coreutils}/bin/chown ${name}:${group} ${home}/.config
          ${pkgs.coreutils}/bin/chmod 0700 ${home}/.config
          ${pkgs.coreutils}/bin/install -d -m 0700 -o ${name} -g ${group} ${home}/.config/ojuny-welcome
          ${pkgs.coreutils}/bin/printf '%s\n' '{"setup_completed":true,"completed_at":"0"}' > ${home}/.config/ojuny-welcome/config.json
          ${pkgs.coreutils}/bin/chown -R ${name}:${group} ${home}/.config/ojuny-welcome
          ${pkgs.coreutils}/bin/chmod 0600 ${home}/.config/ojuny-welcome/config.json
        ''
      ) config.users.users
    );
  };

  systemd.services = {
    ojuny-liveimg-preload = {
      description = "Warm installed applications into memory";
      wantedBy = [ "multi-user.target" ];
      after = [
        "local-fs.target"
        "systemd-user-sessions.service"
      ];
      before = [ "greetd.service" ];
      serviceConfig = {
        Type = "oneshot";
        ExecStart = "${preload}/bin/ojuny-liveimg-preload";
        Nice = 10;
      };
    };

    ojuny-liveimg-boot-log = {
      description = "Save the current boot log on persistent storage";
      wantedBy = [ "sysinit.target" ];
      unitConfig = {
        DefaultDependencies = false;
        After = [
          "systemd-journald.socket"
          "systemd-journald.service"
        ];
        Requires = [ "systemd-journald.socket" ];
        Before = [
          "sysinit.target"
          "shutdown.target"
        ];
        Conflicts = [ "shutdown.target" ];
      };
      serviceConfig = {
        Type = "simple";
        ExecStart = "${pkgs.systemd}/bin/journalctl --boot --follow --output=short-iso --no-pager --lines=all";
        StandardOutput = "append:/home/.ojuny-liveimg-logs/boot.log";
        StandardError = "inherit";
        Restart = "always";
        RestartSec = "2";
      };
    };

    ojuny-liveimg-diagnostics = {
      description = "Record live image boot diagnostics on persistent storage";
      wantedBy = [ "sysinit.target" ];
      unitConfig = {
        DefaultDependencies = false;
        After = [ "systemd-journald.socket" ];
        Before = [
          "sysinit.target"
          "shutdown.target"
        ];
        Conflicts = [ "shutdown.target" ];
      };
      serviceConfig = {
        Type = "simple";
        ExecStart = "${pkgs.writeShellScript "ojuny-liveimg-diagnostics-watch" ''
          while true; do
            ${diagnostics}/bin/ojuny-liveimg-diagnostics /home/.ojuny-liveimg-logs/diagnostics.txt || true
            ${pkgs.coreutils}/bin/sleep 10
          done
        ''}";
        Restart = "always";
        RestartSec = "5";
        Nice = 19;
      };
    };
  };
}
