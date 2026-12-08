#!/usr/bin/env bash
# Run the A2 OpenClaw install (~/openclaw-a2, openclaw@2026.10.9) in isolation.
#
#   scripts/oc.sh <openclaw args...>      e.g. scripts/oc.sh --help
#   scripts/oc.sh --oc-dry-run [args...]  print what would run, run nothing
#
# - node comes from nvm v24.22.2 (PATH prefix only; the nvm default is not touched)
# - OPENCLAW_HOME=~/oc-a2 is set inline for this one command, never exported to the shell
# - every other OPENCLAW_* variable (STATE_DIR, CONFIG_PATH, PROFILE, ...) is removed, because they
#   take precedence over OPENCLAW_HOME and could point at another install's state
# - refuses to run if ~/oc-a2 resolves anywhere else (e.g. it is a symlink), or if the binary
#   or node are not the expected ones
set -euo pipefail

NODE_VERSION="v24.22.2"
EXPECTED_HOME="$HOME/oc-a2"
INSTALL_DIR="$HOME/openclaw-a2"
OC_BIN="$INSTALL_DIR/node_modules/.bin/openclaw"
NODE_BIN_DIR="${NVM_DIR:-$HOME/.nvm}/versions/node/$NODE_VERSION/bin"

die() { echo "oc.sh: $*" >&2; exit 2; }

# Resolve without requiring existence; must equal the literal expected path (no symlink tricks).
resolved_home="$(realpath -m -- "$EXPECTED_HOME")"
[[ "$resolved_home" == "$EXPECTED_HOME" ]] || die "OPENCLAW_HOME would resolve to '$resolved_home', not '$EXPECTED_HOME'; refusing."
[[ ! -L "$EXPECTED_HOME" ]] || die "'$EXPECTED_HOME' is a symlink; refusing."
case "$resolved_home" in
  "$HOME"/.openclaw*|"$HOME"/openclaw-pinned*) die "refusing protected path '$resolved_home'." ;;
esac

[[ -x "$NODE_BIN_DIR/node" ]] || die "node $NODE_VERSION not found at $NODE_BIN_DIR (nvm install it first)."
[[ -e "$OC_BIN" ]] || die "openclaw not installed at $OC_BIN."
oc_real="$(realpath -- "$OC_BIN")"
[[ "$oc_real" == "$INSTALL_DIR"/node_modules/* ]] || die "openclaw binary resolves outside $INSTALL_DIR: $oc_real"

# Drop every inherited OPENCLAW_* variable; set only OPENCLAW_HOME, inline.
unset_args=()
while IFS= read -r var; do unset_args+=(-u "$var"); done < <(compgen -e | grep '^OPENCLAW_' || true)
cmd=(env "${unset_args[@]}" "PATH=$NODE_BIN_DIR:$PATH" "OPENCLAW_HOME=$EXPECTED_HOME" "$OC_BIN")

if [[ "${1:-}" == "--oc-dry-run" ]]; then
  shift
  echo "node:          $NODE_BIN_DIR/node ($("$NODE_BIN_DIR/node" --version))"
  echo "openclaw:      $oc_real"
  echo "OPENCLAW_HOME: $EXPECTED_HOME (state -> $EXPECTED_HOME/.openclaw)"
  echo "removed vars:  ${unset_args[*]:-(none)}"
  echo "would run:     openclaw $*"
  exit 0
fi

mkdir -p -- "$EXPECTED_HOME"
exec "${cmd[@]}" "$@"
