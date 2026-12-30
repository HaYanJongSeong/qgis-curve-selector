#!/usr/bin/env python3
# CurveSelector - based on Catmull-Digitize (C) 2026 Sébastien Poudroux / Kheper 3D - GPL v2 or later
"""
Build the CurveSelector plugin package:
dist/CurveSelector-<version>.zip, containing the plugin files under a
curveselector/ folder at the zip root (the format expected by QGIS).

    python make_release.py              # build the documentation (if Sphinx is available), then the zip
    python make_release.py --no-doc     # skip documentation build and build the zip
    python make_release.py --doc-only   # build the documentation only

The package sources live in <ROOT>/curveselector/.
"""
import configparser
import glob
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PACKAGE = "curveselector"
PLUGIN_DIR = os.path.join(ROOT, PACKAGE)
# Files and folders shipped in the zip (relative to the plugin package folder)
FILES = ["__init__.py", "curveselector.py", "curveselector_help_dialog.py",
         "curveselector_settings_dialog.py", "curveselector_settings_dialog_base.ui", "doc.py",
         "settings.py", "shortcut_utils.py", "spline.py", "metadata.txt", "LICENSE", "README.md",
         "CREDITS.md"]
FOLDERS = ["animations", "icons", "i18n", os.path.join("help", "source")]
SKIP_NAMES = {"__pycache__", ".buildinfo", ".doctrees", ".DS_Store"}
SKIP_EXT = {".pyc", ".pyo"}


def build_doc():
    """Build the French and English documentation in help/build/html (strict: warnings are errors)."""
    help_dir = os.path.join(PLUGIN_DIR, "help")
    build = os.path.join(help_dir, "build")
    shutil.rmtree(build, ignore_errors=True)
    for lang in ("fr", "en"):
        subprocess.run([sys.executable, "-m", "sphinx", "-b", "html", "-W", "--keep-going", "-q",
                        "-d", os.path.join(build, "doctrees", lang),
                        os.path.join(help_dir, "source", lang), os.path.join(build, "html", lang)], check=True)
        shutil.rmtree(os.path.join(build, "html", lang, "_static", "fonts"), ignore_errors=True)
        for font in glob.glob(os.path.join(build, "html", lang, "_static", "css", "fonts", "*")):
            if not font.endswith(".woff2"):
                os.remove(font)
    shutil.copy(os.path.join(help_dir, "source", "landing", "index.html"), os.path.join(build, "html", "index.html"))
    shutil.rmtree(os.path.join(build, "doctrees"), ignore_errors=True)
    print("Documentation built in help/build/html")


def metadata():
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(os.path.join(PLUGIN_DIR, "metadata.txt"), encoding="utf-8")
    return parser["general"]


def check(meta):
    errors = []
    for key in ("homepage", "tracker", "repository"):
        value = meta.get(key, "")
        if not value.startswith("https://") or "TODO" in value:
            errors.append("metadata.txt: '%s' must be a real public https link (now: %s)" % (key, value))
    for name in FILES:
        if not os.path.exists(os.path.join(PLUGIN_DIR, name)):
            errors.append("missing file: " + name)
    if not os.path.isdir(PLUGIN_DIR):
        errors.append("missing plugin folder: " + PACKAGE)
    return errors


def main():
    if "--no-doc" not in sys.argv:
        build_doc()
    if "--doc-only" in sys.argv:
        return 0
    meta = metadata()
    errors = check(meta)
    if errors:
        print("Release NOT built:\n  - " + "\n  - ".join(errors))
        return 1
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    target = os.path.join(ROOT, "dist", "CurveSelector-%s.zip" % meta["version"])
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in FILES:
            rel = os.path.join(PACKAGE, name)
            zf.write(os.path.join(PLUGIN_DIR, name), rel.replace(os.sep, "/"))
        for folder in FOLDERS:
            folder_path = os.path.join(PLUGIN_DIR, folder)
            if not os.path.isdir(folder_path):
                continue
            for base, dirs, files in os.walk(folder_path):
                dirs[:] = [d for d in dirs if d not in SKIP_NAMES and not d.startswith(".")]
                for f in files:
                    if f in SKIP_NAMES or f.startswith(".") or os.path.splitext(f)[1] in SKIP_EXT:
                        continue
                    path = os.path.join(base, f)
                    rel = os.path.relpath(path, PLUGIN_DIR).replace(os.sep, "/")
                    zf.write(path, PACKAGE + "/" + rel)
        # documentation build is optional (only if it was built)
        built_doc = os.path.join(PLUGIN_DIR, "help", "build", "html")
        if os.path.isdir(built_doc):
            for base, dirs, files in os.walk(built_doc):
                dirs[:] = [d for d in dirs if d not in SKIP_NAMES and not d.startswith(".")]
                for f in files:
                    if f in SKIP_NAMES or f.startswith(".") or os.path.splitext(f)[1] in SKIP_EXT:
                        continue
                    path = os.path.join(base, f)
                    rel = os.path.relpath(path, PLUGIN_DIR).replace(os.sep, "/")
                    zf.write(path, PACKAGE + "/" + rel)
    size = os.path.getsize(target) / 1e6
    print("Built %s (%.1f MB)" % (target, size))
    if size > 25:
        print("WARNING: the official repository refuses packages over 25 MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
