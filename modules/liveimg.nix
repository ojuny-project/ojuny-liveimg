{ inputs, lib, config, pkgs, ... }:
let
  preload = pkgs.writeShellApplication {
    name = "ojuny-liveimg-preload";
    runtimeInputs = [
      pkgs.coreutils
      pkgs.findutils
      pkgs.nix
      pkgs.vmtouch
    ];
    text = ''
      search_dirs=(
        /run/current-system/sw/bin
      )

      for profile_dir in /etc/profiles/per-user/* /home/*/.nix-profile; do
        if [ -d "$profile_dir/bin" ]; then
          search_dirs+=("$profile_dir/bin")
        fi
      done

      commands=(
        mango
        mmsg
        dms
        dms-greeter
        quickshell
        qs
        ghostty
        firefox
        chromium
        brave
        dux-files
        dsearch
        btop
        sway
        swaybg
        swayidle
        swaylock
        wlogout
        wl-paste
        wl-copy
        cliphist
        grim
        slurp
        wf-recorder
        pamixer
        wpctl
        pactl
        playerctl
        brightnessctl
        nmcli
        bluetoothctl
        rfkill
        notify-send
        mako
        fuzzel
        rofi
        gsettings
        fc-list
        fc-cache
        xrdb
        qt6ct
        kvantummanager
        nwg-look
        matugen
        sh
        bash
        zsh
        ls
        cat
        cp
        mv
        rm
        mkdir
        rmdir
        touch
        chmod
        chown
        find
        grep
        sed
        awk
        rg
        fd
        fzf
        bat
        eza
        tree
        less
        ps
        top
        htop
        journalctl
        systemctl
        ip
        ss
        ping
        curl
        jq
        git
        nix
        nix-store
        tar
        gzip
        unzip
        zip
        rsync
        dd
        df
        du
        free
        mount
        umount
        xdg-open
        gio
        udisksctl
        devmon
      )

      roots="$(mktemp)"
      paths="$(mktemp)"
      trap 'rm -f "$roots" "$paths"' EXIT

      for command_name in "''${commands[@]}"; do
        for directory in "''${search_dirs[@]}"; do
          link="$directory/$command_name"
          if [ -e "$link" ] || [ -L "$link" ]; then
            target="$(realpath -e "$link" 2>/dev/null || true)"
            case "$target" in
              /nix/store/*/*)
                printf '/nix/store/%s\n' "$(printf '%s' "$target" | cut -d/ -f4)"
                ;;
            esac
          fi
        done
      done | sort -u > "$roots"

      while IFS= read -r root; do
        nix-store --query --requisites "$root" 2>/dev/null || true
      done < "$roots" | sort -u > "$paths"

      xargs -r -n 16 vmtouch -q -t -- < "$paths"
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
