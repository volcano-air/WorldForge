"""Optional launcher for Blender-based artwork. Uses only standard Python."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = "blender.exe" if os.name == "nt" else "blender"
CACHE = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".config"))) / "WorldForge" / "blender-path.txt"


def executable(value):
    if not value:
        return None
    path = Path(os.path.expandvars(str(value).strip().strip('"'))).expanduser()
    if path.is_dir():
        path = path / EXE
    return path.resolve() if path.is_file() and path.name.casefold() == EXE.casefold() else None


def windows_registry():
    import winreg
    views = (winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
             winreg.KEY_READ | winreg.KEY_WOW64_32KEY)
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\blender.exe", 0, view) as key:
                    yield winreg.QueryValueEx(key, None)[0]
            except OSError:
                pass
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0, view) as key:
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        try:
                            with winreg.OpenKey(key, winreg.EnumKey(key, i)) as app:
                                if not str(winreg.QueryValueEx(app, "DisplayName")[0]).lower().startswith("blender"):
                                    continue
                                try:
                                    yield winreg.QueryValueEx(app, "InstallLocation")[0]
                                except OSError:
                                    pass
                                try:
                                    icon = str(winreg.QueryValueEx(app, "DisplayIcon")[0])
                                    match = re.search(r'^\s*"?(.+?blender\.exe)', icon, re.IGNORECASE)
                                    if match:
                                        yield match.group(1)
                                except OSError:
                                    pass
                        except OSError:
                            pass
            except OSError:
                pass
    # A previously registered .blend association can reveal portable installs.
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ".blend") as key:
            kind = winreg.QueryValueEx(key, None)[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, kind + r"\shell\open\command") as key:
            command = str(winreg.QueryValueEx(key, None)[0])
        match = re.search(r'^\s*"?(.+?blender\.exe)', command, re.IGNORECASE)
        if match:
            yield match.group(1)
    except OSError:
        pass


def version_key(path):
    return tuple(int(i) for i in re.findall(r"\d+", str(path.parent.name)))


def discover_blender():
    candidates = [os.environ.get("BLENDER_EXE")]
    try:
        candidates.append(CACHE.read_text(encoding="utf-8").strip())
    except OSError:
        pass
    candidates.append(shutil.which(EXE))
    for value in candidates:
        found = executable(value)
        if found:
            return found
    if os.name == "nt":
        for value in windows_registry():
            found = executable(value)
            if found:
                return found
        folders = []
        for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            value = os.environ.get(key)
            if not value:
                continue
            base = Path(value)
            folders += [base / "Blender Foundation", base / "Programs" / "Blender Foundation",
                        base / "Programs", base]
        possible = set()
        for folder in folders:
            possible.update(folder.glob("Blender*/blender.exe"))
            possible.update(folder.glob("Blender*/Blender*/blender.exe"))
        for value in sorted(possible, key=lambda p: (version_key(p), str(p)), reverse=True):
            found = executable(value)
            if found:
                return found
    elif sys.platform == "darwin":
        for value in (Path("/Applications/Blender.app/Contents/MacOS/Blender"),
                      Path.home() / "Applications/Blender.app/Contents/MacOS/Blender"):
            if value.is_file():
                return value
    return None


def select_blender():
    # Only needed on the first run of an unregistered portable installation.
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        tk = None
    value = None
    if tk is not None:
        try:
            window = tk.Tk()
            try:
                window.withdraw()
                value = filedialog.askopenfilename(
                    title="请选择 Blender 程序", filetypes=[("Blender", EXE), ("所有文件", "*")]
                )
            finally:
                window.destroy()
        except (tk.TclError, RuntimeError, OSError):
            value = None
    if value is None:
        value = input("未自动检测到 Blender，请输入 Blender 程序路径：").strip()
    found = executable(value)
    if found is None:
        raise SystemExit("未选择有效的 Blender 程序。请先安装 Blender 或重新运行。")
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(str(found), encoding="utf-8")
    except OSError:
        pass
    return found


def choose(items, title, default=1):
    print("\n" + title)
    for i, item in enumerate(items, 1):
        print(f"  {i}. {item}")
    while True:
        value = input(f"输入编号（回车默认 {default}，q 退出）：").strip()
        if value.lower() == "q":
            raise SystemExit(0)
        if not value:
            return default - 1
        if value.isdigit() and 1 <= int(value) <= len(items):
            return int(value) - 1


def interactive_selection():
    scripts = sorted(ROOT.glob("models/**/build.py"))
    if not scripts:
        raise SystemExit("暂未找到 models 目录下的 Blender build.py。")
    script = scripts[choose([str(p.parent.relative_to(ROOT)) for p in scripts], "选择作品")]
    source = script.read_text(encoding="utf-8")
    options = []
    if "--build-only" in source:
        options.append(("仅生成 Blender 工程", ["--build-only"]))
    if "--preview" in source:
        options.append(("生成并渲染预览图", ["--preview"]))
    # With these Blender builds no flags means a full render. Running the
    # Python wrapper directly has different defaults (both .blend files).
    default_label = "生成并渲染高分辨率图片" if "--preview" in source else "按作品默认方式运行"
    options.append((default_label, []))
    args = options[choose([label for label, _ in options], "选择生成方式")][1]
    if "--restored" in source:
        args = args + (["--restored"] if choose(["默认版本", "复原版本"], "选择版本") else [])
    return script, args


def launch(script, argument_sets, blender=None):
    script = Path(script).resolve()
    if not script.is_file() or script.suffix != ".py":
        raise SystemExit(f"找不到 Python 脚本：{script}")
    blender = blender or discover_blender() or select_blender()
    print(f"Blender: {blender}", flush=True)
    for script_args in argument_sets:
        print(f"运行：{script} {' '.join(script_args)}", flush=True)
        # No shell: paths containing spaces or non-ASCII characters remain intact.
        command = [
            str(blender), "-b", "--factory-startup", "--python-exit-code", "1",
            "-P", str(script), "--", *script_args,
        ]
        env = os.environ.copy()
        if not env.get("OPTIX_CACHE_PATH"):
            optix_cache = ROOT / "output" / "_cache" / "optix"
            try:
                optix_cache.mkdir(parents=True, exist_ok=True)
                env["OPTIX_CACHE_PATH"] = str(optix_cache)
            except OSError:
                pass
        result = subprocess.run(command, cwd=script.parent, env=env, check=False)
        if result.returncode:
            return result.returncode
    if script.parent.is_relative_to(ROOT):
        output = ROOT / "output" / script.parent.relative_to(ROOT)
        print(f"运行完成：{output}", flush=True)
    else:
        print("运行完成，请查看作品说明中的输出位置。", flush=True)
    return 0


def launch_artwork(script, args, defaults=None):
    """Direct builds produce both exhibit variants unless given explicit options."""
    if defaults is None:
        defaults = [["--build-only"], ["--build-only", "--restored"]]
    args = list(args)
    if args[:1] == ["--"]:
        args = args[1:]
    return launch(script, [args] if args else defaults)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", nargs="?", help="Blender Python script; omit for the interactive menu")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="arguments for the selected script")
    ns = parser.parse_args()
    if ns.script:
        script = Path(ns.script)
        script = (ROOT / script).resolve() if not script.is_absolute() else script.resolve()
        script_args = ns.args[1:] if ns.args[:1] == ["--"] else ns.args
    else:
        script, script_args = interactive_selection()
    return launch(script, [script_args])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
