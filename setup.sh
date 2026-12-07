#!/usr/bin/env bash
# Native macOS/Linux setup. Safe to rerun; existing tools and model are reused.
set -euo pipefail
SK=$(cd "$(dirname "$0")" && pwd)
CACHE="${VE_CACHE:-$HOME/.cache/video-editor}"
VENV="$CACHE/venv"
export VE_CACHE="$CACHE"
export PATH="$CACHE/bin:$PATH"
OS=$(uname -s)
SKILL="$SK/skills/video-editor"
export VE_ROOT="$SK"
export VE_CACHE
if [ "${VE_DRY_RUN:-0}" = 1 ]; then
  printf 'DRY: install ffmpeg and Python 3.11+ for %s (without root: static ffmpeg and a pip-bootstrapped venv in the cache)\n' "$OS"
  printf 'DRY: install whisper-cli\nDRY: create venv at %s\n' "$VENV"
  printf 'DRY: install Pillow, CairoSVG, NumPy, OpenCV, send2trash and yt-dlp\n'
  printf 'DRY: check this machine (ve profile machine): full or lite\n'
  printf 'DRY: browser renderer (ve motion setup): installed on full, offered on lite, VE_MOTION=1 or 0 to force\n'
  printf 'DRY: download fonts and YuNet\nDRY: ve models fetch (profile model)\n'
  printf 'DRY: link .claude/skills/video-editor and .agents/skills/video-editor\n'
  printf 'DRY: create drop folder and run ve doctor\n'
  exit 0
fi
case "$OS" in Darwin|Linux) ;; *) echo "Use setup.ps1 on Windows."; exit 1 ;; esac

# Find an existing Homebrew even in a Claude session with an old PATH.
if ! command -v brew >/dev/null; then
  for brew_path in /opt/homebrew/bin/brew /usr/local/bin/brew /home/linuxbrew/.linuxbrew/bin/brew; do
    if [ -x "$brew_path" ]; then eval "$("$brew_path" shellenv)"; break; fi
  done
fi
if [ "$OS" = Darwin ] && ! command -v brew >/dev/null; then
  echo "Installing Homebrew automatically (macOS may ask for your password)..."
  installer=$(mktemp)
  curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh -o "$installer"
  /bin/bash "$installer"
  rm -f "$installer"
  for brew_path in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    if [ -x "$brew_path" ]; then eval "$("$brew_path" shellenv)"; break; fi
  done
fi

if [ "$OS" = Darwin ]; then
  for pkg in ffmpeg whisper-cpp cairo python; do
    brew list "$pkg" >/dev/null 2>&1 || brew install "$pkg"
  done
  PYTHON="$(brew --prefix python)/bin/python3"
else
  PYTHON=$(command -v python3 || true)
  [ -n "$PYTHON" ] || { echo "Python 3.11 or newer is required and was not found." >&2; exit 1; }
  # System packages need root. Without root (shared servers) the fallback below
  # installs everything it can inside $CACHE; set VE_NO_ROOT=1 to force it.
  install_system_packages() {
    SUDO=()
    if [ "$(id -u)" != 0 ]; then
      command -v sudo >/dev/null || return 1
      if ! sudo -n true 2>/dev/null; then
        [ -t 0 ] || return 1
        echo "Linux package installation may ask for your sudo password."
      fi
      SUDO=(sudo)
    fi
    if command -v apt-get >/dev/null; then
      "${SUDO[@]}" apt-get update &&
      "${SUDO[@]}" apt-get install -y ffmpeg libcairo2 python3 python3-venv python3-pip cmake build-essential git ca-certificates
    elif command -v dnf >/dev/null; then
      "${SUDO[@]}" dnf install -y cairo python3 python3-pip cmake gcc-c++ make git ca-certificates || return 1
      # Fedora's ffmpeg-free omits libx264. Enable RPM Fusion Free for the full build.
      if ! command -v ffmpeg >/dev/null || ! ffmpeg -hide_banner -encoders 2>/dev/null | grep libx264 >/dev/null; then
        if [ -f /etc/fedora-release ]; then
          "${SUDO[@]}" dnf install -y "https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm" || return 1
        fi
        "${SUDO[@]}" dnf install -y ffmpeg --allowerasing
      fi
    elif command -v pacman >/dev/null; then
      "${SUDO[@]}" pacman -S --needed --noconfirm ffmpeg cairo python python-pip cmake base-devel git ca-certificates
    else
      echo "Supported Linux package managers: Homebrew, apt, dnf, pacman."; return 1
    fi
  }
  have_ffmpeg() {
    command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null &&
      ffmpeg -hide_banner -encoders 2>/dev/null | grep libx264 >/dev/null
  }
  if [ "${VE_NO_ROOT:-0}" = 1 ] || ! install_system_packages; then
    echo "No administrator access: installing what it can inside $CACHE instead."
    if ! have_ffmpeg; then
      case "$(uname -m)" in x86_64|amd64) FFARCH=amd64 ;; aarch64|arm64) FFARCH=arm64 ;; *) echo "No prebuilt ffmpeg for $(uname -m). Ask an administrator to install ffmpeg." >&2; exit 1 ;; esac
      mkdir -p "$CACHE/downloads"
      FFBASE="https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-$FFARCH-static.tar.xz"
      FFTAR="$CACHE/downloads/ffmpeg-release-$FFARCH-static.tar.xz"
      echo "Downloading a static ffmpeg (about 40 MB)..."
      curl -fsSL "$FFBASE" -o "$FFTAR"
      want=$(curl -fsSL "$FFBASE.md5" | awk '{print $1}')
      have=$(md5sum "$FFTAR" | awk '{print $1}')
      if [ -z "$want" ] || [ "$want" != "$have" ]; then
        rm -f "$FFTAR"; echo "ffmpeg download failed its checksum. Rerun setup, or ask an administrator to install ffmpeg." >&2; exit 1
      fi
      FFDIR=$(mktemp -d "$CACHE/downloads/ffmpeg.XXXXXX")
      tar -xJf "$FFTAR" -C "$FFDIR" --strip-components=1
      mkdir -p "$CACHE/bin"
      cp "$FFDIR/ffmpeg" "$FFDIR/ffprobe" "$CACHE/bin/"
      chmod +x "$CACHE/bin/ffmpeg" "$CACHE/bin/ffprobe"
      rm -rf "$FFDIR"
    fi
    missing=()
    for tool in git gcc g++ make; do command -v "$tool" >/dev/null || missing+=("$tool"); done
    if [ "${#missing[@]}" -gt 0 ] && ! command -v whisper-cli >/dev/null; then
      echo "These tools are needed to build the speech engine and need an administrator: ${missing[*]}" >&2; exit 1
    fi
    if command -v ldconfig >/dev/null && ! ldconfig -p 2>/dev/null | grep -q 'libcairo\.so\.2'; then
      echo "Note: the system library libcairo2 is missing; ask an administrator to install it if emoji or vector images fail."
    fi
  fi
