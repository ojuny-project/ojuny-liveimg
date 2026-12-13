{ lib }:
let
  unitFactors = {
    "" = 1;
    K = 1024;
    M = 1024 * 1024;
    G = 1024 * 1024 * 1024;
    T = 1024 * 1024 * 1024 * 1024;
    P = 1024 * 1024 * 1024 * 1024 * 1024;
  };

  parse =
    value:
    if builtins.isInt value then
      value
    else
      let
        match = builtins.match "([0-9]+)([KMGTP]?)" value;
      in
      if match == null then
        throw "ojuny-liveimg: invalid size '${value}'"
      else
        let
          number = builtins.fromJSON (builtins.elemAt match 0);
          rawUnit = builtins.elemAt match 1;
          unit = if rawUnit == null then "" else rawUnit;
        in
        number
        * (
          unitFactors.${unit} or (throw "ojuny-liveimg: invalid size unit in '${value}'")
        );

  gibCeil = bytes: (bytes + 1024 * 1024 * 1024 - 1) / (1024 * 1024 * 1024);

  formatGib = bytes: "${toString (gibCeil bytes)}G";
in
{
  inherit parse formatGib;

  espBytes = 4 * 1024 * 1024 * 1024;
  ef02Bytes = 1024 * 1024;

  imageSize =
    settings:
    formatGib (parse settings.rootSize + 4 * 1024 * 1024 * 1024 + 1024 * 1024);
}
