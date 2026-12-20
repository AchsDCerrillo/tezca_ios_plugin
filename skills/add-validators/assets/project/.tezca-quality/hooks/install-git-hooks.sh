#!/bin/sh
# Opt-in installer for the Tezca git hooks (pre-commit: quick on staged files; pre-push: check).
# - Installs into the hooks directory git actually uses (`git rev-parse --git-path hooks`), so it
#   respects core.hooksPath and worktrees without changing that setting.
# - An existing hook that isn't ours is kept as <hook>.pre-tezca and runs first (chained).
# - Hook managers (husky, lefthook, pre-commit.com) own their directory: we print instructions
#   instead of touching it.
# Usage: .tezca-quality/hooks/install-git-hooks.sh [--uninstall] [--dry-run]
set -eu
root=$(git rev-parse --show-toplevel)
src="$root/.tezca-quality/hooks/git"
hooks=$(cd "$root" && git rev-parse --git-path hooks)
case "$hooks" in /*) ;; *) hooks="$root/$hooks" ;; esac
mode=install; dry=0
for arg in "$@"; do
  case "$arg" in
    --uninstall) mode=uninstall ;;
    --dry-run) dry=1 ;;
    *) echo "unknown option $arg" >&2; exit 3 ;;
  esac
done
doit() { if [ "$dry" = 1 ]; then echo "[dry-run] $*"; else "$@"; fi; }
managed_by_tool() {
  case "$hooks" in *.husky*|*lefthook*) return 0 ;; esac
  [ -f "$root/.pre-commit-config.yaml" ] && grep -q "pre-commit" "$hooks/pre-commit" 2>/dev/null && return 0
  return 1
}
if managed_by_tool; then
  echo "Hooks in $hooks are managed by a hook manager. Add these commands to it instead:"
  echo "  pre-commit: ./quality quick --staged"
  echo "  pre-push:   ./quality check"
  exit 0
fi
doit mkdir -p "$hooks"
for h in pre-commit pre-push; do
  dest="$hooks/$h"
  if [ "$mode" = uninstall ]; then
    if [ -f "$dest" ] && grep -q "tezca-quality-hook" "$dest"; then
      doit rm -f "$dest"
      [ -f "$dest.pre-tezca" ] && doit mv "$dest.pre-tezca" "$dest"
      echo "removed $h"
    fi
    continue
  fi
  if [ -f "$dest" ] && ! grep -q "tezca-quality-hook" "$dest"; then
    if [ -e "$dest.pre-tezca" ]; then
      echo "$dest.pre-tezca already exists; resolve it by hand" >&2; exit 1
    fi
    doit mv "$dest" "$dest.pre-tezca"
    echo "kept your existing $h as $h.pre-tezca (runs first)"
  fi
  doit cp "$src/$h" "$dest"
  doit chmod +x "$dest"
  echo "installed $h -> $dest"
done
