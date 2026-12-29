"""Invoke entry points for signing and native packaging."""
import shutil
import subprocess
import sys
from pathlib import Path

from invoke import task
from invoke_config import ROOT_DIR, SRC_DIR, BIN_DIR, SCRIPTS_DIR
import build


def _script(name, *args):
    subprocess.run([sys.executable, str(SCRIPTS_DIR / name), *map(str, args)], cwd=ROOT_DIR, check=True)


@task
def keygen(c, destination="./keys"):
    _script("keygen.py", "-d", destination)


@task
def generate_public_key(c, key_path, destination="./src"):
    _script("public_key_generator.py", "-k", key_path, "-d", destination)


@task
def checksums(c, file_path, output_dir=None):
    _script("checksums.py", "-f", file_path, *(["-o", output_dir] if output_dir else []))


@task
def sign(c, binary, key, output):
    _script("sign.py", "-b", binary, "-k", key, "-o", output)


@task
def manifest(c, folder, version=build.APP_VERSION, platform=None, arch=None, output=None):
    args = ["-f", folder, "-v", version]
    for flag, value in (("-p", platform), ("-a", arch), ("-o", output)):
        if value:
            args.extend([flag, value])
    _script("manifest_gen.py", *args)


@task
def clean(c):
    """Remove generated build output and project bytecode caches."""
    for parent in (SRC_DIR, SCRIPTS_DIR, ROOT_DIR / "tests"):
        for path in parent.rglob("__pycache__"):
            resolved = path.resolve()
            if resolved.is_relative_to(ROOT_DIR.resolve()):
                shutil.rmtree(resolved)
    for name in ("build", ".nuitka"):
        path = (ROOT_DIR / name).resolve()
        if path.is_relative_to(ROOT_DIR.resolve()) and path.is_dir():
            shutil.rmtree(path)


@task
def package_windows(c, version=build.APP_VERSION, source_dir=None, output_dir=None):
    if sys.platform != "win32":
        raise ValueError("Build Windows installers on Windows.")
    from core.updates import release_architecture
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(ROOT_DIR / "installer/windows/build-msi.ps1"),
                    "-SourceDir", str(source_dir or BIN_DIR / "app.dist"),
                    "-OutputDir", str(output_dir or BIN_DIR / "installer"),
                    "-Version", version, "-Architecture", release_architecture(),
                    "-Python", sys.executable], check=True)


@task
def package_macos(c, version=build.APP_VERSION, app_name=build.APP_NAME, arch=None, output_dir=None):
    if sys.platform != "darwin" or app_name != build.APP_NAME:
        raise ValueError("Package the native Goliath app on macOS.")
    from core.updates import release_architecture
    from scripts.package_release import build_packages
    if arch and arch != release_architecture():
        raise ValueError("Package for the current host architecture.")
    build_packages(BIN_DIR / "app.app", output_dir or BIN_DIR / "release", version)