fi

mkdir -p "$CACHE/bin"
if ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  echo "Install Python 3.11 or newer and rerun setup." >&2
  exit 1
fi
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -m pip --version >/dev/null 2>&1; then
  rm -rf "$VENV"
  if ! "$PYTHON" -m venv "$VENV" 2>/dev/null; then
    # Debian and Ubuntu ship venv without ensurepip. Create it bare and add pip ourselves.
    rm -rf "$VENV"
    # Debian's venv wrapper still exits non-zero here after creating the folder, so check the result.
    "$PYTHON" -m venv --without-pip "$VENV" 2>/dev/null || true
    [ -x "$VENV/bin/python" ] || { echo "Could not create the Python environment." >&2; exit 1; }
    mkdir -p "$CACHE/downloads"
    [ -s "$CACHE/downloads/get-pip.py" ] || curl -fsSL https://bootstrap.pypa.io/get-pip.py -o "$CACHE/downloads/get-pip.py"
    "$VENV/bin/python" "$CACHE/downloads/get-pip.py" --quiet
  fi
fi
CMAKE=cmake
if ! command -v whisper-cli >/dev/null; then
  command -v git >/dev/null || { [ "$OS" = Darwin ] && brew install git; }
  if ! command -v cmake >/dev/null; then
    if [ "$OS" = Darwin ]; then brew install cmake; else "$VENV/bin/python" -m pip install --quiet cmake; CMAKE="$VENV/bin/cmake"; fi
  fi
  # Use a stable source release, with static libraries so the copied CLI is standalone.
  SRC="$CACHE/whisper.cpp"
  if [ ! -d "$SRC/.git" ]; then
    git clone --depth 1 --branch v1.9.2 https://github.com/ggml-org/whisper.cpp.git "$SRC"
  fi
  "$CMAKE" -S "$SRC" -B "$SRC/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF
  "$CMAKE" --build "$SRC/build" --config Release --target whisper-cli -j 2
  cp "$SRC/build/bin/whisper-cli" "$CACHE/bin/whisper-cli"
fi
"$VENV/bin/python" -m pip install --quiet pillow cairosvg numpy opencv-python-headless send2trash yt-dlp
"$VENV/bin/python" "$SKILL/scripts/setup_assets.py"
MACHINE=$("$VENV/bin/python" "$SKILL/ve.py" profile machine --save)
echo "$MACHINE"
# Optional: the browser renderer for promos without a camera. Automatic on the full profile, offered on lite.
WANT="${VE_MOTION:-auto}"
if [ "$WANT" = auto ]; then
  case "$MACHINE" in
    full*) WANT=1 ;;
    *) if [ -t 0 ]; then
         read -r -p "Add the browser renderer for promos without a camera (about 300 MB)? [y/N] " ANSWER
         case "$ANSWER" in [yY]*) WANT=1 ;; *) WANT=0 ;; esac
       else
         WANT=0; echo "Skipping the browser renderer. Add it later with: ve motion setup"
       fi ;;
  esac
fi
if [ "$WANT" = 1 ]; then
  "$VENV/bin/python" "$SKILL/ve.py" motion setup || echo "The browser renderer could not be installed. Promos without a camera need Node.js 18+; edits from footage still work."
fi
"$VENV/bin/python" "$SKILL/ve.py" models fetch
"$VENV/bin/python" "$SKILL/ve.py" install-local --root "$SK"
"$VENV/bin/python" "$SKILL/ve.py" doctor
echo 'Ready. Open your local agent and say: "edit my video".'
