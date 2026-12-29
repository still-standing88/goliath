from invoke.tasks import task
from invoke.collection import Collection
from invoke_config import *

import os
import sys
import shutil
import platform as _platform
import dist
import build


@task
def install_req(c):
    print("Installing all dependencies...")
    c.run("pip install -r requirements.txt", pty=False, in_stream=False)


@task
def dev_install(c):
    install_req(c)
    build.compile_assets(c)
    print("\nDevelopment environment ready!")


@task
def clear_cache(c):
    for folder in (SRC_DIR, SCRIPTS_DIR, ROOT_DIR / "tests"):
        for cache in folder.rglob("__pycache__"):
            resolved = cache.resolve()
            if resolved.is_relative_to(ROOT_DIR.resolve()):
                shutil.rmtree(resolved)


@task
def run_app(c):
    if sys.platform == "win32":
        c.run(r'python src\app.py', pty=False, in_stream=False)
    else:
        c.run('python src/app.py', pty=False, in_stream=False)


def _detect_plat(override):
    return override.lower() if override else _platform.system().lower()


def _app_dist_dir(plat):
    if plat in {"darwin", "macos"}:
        return BIN_DIR / "app.app"
    return BIN_DIR / "app.dist"


def _run_python_script(c, script_name, *args):
    script = SCRIPTS_DIR / script_name
    cmd = " ".join([f'"{sys.executable}"', f'"{script}"', *[f'"{arg}"' for arg in args]])
    c.run(cmd, pty=False, in_stream=False)


@task
def translate_gen(c):
    print("Generating translation template...")
    _run_python_script(c, "translate_gen.py")


@task
def translate_compile(c):
    print("Compiling translation catalogs...")
    _run_python_script(c, "translate_compile.py")


@task
def translate_creat(c, language):
    print(f"Creating translation catalog for {language}...")
    _run_python_script(c, "translate_creat.py", language)


@task
def compile(c, target_platform=None, app_name=build.APP_NAME, version=build.APP_VERSION, compiler=None, debug_build=False):
    plat = _detect_plat(target_platform)

    public_key_py = SRC_DIR / "public_key.py"
    if not public_key_py.exists():
        dist.generate_public_key(c, key_path=str(ROOT_DIR / "public_key.pem"), destination=str(SRC_DIR))

    build.compile(c, target_platform=target_platform, app_name=app_name, version=version, compiler=compiler, debug_build=debug_build)

    app_dist_dir = _app_dist_dir(plat)
    if not app_dist_dir.exists():
        raise FileNotFoundError(f"App distribution not found: {app_dist_dir}")

@task
def release(c, version=build.APP_VERSION, target_platform=None, app_name=build.APP_NAME, key=None):
    """Package and sign a compiled native release."""
    from scripts.package_release import package_release

    plat = _detect_plat(target_platform)
    if plat != _detect_plat(None) or app_name != build.APP_NAME:
        raise ValueError("Package the native Goliath build on this host.")
    private_key = key or os.environ.get("GOLIATH_RELEASE_KEY")
    if not private_key:
        raise ValueError("Pass --key or set GOLIATH_RELEASE_KEY for the release signing key.")
    package_release(_app_dist_dir(plat), BIN_DIR / "release", private_key, version)


@task
def bundle(c, target_platform=None, app_name=build.APP_NAME, version=build.APP_VERSION):
    plat = _detect_plat(target_platform)
    app_dist_dir = _app_dist_dir(plat)

    archive_name = BIN_DIR / f"{app_name}-{version}-{plat}"
    shutil.make_archive(str(archive_name), "zip", root_dir=str(app_dist_dir), base_dir=".")
    print(f"Packed {app_dist_dir.name} -> {archive_name}.zip")


namespace = Collection(build, dist)
namespace.add_task(install_req)
namespace.add_task(dev_install)
namespace.add_task(clear_cache)
namespace.add_task(run_app)
namespace.add_task(translate_gen)
namespace.add_task(translate_compile)
namespace.add_task(translate_creat)
namespace.add_task(compile)
namespace.add_task(bundle)
namespace.add_task(release)
