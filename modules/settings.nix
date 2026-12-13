{
  pkgs,
  self,
  liveimgSettings,
  ...
}:
let
  liveimg = self.packages.${pkgs.stdenv.hostPlatform.system}.liveimg;
in
{
  system.nixos.distroName = "Ojuny";

  nix.settings.experimental-features = [
    "nix-command"
    "flakes"
  ];

  environment.etc."ojuny/liveimg".text = ''
    total=${liveimgSettings.size}
    root=${liveimgSettings.rootSize}
    home=${liveimgSettings.homeSize}
  '';

  security.polkit.enable = true;

  environment.etc."polkit-1/actions/org.ojuny.liveimg.policy".text = ''
    <?xml version="1.0" encoding="UTF-8"?>
    <!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN" "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
    <policyconfig>
      <action id="org.ojuny.liveimg.tui">
        <description>Create or update an Ojuny live USB</description>
        <message>Authentication is required to write to a USB device</message>
        <defaults>
          <allow_any>auth_admin</allow_any>
          <allow_inactive>auth_admin</allow_inactive>
          <allow_active>auth_admin_keep</allow_active>
        </defaults>
        <annotate key="org.freedesktop.policykit.exec.path">${liveimg}/bin/ojuny-liveimg-tui</annotate>
      </action>
    </policyconfig>
  '';

  environment.systemPackages = [
    liveimg
    (pkgs.makeDesktopItem {
      name = "ojuny-liveimg";
      desktopName = "Ojuny Live USB";
      comment = "Create or update an Ojuny live USB";
      exec = "pkexec ojuny-liveimg-tui";
      icon = "drive-removable-media-usb";
      terminal = true;
      categories = [ "System" ];
    })
  ];
}
