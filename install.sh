#!/bin/sh
# Install z-spec — formal Z specifications for Claude Code.
# Usage: curl -fsSL https://raw.githubusercontent.com/punt-labs/z-spec/<SHA>/install.sh | sh
set -eu

# Every path this installer reads, writes, sources, or runs hangs off $HOME:
# the uv env file it sources, the ~/.local/bin it puts on PATH, the probcli
# it runs from ~/Applications/ProB. A relative or empty HOME would resolve
# each of them against whatever directory the installer was started in --
# sourcing and running files found there -- so it is refused before
# anything else, argument parsing included. ${HOME-}: an unset HOME gets
# its own message, not set -u's; ${HOME+set} tells unset from empty.
case "${HOME-}" in
  /*) ;;
  *)
    if [ -z "${HOME+set}" ]; then
      printf 'install.sh: HOME is unset -- refusing to run\n' >&2
    else
      printf "install.sh: HOME='%s' is not an absolute path -- refusing to run\n" "$HOME" >&2
    fi
    printf 'install.sh: set HOME to your home directory (an absolute path) and re-run\n' >&2
    exit 1 ;;
esac

# --- Colors (disabled when not a terminal) ---
if [ -t 1 ]; then
  BOLD='\033[1m' GREEN='\033[32m' YELLOW='\033[33m' NC='\033[0m'
else
  BOLD='' GREEN='' YELLOW='' NC=''
fi

info() { printf '%b▶%b %s\n' "$BOLD" "$NC" "$1"; }
ok()   { printf '  %b✓%b %s\n' "$GREEN" "$NC" "$1"; }
warn() { printf '  %b!%b %s\n' "$YELLOW" "$NC" "$1" >&2; }
fail() { printf '  %b✗%b %s\n' "$YELLOW" "$NC" "$1" >&2; exit 1; }

VERSION="0.21.0"
MARKETPLACE_REPO="punt-labs/claude-plugins"
MARKETPLACE_NAME="punt-labs"
PLUGIN_NAME="z-spec"
PACKAGE="punt-z-spec"
BINARY="z-spec"

usage() {
  printf '%s\n' \
    'install.sh — install the z-spec CLI and (by default) the Claude Code plugin' \
    '' \
    'Usage: curl -fsSL .../install.sh | sh                    # CLI + plugin' \
    '       curl -fsSL .../install.sh | sh -s -- --no-plugin  # CLI only' \
    '       ./install.sh --fuzz-only                          # build fuzz only' \
    '' \
    'Options:' \
    '  --no-plugin   Install the CLI only; skip the Claude Code plugin.' \
    '  --fuzz-only   Build and install fuzz from source, then exit -- skips' \
    '                the CLI, probcli, and plugin steps entirely. For CI and' \
    '                anyone who just wants a working fuzz on PATH.' \
    '  -h, --help    Print this help and exit.' \
    '' \
    'Environment:' \
    '  ZSPEC_NO_PLUGIN=1   Same as --no-plugin, for argument-hostile contexts:' \
    '                      curl -fsSL .../install.sh | ZSPEC_NO_PLUGIN=1 sh' \
    '  ZSPEC_LOCAL_WHEEL=<path>' \
    '                      Install the CLI from a local wheel instead of the' \
    '                      pinned PyPI release. For CI on release PRs, where' \
    '                      the pinned version is not published yet.'
}

# --- Argument parsing ---
# Runs before any work. Over a pipe (curl … | sh -s -- --no-plugin) a misspelled
# flag must not silently install the plugin the user asked to skip, so unknown
# options are a usage error (exit 2).
NO_PLUGIN_REQUESTED=0
FUZZ_ONLY_REQUESTED=0
for arg in "$@"; do
  case "$arg" in
    --no-plugin)  NO_PLUGIN_REQUESTED=1 ;;
    --fuzz-only)  FUZZ_ONLY_REQUESTED=1 ;;
    -h|--help)    usage; exit 0 ;;
    *)            printf 'install.sh: unknown option: %s\n' "$arg" >&2; usage >&2; exit 2 ;;
  esac
done

# --- Step 1: Prerequisites ---
# Entirely skipped under --fuzz-only: curl, claude, and the plugin-skip
# bookkeeping below are all about the CLI/probcli/plugin steps, none of
# which --fuzz-only touches. install_fuzz() has its own accurate preflight
# (git, make, gcc, bison, flex, cpp, awk) further down -- that is the
# correct, and only, gatekeeper for what this mode actually needs. Running
# these checks anyway would hard-fail on curl (fuzz's build never uses it)
# and print a misleading "skipping plugin install" for a missing git, when
# git's absence actually means the fuzz build itself will fail.

if [ "$FUZZ_ONLY_REQUESTED" = "0" ]; then
  info "Checking prerequisites..."

  # curl is a hard prerequisite: it fetches the uv installer and is the
  # transport for the CLI install itself. Absence aborts — the CLI cannot
  # be installed.
  if command -v curl >/dev/null 2>&1; then
    ok "curl found"
  else
    fail "'curl' not found. Install curl first."
  fi

  # Resolve whether to skip the plugin. A single boolean OR-combines the
  # explicit request (--no-plugin / ZSPEC_NO_PLUGIN=1) with capability
  # auto-skip: the plugin needs the claude CLI to install and git to clone,
  # so absence of either skips the plugin step (never aborts) while the CLI
  # install proceeds. There is deliberately no counter-flag to force the
  # plugin on — you cannot install it without claude, and explicit-request
  # and capability-absence never conflict.
  SKIP_PLUGIN=0
  if [ "$NO_PLUGIN_REQUESTED" = "1" ] || [ "${ZSPEC_NO_PLUGIN:-}" = "1" ]; then
    ok "plugin install skipped by request (--no-plugin / ZSPEC_NO_PLUGIN=1)"
    SKIP_PLUGIN=1
  fi

  if command -v claude >/dev/null 2>&1; then
    ok "claude CLI found"
  else
    warn "claude CLI not found — skipping plugin install (CLI-only)"
    warn "Install from: https://docs.anthropic.com/en/docs/claude-code"
    SKIP_PLUGIN=1
  fi

  if command -v git >/dev/null 2>&1; then
    ok "git found"
  else
    warn "git not found — skipping plugin install (required to clone the plugin)"
    SKIP_PLUGIN=1
  fi

  # --- Step 2: uv ---

  info "Checking uv..."

  if command -v uv >/dev/null 2>&1; then
    ok "uv already installed"
  else
    info "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    if [ -f "$HOME/.local/bin/env" ]; then
      # shellcheck source=/dev/null
      . "$HOME/.local/bin/env"
    elif [ -f "$HOME/.cargo/env" ]; then
      # shellcheck source=/dev/null
      . "$HOME/.cargo/env"
    fi
    export PATH="$HOME/.local/bin:$PATH"
    if ! command -v uv >/dev/null 2>&1; then
      fail "uv install succeeded but 'uv' not found on PATH. Restart your shell and re-run."
    fi
    ok "uv installed"
  fi

  # --- Step 3: Python 3.13+ ---

  info "Checking Python..."

  PYTHON_FLAG=""
  HAVE_PYTHON=0
  if command -v python3 >/dev/null 2>&1; then
    PY_MAJOR=$(python3 -c 'import sys; print(sys.version_info.major)')
    PY_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)')
    if [ "$PY_MAJOR" -gt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -ge 13 ]; }; then
      ok "Python ${PY_MAJOR}.${PY_MINOR}"
      HAVE_PYTHON=1
    fi
  fi

  if [ "$HAVE_PYTHON" = "0" ]; then
    info "Installing Python 3.13 via uv..."
    uv python install 3.13 || fail "Failed to install Python 3.13"
    ok "Python 3.13 (uv-managed)"
    PYTHON_FLAG="--python 3.13"
  fi
fi

# --- Step 4: Install z-spec CLI ---
# Skipped entirely under --fuzz-only: that mode exists for CI and anyone who
# just wants fuzz on PATH, not the published CLI package -- installing it
# would be wasted work at best and the wrong version at worst (CI already
# runs against the checked-out source, not the PyPI release).

if [ "$FUZZ_ONLY_REQUESTED" = "0" ]; then
  info "Installing $PACKAGE..."

  # ZSPEC_LOCAL_WHEEL: CI-of-release-PRs seam. A release PR bumps VERSION to
  # a number that is not on PyPI until the tag publishes it, so the pinned
  # install below cannot succeed there; CI builds the wheel from the very
  # tree under review and injects it here. Everything else -- probcli, the
  # fuzz build, verification -- runs unchanged, so the seam swaps only the
  # CLI's download source, never the flow being tested.
  if [ -n "${ZSPEC_LOCAL_WHEEL:-}" ]; then
    # shellcheck disable=SC2086
    uv tool install --force $PYTHON_FLAG "$ZSPEC_LOCAL_WHEEL" || fail "Failed to install $ZSPEC_LOCAL_WHEEL"
  else
    # shellcheck disable=SC2086
    uv tool install --force $PYTHON_FLAG "$PACKAGE==$VERSION" || fail "Failed to install $PACKAGE==$VERSION"
  fi
  ok "$PACKAGE installed"

  if ! command -v "$BINARY" >/dev/null 2>&1; then
    export PATH="$HOME/.local/bin:$PATH"
    if ! command -v "$BINARY" >/dev/null 2>&1; then
      fail "$PACKAGE installed but '$BINARY' not found on PATH"
    fi
  fi

  ok "$BINARY $(command -v "$BINARY")"
fi

# --- Step 4.5: Install probcli ---
#
# Of the commands that touch a spec, only /z-spec:check (fuzz type-checking)
# works without probcli -- test, model2code, code2model, oracle, and
# animation all need it (doctor, show, and browse don't touch a spec and
# never needed it either way). An install that finishes without probcli and
# then prints "ready!" is the exact
# bug z-spec-68e fixed in plugin/commands/setup.md, just one layer up: reports
# success while the tool cannot do most of what it is for. So probcli install
# is part of the default flow, not a follow-up step.
#
# fuzz has no distributed binary, only source (git clone + configure + make +
# make install), which used to read as too risky to run unattended inside a
# piped curl | sh. That reasoning conflated two separate things: compiling
# from source (no privilege needed, and no riskier than probcli's own
# extract-and-chmod) and installing to the *default* location, which is where
# the sudo requirement actually comes from. fuzz's Makefile.in derives its
# install paths (bindir, datadir) from autoconf's standard prefix variable,
# which defaults to root-owned /usr/local only when configure runs with none.
# install_fuzz() below passes --prefix="$HOME/.local" explicitly, so both the
# fuzz binary and fuzz.sty install into user-writable paths -- no sudo
# anywhere, same discipline as install_probcli() just below it.

if [ "$FUZZ_ONLY_REQUESTED" = "0" ]; then
  info "Installing probcli..."
fi

PROB_VERSION=1.15.1
# SHA-256 of each per-OS ProB $PROB_VERSION archive, checked before the
# archive is listed or extracted. HTTPS authenticates the connection, not the
# file: a compromised or replaced archive on the host would otherwise be
# installed and executed. Bump these in lockstep with PROB_VERSION, and with
# PROB_SHA256_LINUX / PROB_SHA256_MACOS in .github/workflows/test.yml (a test
# gates the parity).
#
# The ProB host publishes no checksum or signature, so these are
# trust-on-first-use: each archive was fetched twice over HTTPS with identical
# hashes. They prove a later download matches those bytes, not that the ProB
# authors produced them. Any value that is not 64 lowercase hex digits makes
# install_probcli fail closed with a "no verified pin" error -- it never skips
# verification.
PROB_SHA256_LINUX="b0d411f71c81cfe9fdc2d898f3ef0fd7dcccc4223211cf1475b45ca46d344c24"
PROB_SHA256_MACOS="6e85c88eee56ec7f18f4b1737693b1dc4bfbf4f9081c42def8c09afff48f24c2"
PROB_BASE="https://stups.hhu-hosting.de/downloads/prob/tcltk/releases"
PROB_HOME="$HOME/Applications/ProB"

# probcli's own output is shown to the reader when it fails or reports the
# wrong version, and fuzz's -Dv output when fuzz will not run. It is shown
# as text, not replayed to the terminal, so an escape sequence in it cannot
# rewrite the screen or the window title. Both tools print ASCII, so every
# byte outside printable ASCII goes except tab and newline: \000-\010 and
# \013-\037 (the C0 controls but tab \011 and newline \012), and
# \177-\377 -- DEL, the 8-bit C1 controls some terminals honour (0x9B is
# CSI), and every byte of a multi-byte UTF-8 sequence, which includes the
# UTF-8 encoding of a C1 control (C2 9B). LC_ALL=C makes tr work on bytes
# whatever the user's locale; under a UTF-8 locale, BSD tr stops at the
# first byte that is not valid UTF-8 and drops the rest.
printable() { LC_ALL=C tr -d '\000-\010\013-\037\177-\377'; }

# Run the named function with set -e genuinely in force, leaving its exit
# status in RUN_ERREXIT_RC. POSIX ignores -e for every command run, at any
# depth, on the left of || or &&, after !, or in an if/while condition: as
# `install_probcli || warn ...`, the `set -eu` inside install_probcli is
# accepted and then not applied, so a failing command it does not handle
# runs on and the install can still report success. Run here as a plain
# command, with the caller's -e lifted for this one call so a failure is
# captured rather than fatal to install.sh, it is applied. Call this as a
# plain command too -- under ||, &&, !, or if, -e is ignored again.
run_errexit() {
  set +e
  "$@"
  RUN_ERREXIT_RC=$?
  set -e
}

# Mirror src/punt_zspec/adapters/tools/prob.py's resolve_probcli() exactly: $PROBCLI (if it
# names a file) wins, then PATH, then the conventional path -- in that order.
# Checking only the conventional path here would let install.sh report a
# state that disagrees with what the engine and every other z-spec command
# actually resolve to, which is exactly the class of bug this whole change
# exists to close.
resolve_probcli_path() {
  if [ -n "${PROBCLI:-}" ] && [ -f "$PROBCLI" ]; then
    printf '%s\n' "$PROBCLI"
    return 0
  fi
  found="$(command -v probcli 2>/dev/null)" || found=""
  if [ -n "$found" ]; then
    printf '%s\n' "$found"
    return 0
  fi
  if [ -f "$PROB_HOME/probcli" ]; then
    printf '%s\n' "$PROB_HOME/probcli"
    return 0
  fi
  return 1
}

# Mirror src/punt_zspec/adapters/tools/fuzz.py's resolve_fuzz(): $FUZZ (if a file), then
# PATH. No conventional-path fallback -- fuzz has none, unlike probcli.
resolve_fuzz_path() {
  if [ -n "${FUZZ:-}" ] && [ -f "$FUZZ" ]; then
    printf '%s\n' "$FUZZ"
    return 0
  fi
  found="$(command -v fuzz 2>/dev/null)" || found=""
  if [ -n "$found" ]; then
    printf '%s\n' "$found"
    return 0
  fi
  return 1
}

install_probcli() (
  # A subshell, so its set -eu and its variables stay inside it. Call it
  # only through run_errexit: under || or && (or in an if) -e is ignored
  # throughout this body. Every failure below is handled explicitly -- it
  # says what failed and removes the downloaded archive -- and -e is only
  # the backstop that turns a failure nothing here handles into a nonzero
  # return instead of a reported success.
  set -eu

  # Every path below hangs off $HOME ($PROB_HOME, the archive, the cd into
  # the extraction directory); a relative or empty HOME would scatter them
  # under whatever directory the installer happened to run from. The top of
  # install.sh already refuses such a HOME; this copy guards the function on
  # its own, as the tests source it.
  case "${HOME-}" in
    /*) ;;
    *)
      if [ -z "${HOME+set}" ]; then
        echo "  ! HOME is unset -- cannot install probcli" >&2
      else
        echo "  ! HOME='$HOME' is not an absolute path -- cannot install probcli" >&2
      fi
      echo "    set HOME to your home directory (an absolute path) and re-run" >&2
      return 1 ;;
  esac

  # Already at the right version, wherever the engine would actually find it
  # ($PROBCLI, PATH, or the conventional path)? Skip the download entirely --
  # and do not install into $PROB_HOME on top of it, which would leave two
  # copies and nothing pointing at which one is authoritative. This check
  # runs before the OS/tool checks below on purpose: an unsupported OS or a
  # missing unzip/tar is irrelevant if a correct probcli is already there --
  # only actually needing to download should ever fail for those reasons.
  EXISTING="$(resolve_probcli_path)" && [ -x "$EXISTING" ] || EXISTING=""
  if [ -n "$EXISTING" ]; then
    EXISTING_OUT="$("$EXISTING" -version 2>&1)" || EXISTING_OUT=""
    EXISTING_VER="$(printf '%s\n' "$EXISTING_OUT" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)"
    if [ "$EXISTING_VER" = "$PROB_VERSION" ]; then
      echo "  ✓ probcli $EXISTING (already $PROB_VERSION)"
      return 0
    fi
  fi

  case "$(uname -s)" in
    Darwin) PROB_ARCHIVE_NAME="ProB.macos.zip";      PROB_SHA256="$PROB_SHA256_MACOS" ;;
    Linux)  PROB_ARCHIVE_NAME="ProB.linux64.tar.gz"; PROB_SHA256="$PROB_SHA256_LINUX" ;;
    *)      echo "  ! unsupported OS for probcli: $(uname -s) -- install by hand" >&2; return 1 ;;
  esac

  # The pin's format is checked before anything is downloaded: a value that
  # is not exactly 64 lowercase hex digits (a placeholder, an empty or
  # truncated value, uppercase, a second line) can never verify an archive,
  # so no request goes to the ProB host and no unverified archive ever lands
  # on disk. It never means "skip verification". Past this point "SHA-256
  # mismatch" only ever means a real comparison of two hashes failed. The
  # digits are spelled out: a range like 0-9a-f follows the locale's
  # collation order and can admit other characters.
  case "$PROB_SHA256" in
    *[!0123456789abcdef]*|"") PIN_FORMAT_OK=0 ;;
    *) if [ "${#PROB_SHA256}" -eq 64 ]; then PIN_FORMAT_OK=1; else PIN_FORMAT_OK=0; fi ;;
  esac
  if [ "$PIN_FORMAT_OK" != "1" ]; then
    echo "  ! no verified SHA-256 pin for $PROB_ARCHIVE_NAME (ProB $PROB_VERSION):" >&2
    echo "    pin is not 64 lowercase hex digits (value: $PROB_SHA256)" >&2
    echo "    nothing downloaded -- set install.sh's per-OS PROB_SHA256_* pin" >&2
    return 1
  fi

  for tool in curl file; do
    command -v "$tool" >/dev/null 2>&1 || {
      echo "  ! $tool not found -- cannot install probcli" >&2
      return 1
    }
  done
  # sha256sum is GNU coreutils (most Linux); shasum ships with macOS and with
  # perl elsewhere. The file is read from stdin, so its name never reaches
  # the tool's argv (no option injection, no escaped-name "\" prefix on the
  # output) and either prints "<hash>  -".
  if command -v sha256sum >/dev/null 2>&1; then
    sha256_of() { sha256sum < "$1" | cut -d' ' -f1; }
  elif command -v shasum >/dev/null 2>&1; then
    sha256_of() { shasum -a 256 < "$1" | cut -d' ' -f1; }
  else
    echo "  ! neither sha256sum nor shasum found -- cannot verify probcli" >&2
    return 1
  fi
  case "$PROB_ARCHIVE_NAME" in
    *.zip) command -v unzip >/dev/null 2>&1 || { echo "  ! unzip not found -- cannot install probcli" >&2; return 1; } ;;
    *.tar.gz) command -v tar >/dev/null 2>&1 || { echo "  ! tar not found -- cannot install probcli" >&2; return 1; } ;;
  esac

  mkdir -p "$PROB_HOME" || { echo "  ! could not create $PROB_HOME" >&2; return 1; }

  PROB_URL="$PROB_BASE/$PROB_VERSION/$PROB_ARCHIVE_NAME"
  ARCHIVE="$HOME/Applications/$PROB_ARCHIVE_NAME"

  # -f makes curl exit nonzero on 404/5xx instead of saving the error page as
  # if it were the archive -- the exact silent failure z-spec-68e fixed.
  #
  # The retry flags make one dropped connection recoverable while keeping a
  # sustained outage of the ProB host a loud, bounded failure:
  #   --connect-timeout 20   a dead host costs 20s per attempt, not the OS
  #                          TCP default (over two minutes on Linux)
  #   --retry 5              up to 6 attempts, exponential backoff 1s..16s
  #   --retry-connrefused    a refused connection counts as transient
  #   --retry-max-time 300   no new attempt starts after 5 minutes
  #   --speed-limit 1024 --speed-time 60
  #                          a transfer stalled under 1 KB/s for a minute is
  #                          aborted (and retried) instead of hanging forever
  #   --proto '=https' --proto-redir '=https'
  #                          neither the request nor any redirect may leave
  #                          HTTPS
  #   --retry-all-errors     also retries DNS failures, TLS and mid-transfer
  #                          resets. It needs curl >= 7.71, so it is probed
  #                          rather than assumed: an older curl still
  #                          installs, with --retry's narrower transient set
  #                          and a warning, instead of failing on an unknown
  #                          option.
  # The unprobed flags set the real floor: --retry-connrefused needs curl
  # >= 7.52 (December 2016); everything else here is older still.
  set -- -fL --proto '=https' --proto-redir '=https' \
    --connect-timeout 20 --retry 5 --retry-connrefused \
    --retry-max-time 300 --speed-limit 1024 --speed-time 60
  if curl --retry-all-errors --version >/dev/null 2>&1; then
    set -- "$@" --retry-all-errors
  else
    echo "  ! $(curl --version 2>/dev/null | head -n 1) predates --retry-all-errors;" >&2
    echo "    downloading probcli with the narrower --retry set" >&2
  fi
  # A failed transfer can leave partial bytes at -o; they are removed so no
  # unverified fragment stays on disk.
  curl "$@" -o "$ARCHIVE" "$PROB_URL" || {
    echo "  ! download failed: $PROB_URL" >&2
    rm -f "$ARCHIVE"
    return 1
  }

  # Verified before the archive is listed or extracted: nothing from an
  # archive whose hash is not the pinned one is ever unpacked. The
  # unverified file is removed so it cannot be unpacked by hand later. A
  # pipeline's status is its last command's, so an unreadable file or a
  # hash tool that fails leaves cut printing nothing; that is reported as
  # such, not as a mismatch against an empty hash.
  ACTUAL_SHA256="$(sha256_of "$ARCHIVE")"
  if [ -z "$ACTUAL_SHA256" ]; then
    echo "  ! could not read or hash $ARCHIVE (the SHA-256 tool printed nothing)" >&2
    echo "    archive: $ARCHIVE (from $PROB_URL) -- removed, not extracted" >&2
    rm -f "$ARCHIVE"
    return 1
  fi
  if [ "$ACTUAL_SHA256" != "$PROB_SHA256" ]; then
    echo "  ! SHA-256 mismatch for $PROB_ARCHIVE_NAME (ProB $PROB_VERSION):" >&2
    echo "    expected: $PROB_SHA256" >&2
    echo "    actual:   $ACTUAL_SHA256" >&2
    echo "    archive:  $ARCHIVE (from $PROB_URL) -- removed, not extracted" >&2
    rm -f "$ARCHIVE"
    return 1
  fi

  # An absolute path or a "../" segment in the listing could write outside
  # $DEST (zip-slip / tar-slip) -- checked before either extractor ever
  # runs, not left to unzip's/tar's own (inconsistent, not fail-closed)
  # traversal handling. $PROB_URL is a pinned HTTPS host, not user input, but
  # that host being compromised or MITM'd is exactly the scenario this
  # guards, and it costs one grep to close.
  reject_unsafe_archive_paths() {
    printf '%s\n' "$1" | grep -qE '^/|(^|/)\.\./' && return 1
    return 0
  }

  # Every failure from here on removes the downloaded archive, as the hash
  # checks above do: a verified archive that will not read, holds no
  # probcli, or will not extract is no more use left in ~/Applications than
  # an unverified one. What was extracted is NOT removed: $DEST is
  # ~/Applications or $PROB_HOME, which may hold a ProB installed before
  # this run, and nothing here can tell its files from this archive's.

  case "$PROB_ARCHIVE_NAME" in
    *.zip)
      unzip -tq "$ARCHIVE" || {
        echo "  ! $PROB_URL did not return a zip archive (got: $(file -b "$ARCHIVE"))" >&2
        rm -f "$ARCHIVE"
        return 1
      }
      LISTING="$(unzip -Z1 "$ARCHIVE")" || { echo "  ! could not list $ARCHIVE" >&2; rm -f "$ARCHIVE"; return 1; }
      reject_unsafe_archive_paths "$LISTING" || {
        echo "  ! $ARCHIVE contains an absolute or ../ path -- refusing to extract" >&2
        rm -f "$ARCHIVE"
        return 1
      }
      if printf '%s\n' "$LISTING" | grep -q '^ProB/'; then DEST="$HOME/Applications"; else DEST="$PROB_HOME"; fi
      unzip -oq "$ARCHIVE" -d "$DEST" || { echo "  ! could not extract $ARCHIVE into $DEST" >&2; rm -f "$ARCHIVE"; return 1; }
      ;;
    *.tar.gz)
      LISTING="$(tar -tzf "$ARCHIVE")" || {
        echo "  ! $PROB_URL did not return a gzip tarball (got: $(file -b "$ARCHIVE"))" >&2
        rm -f "$ARCHIVE"
        return 1
      }
      reject_unsafe_archive_paths "$LISTING" || {
        echo "  ! $ARCHIVE contains an absolute or ../ path -- refusing to extract" >&2
        rm -f "$ARCHIVE"
        return 1
      }
      if printf '%s\n' "$LISTING" | grep -q '^ProB/'; then DEST="$HOME/Applications"; else DEST="$PROB_HOME"; fi
      # Extract from inside $DEST rather than with -C: GNU tar unquotes the
      # -C argument, so a HOME containing a backslash ("a\b") names a
      # different, missing directory. The -f argument is not unquoted.
      (cd "$DEST" && tar -xzf "$ARCHIVE") || { echo "  ! could not extract $ARCHIVE into $DEST" >&2; rm -f "$ARCHIVE"; return 1; }
      ;;
  esac

  # Do not trust the archive's exec bit -- but do not conflate "chmod was
  # refused" with "nothing is there": whether the file exists first is what
  # separates the two causes, and reporting either as the other sends the
  # reader after the wrong problem, same as plugin/commands/setup.md.
  CHMOD_ERR="$(chmod +x "$PROB_HOME/probcli" 2>&1)" || true

  test -x "$PROB_HOME/probcli" || {
    if [ -e "$PROB_HOME/probcli" ]; then
      echo "  ! probcli is at $PROB_HOME/probcli but could not be made" >&2
      echo "    executable: ${CHMOD_ERR:-chmod reported no reason}" >&2
    else
      echo "  ! extracted $ARCHIVE but there is no probcli at" >&2
      echo "    $PROB_HOME/probcli. The archive layout is not what this" >&2
      echo "    script expects." >&2
    fi
    rm -f "$ARCHIVE"
    return 1
  }

  PROB_OUT="$("$PROB_HOME/probcli" -version 2>&1)" || {
    echo "  ! $PROB_HOME/probcli is installed but would not run:" >&2
    printf '%s\n' "$PROB_OUT" | printable >&2
    rm -f "$ARCHIVE"
    return 1
  }

  # Exact match, not substring: a future 1.15.10 must not silently pass as
  # 1.15.1.
  PROB_VER="$(printf '%s\n' "$PROB_OUT" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)"
  # Its output is shown, indented, so "unreadable" can be told apart from a
  # real other version without re-running it by hand.
  test "$PROB_VER" = "$PROB_VERSION" || {
    echo "  ! expected probcli $PROB_VERSION, got: ${PROB_VER:-unreadable}" >&2
    echo "    $PROB_HOME/probcli -version printed:" >&2
    printf '%s\n' "$PROB_OUT" | printable | while IFS= read -r line; do
      printf '      %s\n' "$line"
    done >&2
    rm -f "$ARCHIVE"
    return 1
  }

  # The archive itself is not the install -- $PROB_HOME/probcli is. Leaving
  # a multi-hundred-MB .zip/.tar.gz in ~/Applications after a verified-good
  # extraction is pure clutter and invites confusion about which one is
  # "installed"; it goes on success as on every failure above. Failing to
  # remove it does not undo a verified install, so that is a warning.
  rm -f "$ARCHIVE" || echo "  ! could not remove the downloaded $ARCHIVE -- delete it by hand" >&2

  echo "  ✓ probcli $PROB_HOME/probcli ($PROB_VERSION)"
)

# Skipped under --fuzz-only for the same reason as the CLI install above --
# that mode wants fuzz only, and a caller who also needs probcli (this
# repo's own CI specs job does) installs it separately, on its own terms.
if [ "$FUZZ_ONLY_REQUESTED" = "0" ]; then
  run_errexit install_probcli
  [ "$RUN_ERREXIT_RC" = 0 ] || warn "probcli install failed -- see the error above"
fi

FUZZ_REPO="https://github.com/Spivoxity/fuzz.git"
# Pinned commit, not a moving branch tip -- same discipline as PROB_VERSION
# above, audited before it is bumped. Spivoxity/fuzz has one stale tag
# (2022-01-01) and infrequent doc-only commits since; this is the tip as of
# the z-spec-5te investigation.
FUZZ_REF="2a202a0b6f7328e729b54ef352d3bb4c6dfeb2e5"
FUZZ_HOME="$HOME/.local"

install_fuzz() (
  # Same discipline as install_probcli: a subshell, called only through
  # run_errexit so set -e is in force; every failure below is handled
  # explicitly, and -e is the backstop that keeps one nothing here handles
  # from being reported as a successful build.
  set -eu

  # Already resolves ($FUZZ or PATH, same precedence as resolve_fuzz() in
  # src/punt_zspec/adapters/tools/fuzz.py) to something that actually runs? Skip the
  # clone-and-build entirely. fuzz has no -version flag specifically, but
  # it does have a version-reporting one, -Dv, which only exits 0 when
  # fuzz can genuinely reach its prelude file -- a stale or corrupted
  # install (e.g. the bindir/libdir bug above) fails this probe even
  # though the binary itself is present and executable, which a mere
  # usage-banner probe (any unrecognised flag prints that and exits
  # nonzero) cannot tell apart from a working install. < /dev/null: -Dv
  # reads stdin when given no file argument, and under a piped
  # curl | sh install the shell's stdin is the rest of the script --
  # $EXISTING could name anything on PATH, not necessarily fuzz.
  EXISTING="$(resolve_fuzz_path)" && [ -x "$EXISTING" ] || EXISTING=""
  if [ -n "$EXISTING" ] && "$EXISTING" -Dv < /dev/null >/dev/null 2>&1; then
    echo "  ✓ fuzz $EXISTING (already installed)"
    return 0
  fi

  # bison and flex are invoked by literal name in src/Makefile.in with no
  # autoconf detection at all. cpp and awk below are both resolved by
  # configure.ac, but not the same way: AC_PATH_PROG(CPP, ...) has an
  # AC_MSG_ERROR fallback and aborts configure outright if cpp is missing;
  # AC_PROG_AWK has no such fallback, so configure succeeds with @AWK@
  # empty and the failure only surfaces three steps later, opaquely, when
  # src/Makefile.in's `$(AWK) -f absyn.k ...` rule runs as a bare
  # "-f: command not found". Check both here so either one is named up
  # front instead of failing deep in the build. gcc is a hard dependency
  # too: src/Makefile.in hardcodes CC=gcc, ignoring configure's own
  # compiler detection.
  #
  # Collect every missing tool in one pass rather than failing on the
  # first found: a user missing two tools who only ever hears about one
  # has to install-and-retry twice for no reason.
  MISSING_TOOLS=""
  for tool in git make gcc bison flex; do
    command -v "$tool" >/dev/null 2>&1 || MISSING_TOOLS="$MISSING_TOOLS $tool"
  done
  # configure.ac's AC_PATH_PROG(CPP, cpp, ..., $PATH:/lib:/usr/lib) searches
  # /lib and /usr/lib in addition to $PATH and AC_MSG_ERROR-aborts outright
  # if none of the three has it -- a bare `command -v cpp` would false-
  # negative on a system where cpp sits only in one of those two extra
  # directories.
  if ! command -v cpp >/dev/null 2>&1 && [ ! -x /lib/cpp ] && [ ! -x /usr/lib/cpp ]; then
    MISSING_TOOLS="$MISSING_TOOLS cpp"
  fi
  # configure.ac's AC_PROG_AWK accepts gawk, mawk, nawk, or plain awk — not
  # gawk specifically. Debian/Ubuntu ship mawk by default and macOS ships BSD
  # awk; requiring gawk by name would abort the preflight on a machine that
  # would build fuzz fine. Same four-way check as setup.md's.
  if ! command -v gawk >/dev/null 2>&1 && ! command -v mawk >/dev/null 2>&1 \
     && ! command -v nawk >/dev/null 2>&1 && ! command -v awk >/dev/null 2>&1; then
    MISSING_TOOLS="$MISSING_TOOLS awk"
  fi
  if [ -n "$MISSING_TOOLS" ]; then
    echo "  ! missing required tools:$MISSING_TOOLS -- cannot build fuzz from source" >&2
    return 1
  fi

  # Both early-return paths above (already-installed, missing-tools) exit
  # before this point -- so the banner only fires once a build is genuinely
  # about to happen, never ahead of "already installed" or an abort that
  # never touches git/make at all.
  info "Installing fuzz (compiling from source)..."

  FUZZ_BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/z-spec-fuzz-build.XXXXXXXX")" || {
    echo "  ! could not create a scratch build directory for fuzz" >&2
    return 1
  }
  # mktemp prints the path as $TMPDIR spells it, so a relative TMPDIR gives
  # a relative path -- one that stops naming the scratch directory once the
  # cd below moves into it, leaving the EXIT trap's rm -rf to remove
  # nothing. It is made absolute before the trap or the cd can use it.
  # CDPATH is emptied for this cd: a relative path found through a CDPATH
  # entry makes cd print the new directory to stdout, which this capture
  # would take as a second line of the path. -P takes the physical
  # directory, as pwd -P does; -- keeps a TMPDIR that starts with - from
  # being read as an option. CDPATH='' rather than a bare CDPATH=, which
  # is the same assignment but draws lint warning SC1007.
  FUZZ_BUILD_DIR_ABS="$(CDPATH='' cd -P -- "$FUZZ_BUILD_DIR" && pwd -P)" || {
    echo "  ! could not resolve the scratch build directory $FUZZ_BUILD_DIR" >&2
    rm -rf "$FUZZ_BUILD_DIR"
    return 1
  }
  FUZZ_BUILD_DIR="$FUZZ_BUILD_DIR_ABS"
  # The clone is pure build scratch -- nothing in it is the install, which
  # lands under $FUZZ_HOME via `make install` below. Remove it on every exit
  # path, success or failure, so a curl | sh run never leaves a source tree
  # behind either way -- the same cleanup-after-verify discipline as
  # install_probcli's own rm -f "$ARCHIVE", just via a trap because this
  # scratch dir accumulates across several steps instead of one download.
  # Capture the real exit status before cleanup runs, then re-assert it
  # explicitly: an EXIT trap's own last command becomes the function's final
  # reported status otherwise, so a cleanup failure (read-only scratch fs, an
  # immutable file, an NFS staleness error) would overwrite a genuinely
  # successful build/install/verify with failure.
  # ec is assigned by this very trap ($? captured before cleanup runs); the
  # static analyzer's trap-string parser does not see the assignment.
  # shellcheck disable=SC2154
  trap 'ec=$?; rm -rf "$FUZZ_BUILD_DIR" 2>/dev/null || echo "  ! could not remove scratch dir $FUZZ_BUILD_DIR" >&2; exit $ec' EXIT

  git clone --quiet "$FUZZ_REPO" "$FUZZ_BUILD_DIR" || {
    echo "  ! could not clone $FUZZ_REPO -- check network access" >&2
    return 1
  }
  cd "$FUZZ_BUILD_DIR" || {
    echo "  ! could not cd into $FUZZ_BUILD_DIR" >&2
    return 1
  }
  git checkout --quiet "$FUZZ_REF" || {
    echo "  ! could not check out pinned commit $FUZZ_REF" >&2
    return 1
  }

  # --prefix="$FUZZ_HOME" is the whole fix for z-spec-5te: fuzz's own
  # Makefile.in derives bindir/datadir from autoconf's standard prefix
  # variable, which defaults to root-owned /usr/local only when configure
  # runs with none. Passed explicitly, configure/make/make install below
  # need no sudo anywhere -- everything lands under $FUZZ_HOME.
  ./configure --prefix="$FUZZ_HOME" || {
    echo "  ! ./configure --prefix=$FUZZ_HOME failed -- see the output above" >&2
    return 1
  }
  # CFLAGS gets -std=gnu17 appended (a caller's CFLAGS survive in front):
  # fuzz.h does `typedef int bool;`, which is a hard error once the compiler
  # defaults to -std=c23, where bool is a keyword (gcc 15, GitHub's
  # ubuntu-latest). gnu17 is accepted by gcc >= 8 and by Apple clang. It is
  # passed to make, not configure: fuzz's Makefile.in hardcodes CC=gcc and
  # never substitutes CFLAGS, so configure would silently drop it.
  make CFLAGS="${CFLAGS:-} -std=gnu17" || {
    echo "  ! make failed -- see the build output above" >&2
    return 1
  }

  # Makefile.in creates $(TEXDIR)/$(MFDIR) via `install -d` but NOT
  # $(bindir)/$(libdir) -- and `install -c SRC DEST` with a non-existent
  # DEST does not fail, it silently creates DEST as a regular FILE. On a
  # fresh account with no prior $FUZZ_HOME/{bin,lib}, that turns the fuzz
  # binary and its data files into files sitting where a directory should
  # be, and every subsequent install (probcli, a later fuzz rebuild) then
  # fails in ways that look unrelated to this one. Create both ourselves,
  # the same discipline as install_probcli's own `mkdir -p "$PROB_HOME"`.
  mkdir -p "$FUZZ_HOME/bin" "$FUZZ_HOME/lib" || {
    echo "  ! could not create $FUZZ_HOME/bin and $FUZZ_HOME/lib" >&2
    return 1
  }

  make install || {
    echo "  ! make install failed -- see the output above" >&2
    return 1
  }

  test -x "$FUZZ_HOME/bin/fuzz" || {
    echo "  ! make install reported success but there is no executable" >&2
    echo "    fuzz at $FUZZ_HOME/bin/fuzz -- the build layout is not what" >&2
    echo "    this script expects" >&2
    return 1
  }

  # -Dv is a genuine liveness probe, not just an executable-bit check: it
  # only exits 0 when fuzz can load its own prelude, so a build that
  # produced an executable but landed in a corrupted prefix (e.g. the
  # bindir/libdir bug above, had the mkdir -p above been missing) still
  # fails here. A usage-banner probe on an unrecognised flag cannot tell
  # that apart from a working install -- it prints the banner and exits
  # nonzero either way. < /dev/null: -Dv reads stdin when given no file
  # argument.
  FUZZ_PROBE_OUT="$("$FUZZ_HOME/bin/fuzz" -Dv < /dev/null 2>&1)" || {
    echo "  ! $FUZZ_HOME/bin/fuzz is installed but would not run:" >&2
    printf '%s\n' "$FUZZ_PROBE_OUT" | printable | while IFS= read -r line; do echo "    $line" >&2; done
    return 1
  }

  # `make install` also drops fuzz.sty and the Metafont sources under
  # $datadir/texmf/tex/latex and .../fonts/source/public/oxsz -- a path
  # kpsewhich does not search by default (verified empirically: with only
  # that install done, `kpsewhich fuzz.sty` still misses it). TEXMFHOME is
  # the one texmf tree every TeX Live/MacTeX install both defines and
  # treats as writable with no sudo, so copy the same two file groups there
  # directly and refresh that tree's own filename database. fuzz itself
  # does not read fuzz.sty -- only pdflatex compiling a spec to PDF does --
  # so a machine with no TeX distribution at all (no kpsewhich) skips this
  # with a warning, never a failure of the fuzz install itself.
  if command -v kpsewhich >/dev/null 2>&1; then
    TEXMFHOME_DIR="$(kpsewhich -var-value TEXMFHOME)" || TEXMFHOME_DIR=""
    # Capture the real mkdir failure (permission denied, disk full,
    # path-exists-as-a-file) instead of discarding it to /dev/null -- same
    # capture-then-conditionally-print discipline as CHMOD_ERR above, so the
    # failure message below names the actual OS error instead of only "could
    # not create".
    MKDIR_TEXMF_OK=0
    MKDIR_TEXMF_ERR=""
    if [ -n "$TEXMFHOME_DIR" ]; then
      MKDIR_TEXMF_ERR="$(mkdir -p "$TEXMFHOME_DIR/tex/latex" "$TEXMFHOME_DIR/fonts/source/public/oxsz" 2>&1)" && MKDIR_TEXMF_OK=1
    fi
    if [ -n "$TEXMFHOME_DIR" ] && [ "$MKDIR_TEXMF_OK" = "1" ]; then
      # A failed copy here degrades to the warnings below, same as a failed
      # mkdir above -- fuzz.sty and the .mf sources are a convenience for
      # pdflatex, never a reason to report the fuzz binary itself (already
      # verified above) as failed to install. Each copy's own exit status is
      # captured, not discarded, so the message below attributes a failure
      # to the copy that actually failed rather than to kpsewhich/mktexlsr,
      # which only observe the result afterward.
      CP_STY_OK=1
      cp "$FUZZ_BUILD_DIR/tex/fuzz.sty" "$TEXMFHOME_DIR/tex/latex/" 2>/dev/null || CP_STY_OK=0
      CP_MF_OK=1
      cp "$FUZZ_BUILD_DIR"/tex/*.mf "$TEXMFHOME_DIR/fonts/source/public/oxsz/" 2>/dev/null || CP_MF_OK=0
      # Capture mktexlsr's real exit status and stderr instead of discarding
      # both with `|| true` -- same capture-then-conditionally-print
      # discipline as MKDIR_TEXMF_ERR above. Without this, a genuine
      # mktexlsr failure (read-only or full TEXMFHOME, an NFS staleness
      # error) is indistinguishable from mktexlsr succeeding and kpsewhich
      # simply not finding the file, so the message below would name only
      # the symptom and never the one fact -- mktexlsr itself failed --
      # that tells the user how to actually fix it. An absent mktexlsr is a
      # third, distinct cause from either of those -- name it explicitly
      # instead of leaving MKTEXLSR_OK=1 and letting a later kpsewhich
      # failure blame "mktexlsr failed" for a command that never ran.
      MKTEXLSR_OK=1
      MKTEXLSR_ERR=""
      MKTEXLSR_MISSING=0
      if command -v mktexlsr >/dev/null 2>&1; then
        MKTEXLSR_ERR="$(mktexlsr "$TEXMFHOME_DIR" 2>&1)" || MKTEXLSR_OK=0
      else
        MKTEXLSR_OK=0
        MKTEXLSR_MISSING=1
      fi
      if [ "$CP_STY_OK" = "0" ]; then
        echo "  ! could not copy fuzz.sty into $TEXMFHOME_DIR -- pdflatex" >&2
        echo "    will not compile a spec to PDF; /z-spec:check is unaffected" >&2
      elif kpsewhich fuzz.sty >/dev/null 2>&1; then
        echo "  ✓ fuzz.sty $(kpsewhich fuzz.sty)"
      elif [ "$MKTEXLSR_MISSING" = "1" ]; then
        echo "  ! mktexlsr not found -- fuzz.sty was copied to" >&2
        echo "    $TEXMFHOME_DIR, but kpsewhich will not find it until" >&2
        echo "    mktexlsr is installed and run on that directory by hand." >&2
        echo "    /z-spec:check is unaffected" >&2
      elif [ "$MKTEXLSR_OK" = "0" ]; then
        echo "  ! mktexlsr failed to rebuild the file database for" >&2
        echo "    $TEXMFHOME_DIR -- fuzz.sty was copied there, but kpsewhich" >&2
        echo "    may not find it until this succeeds; re-run mktexlsr on" >&2
        echo "    that directory by hand. /z-spec:check is unaffected" >&2
        if [ -n "$MKTEXLSR_ERR" ]; then
          printf '%s\n' "$MKTEXLSR_ERR" | while IFS= read -r line; do echo "    ($line)" >&2; done
        fi
      else
        echo "  ! fuzz.sty was copied to $TEXMFHOME_DIR but kpsewhich still" >&2
        echo "    cannot find it -- pdflatex will not compile a spec to PDF," >&2
        echo "    but /z-spec:check (fuzz type-checking) is unaffected" >&2
      fi
      # kpsewhich fuzz.sty says nothing about whether the .mf (Metafont)
      # glyph sources landed -- verify at least one file is actually there
      # instead of inferring it from an unrelated check.
      if [ "$CP_MF_OK" = "0" ]; then
        echo "  ! could not copy the fuzz Metafont (.mf) sources into" >&2
        echo "    $TEXMFHOME_DIR -- pdflatex will not render the oxsz font;" >&2
        echo "    /z-spec:check (fuzz type-checking) is unaffected" >&2
      elif [ -n "$(find "$TEXMFHOME_DIR/fonts/source/public/oxsz" -name '*.mf' 2>/dev/null | head -n 1)" ]; then
        echo "  ✓ fuzz Metafont sources $TEXMFHOME_DIR/fonts/source/public/oxsz"
      else
        echo "  ! the fuzz Metafont (.mf) sources were copied to" >&2
        echo "    $TEXMFHOME_DIR but none can be found there -- pdflatex" >&2
        echo "    will not render the oxsz font; /z-spec:check is unaffected" >&2
      fi
    else
      echo "  ! could not resolve or create a TEXMFHOME tree -- fuzz.sty" >&2
      echo "    will not be on the TeX path; /z-spec:check (fuzz" >&2
      echo "    type-checking) is unaffected" >&2
      if [ -n "$TEXMFHOME_DIR" ] && [ -n "$MKDIR_TEXMF_ERR" ]; then
        printf '%s\n' "$MKDIR_TEXMF_ERR" | while IFS= read -r line; do echo "    ($line)" >&2; done
      fi
    fi
  else
    echo "  ! no TeX distribution found (kpsewhich absent) -- fuzz.sty was" >&2
    echo "    not installed; /z-spec:check (fuzz type-checking) is unaffected" >&2
  fi

  echo "  ✓ fuzz $FUZZ_HOME/bin/fuzz"
)

# The "Installing fuzz..." banner lives inside install_fuzz() itself, after
# its already-installed and missing-tools early returns -- not here -- so it
# never precedes a "✓ fuzz ... (already installed)" line with a claim that a
# build is about to happen when it is not.
#
# The outcome does not need to be captured for later branching: the PATH
# refresh further down guarantees $HOME/.local/bin is on PATH before the
# resolve_fuzz_path() call that reports fuzz's final status runs, so a
# successful build (which always lands at $FUZZ_HOME/bin/fuzz =
# $HOME/.local/bin/fuzz) is guaranteed to resolve there -- there is no
# "build succeeded but isn't on PATH yet" case left to distinguish from
# "build failed" once PATH already carries that directory.
# Under --fuzz-only, Steps 1-4 are skipped entirely, so nothing has put
# $HOME/.local/bin on PATH yet -- install_fuzz()'s own "already installed"
# check resolves fuzz via $FUZZ/PATH (same precedence as resolve_fuzz_path),
# and would miss a genuinely-already-installed fuzz there, triggering a
# needless rebuild. The normal flow doesn't need this: Step 2 (uv) or
# Step 4 (CLI) already refreshes PATH by the time install_fuzz runs.
if [ "$FUZZ_ONLY_REQUESTED" = "1" ]; then
  case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
  esac
fi

FUZZ_INSTALL_OK=1
run_errexit install_fuzz
[ "$RUN_ERREXIT_RC" = 0 ] || { FUZZ_INSTALL_OK=0; warn "fuzz install failed -- see the error above"; }

# --fuzz-only wants a hard failure, not the soft warn above: the CLI and
# probcli steps were skipped entirely for this mode, so a failed fuzz build
# means the whole invocation accomplished nothing -- exactly the case a CI
# job needs to see as red, not green-with-a-warning.
if [ "$FUZZ_ONLY_REQUESTED" = "1" ]; then
  [ "$FUZZ_INSTALL_OK" = "1" ] || fail "fuzz install failed -- see the error above (--fuzz-only)"
  ok "fuzz ready ($(resolve_fuzz_path))"
  exit 0
fi

# The pointer to /z-spec:setup only makes sense when the plugin is
# installed; a CLI-only install has no slash commands to run, and no local
# checkout of this repo either -- a repo-relative path like
# plugin/commands/setup.md would not exist on a machine that only ran
# curl | sh. Point at the public GitHub blob view instead, reachable from
# any browser with no clone required.
SETUP_DOC_URL="https://github.com/punt-labs/z-spec/blob/main/plugin/commands/setup.md"
if [ "$SKIP_PLUGIN" = "0" ]; then
  PROBCLI_SETUP_HINT="or install by hand: /z-spec:setup probcli"
  FUZZ_SETUP_HINT="see /z-spec:setup fuzz"
else
  PROBCLI_SETUP_HINT="see 'Choosing a version' at $SETUP_DOC_URL for the manual steps"
  FUZZ_SETUP_HINT="see $SETUP_DOC_URL for the manual build steps (no plugin installed to run /z-spec:setup)"
fi

# HAVE_PROBCLI is not install_probcli's return code: that function only ever
# manages $PROB_HOME. What matters is what the engine will actually resolve
# to (resolve_probcli_path, same precedence as resolve_probcli() in
# src/punt_zspec/adapters/tools/prob.py) and whether that binary is genuinely 1.15.1 -- a
# stale or wrong-version probcli earlier on PATH would otherwise pass this
# check while every command that shells out to probcli finds the wrong one.
#
# PROBCLI_STATUS distinguishes the outcomes the final summary needs to tell
# apart: nothing resolves at all ("absent"); something resolves but will
# not execute ("not-executable" -- a permissions/quarantine problem, not a
# missing install); something resolves and is executable but fails to run
# ("wont-run" -- missing Tcl/Tk, a broken binary); or something resolves,
# runs, and is the wrong version ("wrong-version" -- a stale install
# shadowing the pinned one, not an absent one) -- plus "ok" for success.
# Collapsing any two of the failure cases into "not found" sends the
# reader after the wrong fix.
#
# Both the not-executable and wrong-version cases can have the same actual
# fix: install_probcli() already put a genuinely-correct probcli at
# $PROB_HOME, and $RESOLVED_PROBCLI is just shadowing it via $PROBCLI or an
# earlier PATH entry. Name that fix only when it is genuinely true, not a
# guess -- $PROB_HOME/probcli must exist, be a different file than the one
# that just failed, and actually be $PROB_VERSION.
warn_if_home_probcli_is_the_fix() {
  if [ -x "$PROB_HOME/probcli" ] && [ "$PROB_HOME/probcli" != "$RESOLVED_PROBCLI" ]; then
    HOME_PROB_OUT="$("$PROB_HOME/probcli" -version 2>&1)" || HOME_PROB_OUT=""
    HOME_PROB_VER="$(printf '%s\n' "$HOME_PROB_OUT" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)"
    if [ "$HOME_PROB_VER" = "$PROB_VERSION" ]; then
      warn "The correct $PROB_VERSION is at $PROB_HOME/probcli. Fix with:"
      warn "  export PROBCLI=\"$PROB_HOME/probcli\""
    fi
  fi
}

HAVE_PROBCLI=0
PROBCLI_STATUS="absent"
RESOLVED_PROBCLI="$(resolve_probcli_path)" || RESOLVED_PROBCLI=""
if [ -z "$RESOLVED_PROBCLI" ]; then
  warn "probcli not found -- most z-spec commands need it. Re-run this"
  warn "installer, $PROBCLI_SETUP_HINT"
elif [ ! -x "$RESOLVED_PROBCLI" ]; then
  PROBCLI_STATUS="not-executable"
  warn "probcli resolves to $RESOLVED_PROBCLI, but it is not executable"
  warn "(permissions, or macOS quarantine) -- $PROBCLI_SETUP_HINT"
  warn_if_home_probcli_is_the_fix
else
  # Two distinct failures, same split setup.md already makes: it will not
  # run at all (missing Tcl/Tk, quarantine, a broken binary), or it runs and
  # prints the wrong version. Collapsing "would not run" into "wrong
  # version: unreadable" hides the actual error and points at the wrong fix
  # (pin/export vs. Tcl/Tk or quarantine).
  if ! RESOLVED_PROBCLI_OUT="$("$RESOLVED_PROBCLI" -version 2>&1)"; then
    PROBCLI_STATUS="wont-run"
    warn "probcli resolves to $RESOLVED_PROBCLI, but it would not run:"
    printf '%s\n' "$RESOLVED_PROBCLI_OUT" | printable | while IFS= read -r line; do warn "  $line"; done
    warn "Missing Tcl/Tk libraries and macOS quarantine are the usual causes."
  elif RESOLVED_PROBCLI_VER="$(printf '%s\n' "$RESOLVED_PROBCLI_OUT" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)" && [ "$RESOLVED_PROBCLI_VER" = "$PROB_VERSION" ]; then
    HAVE_PROBCLI=1
    PROBCLI_STATUS="ok"
    ok "probcli $RESOLVED_PROBCLI ($PROB_VERSION)"
  else
    PROBCLI_STATUS="wrong-version"
    warn "probcli resolves to $RESOLVED_PROBCLI, version ${RESOLVED_PROBCLI_VER:-unreadable}"
    warn "-- not $PROB_VERSION. That is what every z-spec command will use."
    warn_if_home_probcli_is_the_fix
  fi
fi

# Same resolution order as resolve_fuzz(): $FUZZ then PATH, no conventional
# fallback -- unlike probcli's $PROB_HOME, so a successful install_fuzz
# above is invisible here unless $HOME/.local/bin is actually on PATH in
# this shell. install_fuzz runs in a subshell, so any PATH change it made
# would not reach here; refresh PATH explicitly, same discipline as the uv
# and CLI installs above -- but only if it is not already there, since this
# is the third such refresh (after the uv and CLI install steps).
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) export PATH="$HOME/.local/bin:$PATH" ;;
esac

# fuzz has no -version flag specifically, but it does have a
# version-reporting one, -Dv, which only exits 0 when fuzz can genuinely
# load its own prelude -- the same liveness probe used inside install_fuzz
# above, so a corrupted install (e.g. the bindir/libdir bug) is caught
# here too, not just masked by "resolves and is executable". < /dev/null:
# -Dv reads stdin when given no file argument, and $RESOLVED_FUZZ could
# name anything on PATH, not necessarily fuzz.
HAVE_FUZZ=0
FUZZ_STATUS="absent"
RESOLVED_FUZZ="$(resolve_fuzz_path)" || RESOLVED_FUZZ=""
if [ -z "$RESOLVED_FUZZ" ]; then
  warn "fuzz not found -- type-checking (/z-spec:check) needs it"
  warn "the automatic fuzz build above did not succeed;"
  warn "$FUZZ_SETUP_HINT"
elif [ ! -x "$RESOLVED_FUZZ" ]; then
  FUZZ_STATUS="not-executable"
  warn "fuzz resolves to $RESOLVED_FUZZ, but it is not executable"
  warn "(permissions, or macOS quarantine) -- $FUZZ_SETUP_HINT"
else
  if FUZZ_PROBE_OUT="$("$RESOLVED_FUZZ" -Dv < /dev/null 2>&1)"; then
    HAVE_FUZZ=1
    FUZZ_STATUS="ok"
    ok "fuzz $RESOLVED_FUZZ"
  else
    FUZZ_STATUS="wont-run"
    warn "fuzz resolves to $RESOLVED_FUZZ, but it would not run:"
    printf '%s\n' "$FUZZ_PROBE_OUT" | printable | while IFS= read -r line; do warn "  $line"; done
  fi
fi

if [ "$SKIP_PLUGIN" = "0" ]; then
  # --- Step 5: Register marketplace ---

  info "Registering Punt Labs marketplace..."

  if claude plugin marketplace list < /dev/null | grep -q "$MARKETPLACE_NAME"; then
    ok "marketplace already registered"
    claude plugin marketplace update "$MARKETPLACE_NAME" < /dev/null || warn "marketplace refresh failed; continuing with cached version"
  else
    claude plugin marketplace add "$MARKETPLACE_REPO" < /dev/null || fail "Failed to register marketplace"
    ok "marketplace registered"
  fi

  # --- Step 6: SSH fallback for plugin install ---

  # claude plugin install clones via SSH (git@github.com:...).
  # Users without SSH keys need an HTTPS fallback.
  NEED_HTTPS_REWRITE=0
  cleanup_https_rewrite() {
    if [ "$NEED_HTTPS_REWRITE" = "1" ]; then
      git config --global --unset url."https://github.com/".insteadOf '^git@github\.com:$' 2>/dev/null || warn "could not remove temporary git HTTPS rewrite; undo manually with: git config --global --unset url.\"https://github.com/\".insteadOf"
      NEED_HTTPS_REWRITE=0
    fi
  }
  trap cleanup_https_rewrite EXIT INT TERM

  if ! ssh -n -o StrictHostKeyChecking=accept-new -o BatchMode=yes -o ConnectTimeout=5 -T git@github.com 2>&1 | grep -q "successfully authenticated"; then
    warn "SSH auth to GitHub unavailable, using HTTPS fallback"
    git config --global --add url."https://github.com/".insteadOf "git@github.com:"
    NEED_HTTPS_REWRITE=1
  fi

  # --- Step 7: Install plugin ---

  info "Installing $PLUGIN_NAME plugin..."

  # The standard ordering is marketplace refresh -> uninstall -> install:
  # `claude plugin install` short-circuits when the plugin is already
  # present, so without the uninstall a rerun never flips the active
  # version. Detect installed state first rather than uninstalling blind --
  # a fresh machine skips the step entirely, and on an upgrade a REAL
  # uninstall failure must abort loudly: letting it pass would leave the
  # short-circuiting install reporting success while the user stays pinned
  # to the old version with no signal.
  # Capture the list's own exit status: piping straight into grep would
  # read a failed `claude plugin list` as "not installed", skip the
  # uninstall, and recreate the pinned-old-version case this block exists
  # to prevent.
  if ! PLUGIN_LIST="$(claude plugin list < /dev/null 2>&1)"; then
    cleanup_https_rewrite
    warn "could not query installed plugins:"
    printf '%s\n' "$PLUGIN_LIST" | while IFS= read -r line; do warn "  $line"; done
    fail "Failed to list installed plugins"
  fi
  if printf '%s\n' "$PLUGIN_LIST" | grep -q "$PLUGIN_NAME@$MARKETPLACE_NAME"; then
    if ! claude plugin uninstall "${PLUGIN_NAME}@${MARKETPLACE_NAME}" < /dev/null; then
      cleanup_https_rewrite
      warn "could not uninstall the existing $PLUGIN_NAME plugin -- the"
      warn "reinstall below would silently keep the old version. Manual"
      warn "remediation:"
      warn "  claude plugin uninstall ${PLUGIN_NAME}@${MARKETPLACE_NAME}"
      warn "then re-run this installer. If that also fails, remove the"
      warn "plugin's directory under ~/.claude/plugins/cache/ and re-run."
      fail "Failed to uninstall the existing $PLUGIN_NAME plugin"
    fi
    ok "existing $PLUGIN_NAME plugin uninstalled"
  fi
  if ! claude plugin install "${PLUGIN_NAME}@${MARKETPLACE_NAME}" < /dev/null; then
    cleanup_https_rewrite
    fail "Failed to install $PLUGIN_NAME"
  fi
  if ! claude plugin list < /dev/null | grep -q "$PLUGIN_NAME@$MARKETPLACE_NAME"; then
    cleanup_https_rewrite
    fail "$PLUGIN_NAME install reported success but plugin not found"
  fi
  ok "$PLUGIN_NAME plugin installed"

  cleanup_https_rewrite
else
  info "Skipping plugin install (CLI-only mode)"
fi

# --- Step 8: Verify ---

info "Verifying installation..."
printf '\n'
"$BINARY" doctor || true
printf '\n'

# --- Done ---

# "Ready" means the toolchain actually works, not just that the CLI/plugin
# steps completed -- claiming otherwise is the exact bug this step exists to
# stop. HAVE_PROBCLI/HAVE_FUZZ reflect what was actually verified above, not
# what the installer attempted.
if [ "$HAVE_PROBCLI" = "1" ] && [ "$HAVE_FUZZ" = "1" ]; then
  READY=1
else
  READY=0
fi

if [ "$SKIP_PLUGIN" = "1" ]; then
  if [ "$READY" = "1" ]; then
    printf '%b%b%s CLI installed and ready (CLI-only mode — Claude Code plugin skipped)%b\n\n' "$GREEN" "$BOLD" "$BINARY" "$NC"
  else
    printf '%b%b%s CLI installed, but not fully ready (CLI-only mode — Claude Code plugin skipped)%b\n\n' "$YELLOW" "$BOLD" "$BINARY" "$NC"
  fi
  printf 'The z-spec CLI and its MCP server ("%s mcp") are installed.\n' "$BINARY"
  if [ "$READY" != "1" ]; then
    printf 'Run "%s doctor" to see what is still missing.\n' "$BINARY"
  fi
  printf 'To get started:\n\n'
  printf '  %s doctor                 # check fuzz/probcli availability\n' "$BINARY"
  # Only suggest commands that will actually run -- the warnings above
  # already said if fuzz/probcli are missing, and pointing the reader at a
  # command that fails immediately after saying so is the same "reports one
  # thing, does another" failure this whole change exists to close.
  if [ "$HAVE_FUZZ" = "1" ]; then
    printf '  %s check <spec.tex>       # type-check a Z spec with fuzz\n' "$BINARY"
  fi
  if [ "$HAVE_PROBCLI" = "1" ]; then
    printf '  %s test <spec.tex>        # animate and model-check with probcli\n' "$BINARY"
  fi
  if [ "$HAVE_FUZZ" != "1" ] && [ "$HAVE_PROBCLI" != "1" ]; then
    printf '  (check/test need fuzz/probcli -- see the warnings above)\n'
  fi
  printf '\n'
  printf '%s\n' 'To add the Claude Code plugin later, re-run the installer without' \
    '--no-plugin (and with ZSPEC_NO_PLUGIN unset). The plugin requires the' \
    'claude CLI and git to be installed.'
  printf '\n'
elif [ "$READY" = "1" ]; then
  printf '%b%b%s is ready!%b\n\n' "$GREEN" "$BOLD" "$PLUGIN_NAME" "$NC"
  printf 'Restart Claude Code, then type /z-spec:help to get started.\n\n'
else
  printf '%b%b%s plugin installed, but the toolchain is incomplete%b\n\n' "$YELLOW" "$BOLD" "$PLUGIN_NAME" "$NC"
  printf 'Restart Claude Code, then run "%s doctor" (or /z-spec:doctor) to see what\n' "$BINARY"
  printf 'is still missing, and /z-spec:setup to install it.\n\n'
  # Only claim a command outright "works" or "does not work" when the status
  # is unambiguous (ok, or genuinely absent). "wrong-version" and
  # "not-executable" both mean a probcli/fuzz DOES resolve and (for
  # wrong-version) DOES run -- just not correctly -- which is a different
  # claim than "not available", and conflating them was the exact finding
  # this rewrite closes. The specific reason is already in the warning
  # printed above; this summary states only what is unambiguous.
  if [ "$PROBCLI_STATUS" = "absent" ] && [ "$FUZZ_STATUS" = "absent" ]; then
    printf 'Neither probcli nor fuzz is available: no z-spec command that touches a\n'
    printf 'spec will work yet.\n\n'
  elif [ "$PROBCLI_STATUS" = "absent" ] && [ "$FUZZ_STATUS" = "ok" ]; then
    printf 'fuzz is available, probcli is not: /z-spec:check (type-checking) works,\n'
    printf 'but /z-spec:test, model2code, code2model, oracle, and animation do not.\n\n'
  elif [ "$PROBCLI_STATUS" = "ok" ] && [ "$FUZZ_STATUS" = "absent" ]; then
    printf 'probcli is available, fuzz is not: model-checking and animation work,\n'
    printf 'but /z-spec:check (type-checking) does not.\n\n'
  else
    printf 'probcli or fuzz resolves to something that will not run correctly (see\n'
    printf 'the warning above naming which one and why) rather than being absent --\n'
    printf 'fixing that, not reinstalling from scratch, is what unblocks it.\n\n'
  fi
fi
