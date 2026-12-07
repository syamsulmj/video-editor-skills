"""Describe this computer and pick a machine profile (full or lite)."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from .paths import cache_dir, config_dir

CHOICES = ("auto", "full", "lite")
VPS_WORDS = ("kvm", "qemu", "vmware", "virtualbox", "xen", "amazon", "google", "digitalocean", "hetzner",
             "vultr", "linode", "ovh", "contabo", "oracle", "microsoft corporation", "droplet")


def path() -> Path:
    return config_dir() / "machine.json"


def _ram_gb() -> float:
    try:
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + \
                           [(name, ctypes.c_ulonglong) for name in "total avail pt pa vt va ext".split()]
            status = Status()
            status.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.total / 2**30
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True)) / 2**30
        total = 0.0
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                total = int(line.split()[1]) / 2**20
        for limit in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
            try:
                value = int(Path(limit).read_text().strip())
                if 0 < value < total * 2**30:
                    total = value / 2**30
            except (OSError, ValueError):
                pass
        return total
    except Exception:
        return 0.0


def _has_root() -> bool:
    if os.name == "nt":
        return False
    if os.geteuid() == 0:
        return True
    if not shutil.which("sudo"):
        return False
    try:
        return subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _gpu() -> bool:
    if shutil.which("nvidia-smi") or Path("/proc/driver/nvidia").exists():
        return True
    return platform.system() == "Darwin" and platform.machine() == "arm64"


def _vps() -> bool:
    if os.path.exists("/.dockerenv"):
        return True
    for name in ("sys_vendor", "product_name", "board_vendor"):
        try:
            text = Path("/sys/class/dmi/id", name).read_text().lower()
        except OSError:
            continue
        if any(word in text for word in VPS_WORDS):
            return True
    return False


def detect(check_root: bool = True) -> dict:
    """Cheap facts about this computer."""
    system = platform.system()
    arch = platform.machine().lower()
    display = system != "Linux" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    apple = system == "Darwin" and arch in ("arm64", "aarch64")
    try:
        disk = shutil.disk_usage(cache_dir() if cache_dir().exists() else Path.home()).free / 2**30
    except OSError:
        disk = 0.0
    return {"os": {"Darwin": "mac", "Windows": "windows"}.get(system, system.lower()), "arch": arch,
            "cores": os.cpu_count() or 1, "ram_gb": round(_ram_gb(), 1), "apple_silicon": apple,
            "gpu": _gpu(), "free_disk_gb": round(disk, 1), "root": _has_root() if check_root else False, "display": display,
            "vps": _vps(), "server": system == "Linux" and (not display or _vps())}


def decide(facts: dict, override: str = "auto") -> dict:
    """Pick the profile and its limits. Pure function of the facts, so it is easy to test."""
    ram, reasons = facts["ram_gb"], []
    if ram >= 12 or (facts.get("apple_silicon") and ram >= 8):
        name = "full"
        reasons.append(f"{ram:g} GB of memory is enough for everything.")
        if facts.get("server") and not facts.get("gpu") and not facts.get("apple_silicon"):
            name = "lite"
            reasons = ["This looks like a server with no graphics chip, so heavy steps stay off."]
    else:
        name = "lite"
        reasons.append(f"{ram:g} GB of memory is on the small side, so heavy steps stay off.")
    if override in ("full", "lite"):
        if override != name:
            reasons.append(f"You chose {override}, which overrides the automatic pick ({name}).")
        name = override
    lite = name == "lite"
    chunk = 90 if ram < 4 else 150 if ram < 8 else 240 if ram < 12 else 450
    cores = max(1, facts.get("cores", 1))
    plan = {
        "profile": name,
        "reasons": reasons,
        "chunk_frames": chunk if lite else 600,
        "whisper_threads": max(1, min(cores // 2, 4)) if lite else max(1, min(cores, 8)),
        "ai_voice": not lite,
        "motion_render": "offered" if lite else "installed",
        "no_root": not facts.get("root", False),
    }
    if lite:
        plan["ai_voice_note"] = ("AI voice is off on this computer. Record your voice on your phone, "
                                 "or run the voice step on a laptop.")
    return plan


def current(override: str = "auto", check_root: bool = True) -> dict:
    facts = detect(check_root)
    return {"facts": facts, **decide(facts, override)}


def settings() -> dict:
    """The saved pick, or a fresh one when nothing is saved yet. Never raises."""
    from . import profile
    override = profile.load()[0].get("machine", "auto")
    try:
        saved = json.loads(path().read_text(encoding="utf-8"))
        return {**saved, **decide(saved["facts"], override)}
    except (OSError, ValueError, KeyError):
        return current(override, check_root=False)


def save(info: dict) -> Path:
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"facts": info["facts"]}, indent=2) + "\n", encoding="utf-8")
    return target


def summary(info: dict) -> str:
    f = info["facts"]
    chip = "Apple Silicon" if f["apple_silicon"] else ("GPU" if f["gpu"] else "no GPU")
    root = "admin access" if f["root"] else "no admin access (user-space install)"
    where = "server" if f["server"] else "desktop"
    return (f"{info['profile']} profile: {f['os']} {where}, {f['cores']} cores, {f['ram_gb']:g} GB RAM, {chip}, "
            f"{f['free_disk_gb']:g} GB free, {root}. " + " ".join(info["reasons"]))
