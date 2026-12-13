import subprocess


class Runner:
    def __init__(self, dry_run=False):
        self.dry_run = dry_run

    def run(self, argv, capture=False, cwd=None, check=True):
        printable = " ".join(str(part) for part in argv)
        if self.dry_run:
            print(f"+ {printable}")
            return ""
        result = subprocess.run(
            argv,
            cwd=cwd,
            text=True,
            capture_output=capture,
            check=check,
        )
        if capture:
            return result.stdout.strip()
        return ""
