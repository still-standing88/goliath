"""Generate the same schema consumed by Goliath's signed updater."""
import argparse
import json
from pathlib import Path
from package_release import release_manifest
from core.updates import manifest_name, release_architecture, release_platform


def generate_manifest(folder, output, platform_override, version, arch_override=None):
    folder = Path(folder or "build/dist/release")
    target = platform_override or release_platform()
    arch = arch_override or release_architecture()
    destination = Path(output) if output else folder / manifest_name(arch, target)
    destination.write_text(json.dumps(release_manifest(folder, target, arch, version), indent=2)
                           + "\n", encoding="utf-8", newline="\n")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-f", "--folder")
    parser.add_argument("-o", "--output")
    parser.add_argument("-p", "--platform", choices=("windows", "macos", "linux"))
    parser.add_argument("-a", "--arch", choices=("x64", "arm64", "x86"))
    parser.add_argument("-v", "--version", required=True)
    args = parser.parse_args()
    print(generate_manifest(args.folder, args.output, args.platform, args.version, args.arch))
