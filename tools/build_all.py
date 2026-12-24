"""Run every step. Options after the command are passed to build_platform.py, for example --no-fm or --utc-offset 1."""
import subprocess
import sys

import paths

KNOWN_GOOD = {  # what ran on the real unit on 2026-12-24 (all options at their defaults)
    paths.PLATFORM / "PS140PLT.PRG": "2b2896bd28dc0b2552db55d1aeb709b9ac561d4e9a462e0d07c1c3e07060f4a5",
    paths.PLATFORM / "PS140PLT.VER": "fe1d9e01ba245419cd38ccbea4e278321006023a9494deda5ca44b39bcd1e205",
    paths.ARTWORK: "2bff3aef32d98c1fdea2db7f59632424a068b138e66c1f74f9c153fc17a2051b",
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
