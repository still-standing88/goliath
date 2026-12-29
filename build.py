import platform
import shutil
import subprocess
import sys
from pathlib import Path

from invoke.tasks import task

ROOT = Path(__file__).resolve().parent
SRC_ENTRY = ROOT / "src" / "app.py"
OUTPUT_DIR = ROOT / "build" / "dist"
ICON_PATH = ROOT / "assets" / "icon.ico"

sys.path.insert(0, str(ROOT / "src"))
from app_info import APP_NAME, APP_VERSION, APP_PUBLISHER, APP_COPYRIGHT, APP_DESCRIPTION, APP_BUNDLE_ID
from core.aria2.binary import find_aria2c, bundle_destination_for_build


def bundle_aria2_binary(directory):
    binary = find_aria2c()
    if binary is None or not binary.is_file():
        raise FileNotFoundError("Install the aria2 wheel, or aria2 with Homebrew on macOS, before building.")
    destination = bundle_destination_for_build(directory)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(binary, destination)
    destination.chmod(destination.stat().st_mode | 0o111)
    if platform.system() == "Darwin":
        subprocess.run(["dylibbundler", "-od", "-b", "-x", str(destination),
                        "-d", str(destination.parent / "lib"), "-p", "@executable_path/lib/"], check=True)
    subprocess.run([str(destination), "--version"], check=True, timeout=20)


@task
def compile_assets(c):
    """Keep the existing Invoke entry point for assets loaded at runtime."""
    subprocess.run([sys.executable, str(ROOT / "assets" / "generate_icon.py")], check=True)


@task
def compile(c, target_platform=None, app_name=APP_NAME, version=APP_VERSION, compiler=None, debug_build=False):
    """Build a native Nuitka standalone distribution for the current host."""
    host = platform.system().lower()
    requested = target_platform.lower() if target_platform else host
    if host not in {"windows", "darwin", "linux"} or requested not in {host, "macos" if host == "darwin" else host}:
        raise ValueError(f"Goliath must be built on the target OS (current host: {host}).")
    if version != APP_VERSION:
        raise ValueError("Set APP_VERSION in src/app_info.py before building this release.")
    if app_name != APP_NAME:
        raise ValueError("Use APP_NAME from src/app_info.py for a consistent package identity.")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if find_aria2c() is None:
        raise FileNotFoundError("aria2c is required to build a complete Goliath distribution.")
    compile_assets(c)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "translate_compile.py")], cwd=ROOT, check=True)

    name = f"{app_name}.exe" if host == "windows" else app_name
    mode = "app-dist" if host == "darwin" else "standalone"
    args = [
        sys.executable, "-m", "nuitka", f"--mode={mode}", "--lto=no",
        "--include-package=core", "--include-package=gui",
        f"--include-data-dir={ROOT / 'lang'}=lang",
        "--noinclude-data-files=lang/**/*.po", "--noinclude-data-files=lang/*.pot",
        f"--include-data-files={ROOT / 'LICENSE'}=LICENSE",
        f"--include-data-dir={ROOT / 'LICENSES'}=LICENSES",
        f"--include-data-files={ICON_PATH}=assets/icon.ico",
        f"--output-dir={OUTPUT_DIR}", f"--output-filename={name}",
        f"--company-name={APP_PUBLISHER}", f"--product-name={app_name}",
        f"--file-version={version}", f"--product-version={version}",
        f"--file-description={APP_DESCRIPTION}", f"--copyright={APP_COPYRIGHT}",
        f"--report={OUTPUT_DIR / 'compilation-report.xml'}", "--assume-yes-for-downloads",
    ]
    if host == "windows":
        args.extend(["--windows-console-mode=disable", f"--windows-icon-from-ico={ICON_PATH}"])
    elif host == "darwin":
        args.extend([f"--macos-app-name={app_name}",
                     f"--macos-signed-app-name={APP_BUNDLE_ID}", f"--macos-app-version={version}"])
    if compiler:
        args.append(f"--{compiler}")
    if debug_build:
        args.append("--debug")

    subprocess.run([*args, str(SRC_ENTRY)], cwd=ROOT, check=True)
    directory = OUTPUT_DIR / ("app.app/Contents/MacOS" if host == "darwin" else "app.dist")
    bundle_aria2_binary(directory)
    if host == "darwin":
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", "--timestamp=none",
                        str(OUTPUT_DIR / "app.app")], check=True)


if __name__ == "__main__":
    from invoke import Context
    compile(Context())
