#!/usr/bin/env bash
set -euo pipefail

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"

PROFILE=""
OVERLAY=""
AGENTS=""
AGENTS_SET=0
INSTALL_MISE=0
DRY_RUN=0
ASSUME_YES=0

usage() {
  cat <<'EOF'
Usage: install.sh [options]

Options:
  --profile <personal|work|devcontainer>  Set dotfiles profile
  --overlay <dir>                         Attach private overlay directory
  --agents <list|all|none>                Opt-in harnesses: claude,gemini,codex, all, or none
  --install-mise                          Install mise into ~/.local/bin if missing, and pinned tools
  --skip-mise                             Skip mise installation (default)
  --dry-run                               Print actions without modifying files
  --yes                                   Non-interactive mode
  -h, --help                              Show this help
EOF
}

while [[ "$#" -gt 0 ]]; do
  case "$1" in
    --profile)
      PROFILE="${2:-}"
      [[ -n "$PROFILE" ]] || { printf 'Missing value for --profile\n' >&2; exit 2; }
      shift 2
      ;;
    --overlay)
      OVERLAY="${2:-}"
      [[ -n "$OVERLAY" ]] || { printf 'Missing value for --overlay\n' >&2; exit 2; }
      shift 2
      ;;
    --agents)
      AGENTS="${2:-}"
      [[ -n "$AGENTS" ]] || { printf 'Missing value for --agents\n' >&2; exit 2; }
      AGENTS_SET=1
      shift 2
      ;;
    --install-mise)
      INSTALL_MISE=1
      shift
      ;;
    --skip-mise)
      INSTALL_MISE=0
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --yes|-y)
      ASSUME_YES=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

# Auto-detect non-interactive or devcontainer environment
if [[ ! -t 0 ]]; then
  ASSUME_YES=1
fi
: "${ASSUME_YES}"

detect_default_profile() {
  if [[ -n "${REMOTE_CONTAINERS:-}" || -n "${CODESPACES:-}" || -n "${DEVCONTAINER:-}" || -f "/.dockerenv" ]]; then
    printf 'devcontainer\n'
  else
    printf 'personal\n'
  fi
}

if [[ -z "$PROFILE" && ! -r "${XDG_CONFIG_HOME}/dotfiles/profile" ]]; then
  PROFILE="$(detect_default_profile)"
fi

if [[ -n "$PROFILE" ]]; then
  case "$PROFILE" in
    personal|work|devcontainer) ;;
    *)
      printf 'Invalid profile "%s" (expected personal, work, or devcontainer)\n' "$PROFILE" >&2
      exit 2
      ;;
  esac
fi

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

