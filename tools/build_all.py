"""Run every step. Options after the command are passed to build_platform.py, for example --no-fm or --utc-offset 1."""
import subprocess
import sys

import paths

KNOWN_GOOD = {  # what ran on the real unit on 2026-12-24 (all options at their defaults)
    paths.PLATFORM / "PS140PLT.PRG": "413b866f4a1d9a61ff31b4531af58730bc7de16c2e7f581c6720f24ed6f17569",
    paths.PLATFORM / "PS140PLT.VER": "cf8da5c4ce5e67fdbf9f5a9e9dbda987e17b1e64ed5c2cbac9287948cc3e6563",
    paths.ARTWORK: "00d478d4efd23bd3ddaa4e22a201e80691eda754db7ff4ccba11e4ad2f1aaf9c",
}


def start(name, *options):
    print("==", name, *options, flush=True)
    return subprocess.Popen([sys.executable, "-B", str(paths.ROOT / "tools" / name), *options])


def run(name, *options):
    if start(name, *options).wait():
        sys.exit(f"{name} failed")


def main():
    paths.check_factory()
    paths.BUILD.mkdir(parents=True, exist_ok=True)
    artwork = start("build_artwork.py")  # independent of the rest and the slowest step
    for name in ("extract.py", "build_translation.py", "build_layout.py"):
        run(name)
    run("build_platform.py", *sys.argv[1:])
    if artwork.wait():
        sys.exit("build_artwork.py failed")
    run("verify_artwork.py")
    run("build_card.py")
    print("\nCompared with the build that was flashed:")
    for path, wanted in KNOWN_GOOD.items():
        print(f"  {path.name:14} {'identical' if paths.sha256(path) == wanted else 'DIFFERENT (expected if you changed anything)'}")


if __name__ == "__main__":
    main()
