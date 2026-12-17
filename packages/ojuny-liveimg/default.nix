{
  lib,
  python3,
  source,
  disko,
  coreutils,
  util-linux,
  gptfdisk,
  e2fsprogs,
  parted,
  systemd,
  nix,
  qemu,
  mkpasswd,
  git,
}:
python3.pkgs.buildPythonApplication {
  pname = "ojuny-liveimg";
  version = "0.1.0";
  pyproject = true;
  src = ./.;

  build-system = [ python3.pkgs.setuptools ];
  nativeCheckInputs = [ python3.pkgs.pytest ];

  checkPhase = ''
    PYTHONPATH=$PWD/src pytest -q
  '';

  makeWrapperArgs = [
    "--prefix"
    "PATH"
    ":"
    "${
      lib.makeBinPath [
        coreutils
        util-linux
        gptfdisk
        e2fsprogs
        parted
        disko
        systemd
        nix
        qemu
        mkpasswd
        git
      ]
    }"
    "--set"
    "OJUNY_LIVEIMG_SOURCE"
    "${source}"
  ];
}
