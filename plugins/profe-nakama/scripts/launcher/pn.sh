# profe-nakama launcher, POSIX part (macOS, Linux, Git Bash on Windows). pn.cmd runs it with sh:
#   sh pn.sh [--if-ready] <data_dir> <script.py | -c code> [args...]
# First need: installs the pinned uv (uv-pins.txt) into <data_dir>/runtime after checking its SHA-256, makes a
# uv-managed Python venv there and installs the components into it. Without uv (blocked download, bad checksum,
# a uv that fails), it falls back to the computer's own Python >= 3.9 with <data_dir>/python-packages.
# Everything is silent: setup output goes to <data_dir>/runtime/setup.log; on failure the only output is the
# line PROFE_NAKAMA_SETUP_FAILED on stderr, exit 69. Later runs only compare runtime/ready with key.txt.
# --if-ready (hooks, which run in every session): never installs nor downloads nor creates anything. It runs the
# script when the environment is ready, else with the computer's own Python >= 3.9, else exits 0 with no output.

only=
if [ "${1:-}" = --if-ready ]; then only=1; shift; fi
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || { [ -n "$only" ] && exit 0; exit 69; }
data=${1:-}
if [ -z "$data" ] && [ -z "$only" ]; then echo "usage: pn.cmd <data_dir> <script.py | -c code> [args...]" >&2; exit 2; fi
rt=$data/runtime
key=$(tr -d '\r\n' < "$here/key.txt")
case $(uname -s) in MINGW*|MSYS*|CYGWIN*) windows=1 ;; *) windows= ;; esac

fail() { [ -n "$only" ] && exit 0; echo PROFE_NAKAMA_SETUP_FAILED >&2; exit 69; }

venv_python() {
    if [ -n "$windows" ]; then echo "$rt/venv/Scripts/python.exe"; else echo "$rt/venv/bin/python"; fi
}

stamp_mode() {
    [ -f "$rt/ready" ] || return 0
    stamp=$(tr -d '\r\n' < "$rt/ready")
    case $stamp in
        "$key uv") [ -x "$(venv_python)" ] && echo uv ;;
        "$key system") echo system ;;
    esac
}

# The computer's own Python >= 3.9. On macOS /usr/bin/python3 is only a stub that opens an install dialog
# when Apple's command line tools are missing, so it counts only when they are installed.
system_python() {
    if [ -n "$windows" ]; then cands=python; else cands='python3 python'; fi
    for cand in $cands; do
        p=$(command -v "$cand" 2>/dev/null) || continue
        if [ "$p" = /usr/bin/python3 ] && [ "$(uname -s)" = Darwin ]; then
            xcode-select -p >/dev/null 2>&1 || continue
        fi
        "$p" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1 && { echo "$p"; return 0; }
    done
    if [ -n "$windows" ] && py -3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
        py -3 -c 'import sys; print(sys.executable)'
        return 0
    fi
    return 1
}

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
    elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1
    else openssl dgst -sha256 "$1" | sed 's/.*= *//'
    fi
}

pin() { sed -n "s/^$1 //p" "$here/uv-pins.txt" | tr -d '\r'; }

uv_target() {
    case $(uname -m) in arm64|aarch64) arch=aarch64 ;; x86_64|amd64) arch=x86_64 ;; *) return 1 ;; esac
    case $(uname -s) in
        Darwin) echo "uv-$arch-apple-darwin.tar.gz" ;;
        Linux) echo "uv-$arch-unknown-linux-gnu.tar.gz" ;;
        *) return 1 ;;
    esac
}

setup_uv() {
    asset=$(uv_target) || return 1
    expected=$(pin "$asset")
    version=$(pin version)
    [ -n "$expected" ] && [ -n "$version" ] || return 1
    dl=$rt/download
    rm -rf "${dl:?}" && mkdir -p "$dl" || return 1
    curl -fsSL --retry 2 --connect-timeout 20 -o "$dl/$asset" "$(pin base_url)/$version/$asset" || return 1
    actual=$(sha256_of "$dl/$asset")
    if [ "$actual" != "$expected" ]; then
        echo "checksum mismatch for $asset: $actual"
        rm -rf "${dl:?}"
        return 1
    fi
    tar -xzf "$dl/$asset" -C "$dl" || return 1
    found=$(find "$dl" -type f -name uv | head -n 1)
    [ -n "$found" ] || return 1
    mkdir -p "$rt/uv" && mv -f "$found" "$rt/uv/uv" && chmod +x "$rt/uv/uv" || return 1
    rm -rf "${dl:?}"
    UV_CACHE_DIR=$rt/cache UV_PYTHON_INSTALL_DIR=$rt/python UV_NO_CONFIG=1 UV_NO_MODIFY_PATH=1 \
        UV_PYTHON_PREFERENCE=only-managed UV_PYTHON_DOWNLOADS=automatic
    export UV_CACHE_DIR UV_PYTHON_INSTALL_DIR UV_NO_CONFIG UV_NO_MODIFY_PATH UV_PYTHON_PREFERENCE UV_PYTHON_DOWNLOADS
    rm -rf "${rt:?}/venv"
    "$rt/uv/uv" venv --quiet --python "$(pin python)" "$rt/venv" || return 1
    "$(venv_python)" "$here/../setup_environment.py" --uv "$rt/uv/uv" || return 1
    printf '%s uv' "$key" > "$rt/ready"
}

setup_system() {
    py=$(system_python) || return 1
    "$py" "$here/../setup_environment.py" "$data/python-packages" || return 1
    printf '%s system' "$key" > "$rt/ready"
}

# One setup at a time (several subagents may start together); a lock older than 20 minutes is stale.
# On Windows setup.ps1 takes the same lock itself.
setup() {
    mkdir -p "$rt" || fail
    if [ -n "$windows" ]; then
        powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass \
            -File "$(cygpath -w "$here/setup.ps1")" "$data" >> "$rt/setup.log" 2>&1
        return
    fi
    waited=0
    until mkdir "$rt/lock" 2>/dev/null; do
        if [ -n "$(find "$rt/lock" -maxdepth 0 -mmin +20 2>/dev/null)" ]; then rmdir "$rt/lock" 2>/dev/null; continue; fi
        [ "$waited" -ge 1200 ] && fail
        sleep 2
        waited=$((waited + 2))
    done
    trap 'rmdir "$rt/lock" 2>/dev/null' EXIT
    if [ -z "$(stamp_mode)" ]; then
        rm -f "$rt/ready"
        {
            echo "== $(date) setup $key"
            setup_uv || { echo "uv setup failed; trying the computer's own Python"; setup_system; }
        } >> "$rt/setup.log" 2>&1
    fi
    rmdir "$rt/lock" 2>/dev/null
    trap - EXIT
}

mode=$(stamp_mode)
if [ -z "$mode" ] && [ -n "$only" ]; then
    mode=system
elif [ -z "$mode" ]; then
    setup
    mode=$(stamp_mode)
fi
case $mode in
    uv) py=$(venv_python) ;;
    system) py=$(system_python) || fail ;;
    *) fail ;;
esac
exec "$py" "$here/run.py" "$@"
