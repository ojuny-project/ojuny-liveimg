{
  description = "ojuny-liveimg - build bootable persistent USB images from ojuny templates";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";

    flake-parts = {
      url = "github:hercules-ci/flake-parts";
      inputs.nixpkgs-lib.follows = "nixpkgs";
    };

    ojuny-template = {
      url = "github:ojuny-project/ojuny-template";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    disko = {
      url = "github:nix-community/disko";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    impermanence = {
      url = "github:nix-community/impermanence";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    settings.url = "path:./settings";
  };

  outputs =
    inputs@{ self, flake-parts, ... }:
    flake-parts.lib.mkFlake { inherit inputs; } {
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];

      perSystem =
        { pkgs, system, ... }:
        let
          settings = import ./settings/default.nix // (inputs.settings.settings or { });

          image = import ./lib/mk-image.nix {
            inherit
              inputs
              self
              settings
              system
              ;
            lib = inputs.nixpkgs.lib;
          };

          liveimg = pkgs.callPackage ./packages/ojuny-liveimg {
            source = self;
            disko = inputs.disko.packages.${system}.disko;
          };

          app =
            name: text:
            {
              type = "app";
              meta.description = "ojuny-liveimg";
              program = "${
                pkgs.writeShellApplication {
                  inherit name text;
                }
              }/bin/${name}";
            };
        in
        {
          packages = {
            inherit liveimg;
            image = image.config.system.build.diskoImagesScript;
            prepare-repo = inputs.ojuny-template.packages.${system}.prepare-repo;
            template-source = pkgs.runCommand "ojuny-template-source" { } ''
              cp -r ${inputs.ojuny-template} $out
            '';
          };

          apps = {
            default = app "ojuny-liveimg" "exec ${liveimg}/bin/ojuny-liveimg \"$@\"";
            build = app "ojuny-liveimg-build" "exec ${liveimg}/bin/ojuny-liveimg build \"$@\"";
            install = app "ojuny-liveimg-install" "exec ${liveimg}/bin/ojuny-liveimg install \"$@\"";
            update = app "ojuny-liveimg-update" "exec ${liveimg}/bin/ojuny-liveimg update \"$@\"";
            prepare-repo = inputs.ojuny-template.apps.${system}.prepare-repo;
          };

          checks = {
            inherit liveimg;

            image-eval = pkgs.runCommand "check-image-eval-${system}" { } (
              builtins.seq image.config.system.build.toplevel.drvPath "echo ok > $out"
            );

            platform-support =
              if !(inputs.ojuny-template ? modules.nixos.liveimg-base) then
                throw "ojuny-liveimg: the template does not provide flake.modules.nixos.liveimg-base. See docs/template-contract.md."
              else
                let
                  attempt = builtins.tryEval (image.config.system.build.toplevel.drvPath);
                in
                if attempt.success then
                  pkgs.runCommand "check-platform-${system}" { } ''
                    echo ${system} > $out
                  ''
                else
                  throw "ojuny-liveimg: the template or one of its packages does not support ${system}.";
          };

          formatter = pkgs.nixfmt;
        };
    };
}
