# Goliath

Goliath is an accessible, cross-platform download manager powered by aria2.
Manage downloads through a native desktop interface on Windows, macOS, and Linux.

- HTTP/FTP downloads, BitTorrent, magnets, and Metalink support.
- Download queues, speed limits, and detailed transfer information.
- Customizable keyboard shortcuts and system tray controls.
- Signed updates and multilingual interface settings.

## Building

Use Python 3.12 on the target operating system with a C/C++ compiler (MSVC on
Windows, Xcode Command Line Tools on macOS, or GCC on Linux).
On macOS, install the bundled daemon tools with `brew install aria2 dylibbundler`.
On Ubuntu 24.04, install `build-essential patchelf libgtk-3-dev libwebkit2gtk-4.1-dev`.

```sh
python -m venv .venv
# Windows: .venv/Scripts/activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m invoke compile
```

On Ubuntu 24.04, add
`--find-links https://extras.wxpython.org/wxPython4/extras/linux/gtk3/ubuntu-24.04/ --only-binary=wxPython`
to the pip command. Native build output is in `build/dist/`.