is_shipped_version() {
  # True when installed file $1 is byte-identical to a committed version of repo file $2.
  command -v git >/dev/null 2>&1 || return 1
  blob="$(git hash-object --no-filters "$1" 2>/dev/null)" || return 1
  [[ -n "$(git -C "$DOTFILES_DIR" log -1 --format=%H --find-object="$blob" HEAD -- "${2#"${DOTFILES_DIR}/"}" 2>/dev/null)" ]]
}

install_config_file() {
  src="$1"
  dest="$2"
  dest_dir="$(dirname "$dest")"

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] install %s -> %s\n' "$src" "$dest"
    return 0
  fi

  mkdir -p "$dest_dir"

  # Already linked to exact source
  if [[ -L "$dest" && "$(readlink "$dest" 2>/dev/null || true)" == "$src" ]]; then
    return 0
  fi

  # Already identical regular file
  if [[ -f "$dest" && ! -L "$dest" ]] && cmp -s "$src" "$dest"; then
    return 0
  fi

  # Never discard an edit: unedited older versions are in git, anything else gets its own backup
  if [[ -f "$dest" && ! -L "$dest" ]] && is_shipped_version "$dest" "$src"; then
    rm -f "$dest"
  elif [[ -e "$dest" || -L "$dest" ]]; then
    bak="${dest}.bak"
    stamp="$(date +%Y%m%d-%H%M%S)"
    n=0
    while [[ -e "$bak" || -L "$bak" ]]; do
      bak="${dest}.bak.${stamp}"
      [[ "$n" -eq 0 ]] || bak="${bak}.${n}"
      n=$((n + 1))
    done
    mv "$dest" "$bak"
    printf 'Kept your edited copy: %s\n' "$bak"
  fi

  if [[ -n "${MSYSTEM:-}" ]] || ! ln -s "$src" "$dest" 2>/dev/null; then
    cp "$src" "$dest"
  fi
}

upsert_managed_block() {
  target_file="$1"
  source_line="$2"
  begin_marker="# >>> brandon-fox/dotfiles >>>"
  end_marker="# <<< brandon-fox/dotfiles <<<"

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] update managed block in %s\n' "$target_file"
    return 0
  fi

  mkdir -p "$(dirname "$target_file")"
  tmp_file="${target_file}.tmp.$$"

  if [[ -f "$target_file" ]]; then
    awk -v begin="$begin_marker" -v end="$end_marker" '
      $0 == begin { skip = 1; next }
      $0 == end { skip = 0; next }
      !skip { print }
    ' "$target_file" > "$tmp_file"
  else
    : > "$tmp_file"
  fi

  # Ensure trailing newline before appending managed block if file non-empty
  if [[ -s "$tmp_file" ]]; then
    printf '\n' >> "$tmp_file"
  fi

  {
    printf '%s\n' "$begin_marker"
    printf 'export DOTFILES_DIR="%s"\n' "$DOTFILES_DIR"
    printf '%s\n' "$source_line"
    printf '%s\n' "$end_marker"
  } >> "$tmp_file"

  mv "$tmp_file" "$target_file"
}

upsert_markdown_block_posix() {
  target_file="$1"
  body_file="$2"
  begin_marker="<!-- >>> brandon-fox/dotfiles >>> -->"
  end_marker="<!-- <<< brandon-fox/dotfiles <<< -->"

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] update agent context in %s\n' "$target_file"
    return 0
  fi

  mkdir -p "$(dirname "$target_file")"
  tmp_file="${target_file}.tmp.$$"
  if [[ -f "$target_file" ]]; then
    awk -v begin="$begin_marker" -v end="$end_marker" '
      $0 == begin { skip = 1; next }
      $0 == end { skip = 0; next }
      !skip { print }
    ' "$target_file" > "$tmp_file"
  else
    : > "$tmp_file"
  fi

  if [[ -s "$tmp_file" ]]; then
    printf '\n' >> "$tmp_file"
  fi

  {
    printf '%s\n' "$begin_marker"
    cat "$body_file"
    printf '\n%s\n' "$end_marker"
  } >> "$tmp_file"

  mv "$tmp_file" "$target_file"
}

