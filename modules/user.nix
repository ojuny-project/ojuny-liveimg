{ lib, liveimgSettings, ... }:
let
  user = liveimgSettings.user or null;
in
lib.mkIf (user != null) {
  users.users.${user.name} = {
    isNormalUser = true;
    description = user.name;
    extraGroups = [ "wheel" "networkmanager" ];
    hashedPassword = user.hashedPassword;
  };

  services.displayManager.autoLogin.user = lib.mkForce user.name;
}