sync_skills_dir_posix() {
  target_dir="$1"
  shift
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] sync skills -> %s\n' "$target_dir"
    return 0
  fi
  mkdir -p "$target_dir"
  for root in "$@"; do
    [[ -d "$root" ]] || continue
    for skill_dir in "${root}"/*; do
      [[ -d "$skill_dir" ]] || continue
      [[ -f "${skill_dir}/SKILL.md" ]] || continue
      name="$(basename "$skill_dir")"
      dest="${target_dir}/${name}"
      if [[ -L "$dest" ]]; then
        rm -f "$dest"
      elif [[ -e "$dest" ]]; then
        rm -rf "$dest"
      fi
      if [[ -n "${MSYSTEM:-}" ]] || ! ln -s "$skill_dir" "$dest" 2>/dev/null; then
        cp -R "$skill_dir" "$dest"
      fi
    done
  done
}

sync_agents_posix() {
  active_profile="$PROFILE"
  if [[ -z "$active_profile" && -r "${XDG_CONFIG_HOME}/dotfiles/profile" ]]; then
    active_profile="$(tr -d '[:space:]' < "${XDG_CONFIG_HOME}/dotfiles/profile")"
  fi
  [[ -n "$active_profile" ]] || active_profile="$(detect_default_profile)"

  overlay_dir="$OVERLAY"
  if [[ -z "$overlay_dir" && -d "${XDG_CONFIG_HOME}/dotfiles/overlay" ]]; then
    overlay_dir="${XDG_CONFIG_HOME}/dotfiles/overlay"
  fi

  body_tmp="$(mktemp)"
  for ctx in \
    "${DOTFILES_DIR}/context/base.md" \
    "${DOTFILES_DIR}/context/profiles/${active_profile}.md" \
    "${overlay_dir:+${overlay_dir}/context.md}" \
    "${XDG_CONFIG_HOME}/dotfiles/context.local.md"; do
    if [[ -n "$ctx" && -r "$ctx" ]]; then
      cat "$ctx" >> "$body_tmp"
      printf '\n' >> "$body_tmp"
    fi
  done

  upsert_markdown_block_posix "${XDG_CONFIG_HOME}/agents/AGENTS.md" "$body_tmp"
  skill_roots=("${DOTFILES_DIR}/skills")
  if [[ -n "$overlay_dir" && -d "${overlay_dir}/skills" ]]; then
    skill_roots+=("${overlay_dir}/skills")
  fi
  sync_skills_dir_posix "${XDG_CONFIG_HOME}/agents/skills" "${skill_roots[@]}"

  agents_list=""
  if [[ "$AGENTS_SET" -eq 1 ]]; then
    case "$AGENTS" in
      none|"") agents_list="" ;;
      all) agents_list="claude,gemini,codex" ;;
      *) agents_list="$AGENTS" ;;
    esac
    if [[ "$DRY_RUN" -eq 0 ]]; then
      printf '%s\n' "$agents_list" > "${XDG_CONFIG_HOME}/dotfiles/agents"
    fi
  elif [[ -r "${XDG_CONFIG_HOME}/dotfiles/agents" ]]; then
    agents_list="$(tr -d '[:space:]' < "${XDG_CONFIG_HOME}/dotfiles/agents")"
  fi

  if [[ -n "$agents_list" ]]; then
    while IFS= read -r item; do
      [[ -n "$item" ]] || continue
      case "$item" in
        claude)
          upsert_markdown_block_posix "${HOME}/.claude/CLAUDE.md" "$body_tmp"
          sync_skills_dir_posix "${HOME}/.claude/skills" "${skill_roots[@]}"
          ;;
        gemini)
          upsert_markdown_block_posix "${HOME}/.gemini/GEMINI.md" "$body_tmp"
          sync_skills_dir_posix "${HOME}/.gemini/skills" "${skill_roots[@]}"
          if [[ "$DRY_RUN" -eq 0 && ! -e "${HOME}/.gemini/config/skills.json" ]]; then
            mkdir -p "${HOME}/.gemini/config"
            printf '{\n  "entries": [\n    {\n      "path": "~/.config/agents/skills"\n    }\n  ]\n}\n' > "${HOME}/.gemini/config/skills.json"
          fi
          ;;
        codex)
          upsert_markdown_block_posix "${HOME}/.codex/AGENTS.md" "$body_tmp"
          sync_skills_dir_posix "${HOME}/.codex/skills" "${skill_roots[@]}"
          ;;
        *)
          rm -f "$body_tmp"
          printf 'Unknown agent harness "%s"\n' "$item" >&2
          exit 2
          ;;
      esac
    done < <(printf '%s\n' "$agents_list" | tr ',' '\n')
  fi
  rm -f "$body_tmp"
}

sync_agents() {
  py=""
  for _py_cand in python3 python; do
    if command -v "$_py_cand" >/dev/null 2>&1 && "$_py_cand" -c 'import sys' >/dev/null 2>&1; then
      py="$(command -v "$_py_cand")"
      break
    fi
  done
  unset _py_cand

  if [[ -n "$py" && -r "${DOTFILES_DIR}/scripts/sync_agents.py" ]]; then
    sync_args=(sync --dotfiles-dir "$DOTFILES_DIR")
    if [[ -n "$PROFILE" ]]; then
      sync_args+=(--profile "$PROFILE")
    fi
    if [[ -n "$OVERLAY" ]]; then
      sync_args+=(--overlay "$OVERLAY")
    fi
    if [[ "$AGENTS_SET" -eq 1 ]]; then
      sync_args+=(--agents "$AGENTS")
    fi
    if [[ "$DRY_RUN" -eq 1 ]]; then
      sync_args+=(--dry-run)
    fi
    env DOTFILES_DIR="$DOTFILES_DIR" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" "$py" "${DOTFILES_DIR}/scripts/sync_agents.py" "${sync_args[@]}" >/dev/null
    return 0
  fi

  sync_agents_posix
}

ensure_git_include() {
  gitconfig="${HOME}/.gitconfig"
  git_include="${DOTFILES_DIR}/config/git/config"

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] ensure git [include] %s in %s\n' "$git_include" "$gitconfig"
    return 0
  fi

  if [[ -f "$gitconfig" ]] && grep -Fq "$git_include" "$gitconfig"; then
    return 0
  fi

  if [[ -f "$gitconfig" && -s "$gitconfig" ]]; then
    printf '\n' >> "$gitconfig"
  fi
  {
    printf '[include]\n'
    printf '\tpath = %s\n' "$git_include"
  } >> "$gitconfig"
}

# 1. Create base XDG directories
run_cmd mkdir -p "${XDG_CONFIG_HOME}/dotfiles" "${XDG_CONFIG_HOME}/mise" "${XDG_CONFIG_HOME}/git" "${HOME}/.local/bin"

# 2. Persist profile if specified or not yet set
if [[ -n "$PROFILE" ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] write profile "%s" -> %s/dotfiles/profile\n' "$PROFILE" "$XDG_CONFIG_HOME"
  else
    printf '%s\n' "$PROFILE" > "${XDG_CONFIG_HOME}/dotfiles/profile"
  fi
fi

# 3. Link or copy managed tool configs
for mise_cfg in "${DOTFILES_DIR}/config/mise"/config*.toml; do
  [[ -f "$mise_cfg" ]] || continue
  install_config_file "$mise_cfg" "${XDG_CONFIG_HOME}/mise/$(basename "$mise_cfg")"
done
install_config_file "${DOTFILES_DIR}/config/git/ignore" "${XDG_CONFIG_HOME}/git/ignore"
install_config_file "${DOTFILES_DIR}/config/starship/starship.toml" "${XDG_CONFIG_HOME}/starship.toml"

# 4. Inject managed pointer blocks into shell rc files
# shellcheck disable=SC2016
upsert_managed_block "${HOME}/.bashrc" '[ -r "${DOTFILES_DIR}/shell/bashrc" ] && . "${DOTFILES_DIR}/shell/bashrc"'
# shellcheck disable=SC2016
upsert_managed_block "${HOME}/.bash_profile" '[ -r "${DOTFILES_DIR}/shell/bash_profile" ] && . "${DOTFILES_DIR}/shell/bash_profile"'
# shellcheck disable=SC2016
upsert_managed_block "${HOME}/.zshrc" '[ -r "${DOTFILES_DIR}/shell/zshrc" ] && . "${DOTFILES_DIR}/shell/zshrc"'

# 5. Wire gitconfig include safely
ensure_git_include

# 6. Attach private overlay if requested
if [[ -n "$OVERLAY" ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s/bin/dotfiles-overlay attach %s\n' "$DOTFILES_DIR" "$OVERLAY"
  else
    env DOTFILES_DIR="$DOTFILES_DIR" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" "${DOTFILES_DIR}/bin/dotfiles-overlay" attach "$OVERLAY"
  fi
fi

# 7. Sync canonical ~/.config/agents/ context & skills (and opt-in harnesses)
sync_agents

# 8. Optional user-space mise install & trust
if [[ "$INSTALL_MISE" -eq 1 ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    "${DOTFILES_DIR}/bin/dotfiles-mise-bootstrap" --dry-run
  else
    "${DOTFILES_DIR}/bin/dotfiles-mise-bootstrap"
  fi
fi

mise_bin=""
if command -v mise >/dev/null 2>&1; then
  mise_bin="$(command -v mise)"
elif [[ -x "${HOME}/.local/bin/mise" ]]; then
  mise_bin="${HOME}/.local/bin/mise"
fi
if [[ -n "$mise_bin" && "$DRY_RUN" -eq 0 ]]; then
  "$mise_bin" trust "$DOTFILES_DIR" >/dev/null 2>&1 || true
  if [[ "$INSTALL_MISE" -eq 1 ]]; then
    # Run from $HOME so only the global config applies, not a repo's own mise.toml
    # Same precedence as the shell: explicit flag, then environment, then the saved profile
    saved_profile="$(tr -d '[:space:]' < "${XDG_CONFIG_HOME}/dotfiles/profile")"
    tools_profile="${PROFILE:-${MISE_ENV:-${DOTFILES_PROFILE:-$saved_profile}}}"
    if ! (cd "$HOME" && MISE_ENV="$tools_profile" DOTFILES_DIR="$DOTFILES_DIR" "$mise_bin" install); then
      printf 'Configs are installed, but mise could not install every tool. Re-run: mise install\n' >&2
      exit 1
    fi
  fi
fi

printf 'Dotfiles installed from %s\n' "$DOTFILES_DIR"
printf 'Next: start a new shell or run "%s/bin/dotfiles-doctor"\n' "$DOTFILES_DIR"
