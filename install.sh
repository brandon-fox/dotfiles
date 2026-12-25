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
  PROFILE="${DOTFILES_PROFILE:-$(detect_default_profile)}"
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

# Same precedence as the shell: flag, then environment, then the saved profile
ACTIVE_PROFILE="${PROFILE:-${DOTFILES_PROFILE:-}}"
if [[ -z "$ACTIVE_PROFILE" ]]; then
  ACTIVE_PROFILE="$(tr -d '[:space:]' < "${XDG_CONFIG_HOME}/dotfiles/profile")"
fi

selected_agents() {
  # One harness per line, from the flag, then the environment, then the saved choice.
  local raw=""
  if [[ "$AGENTS_SET" -eq 1 ]]; then
    raw="$AGENTS"
  elif [[ -n "${DOTFILES_AGENTS+set}" ]]; then
    raw="$DOTFILES_AGENTS"
  elif [[ -r "${XDG_CONFIG_HOME}/dotfiles/agents" ]]; then
    raw="$(cat "${XDG_CONFIG_HOME}/dotfiles/agents")"
  fi
  raw="$(printf '%s\n' "$raw" | tr '[:upper:]' '[:lower:]' | tr -s ', \n\t' '\n' | sed '/^$/d')"
  case "$raw" in
    none) ;;
    all) printf 'claude\ngemini\ncodex\n' ;;
    *) printf '%s\n' "$raw" ;;
  esac
}

AGENT_LIST="$(selected_agents)"
GEMINI_JSON="${HOME}/.gemini/config/skills.json"
AGENT_FILES=("${XDG_CONFIG_HOME}/agents/AGENTS.md")
for item in $AGENT_LIST; do
  case "$item" in
    claude) AGENT_FILES+=("${HOME}/.claude/CLAUDE.md") ;;
    gemini) AGENT_FILES+=("${HOME}/.gemini/GEMINI.md" "$GEMINI_JSON") ;;
    codex) AGENT_FILES+=("${HOME}/.codex/AGENTS.md") ;;
    *) printf 'Unknown agent harness "%s"\n' "$item" >&2; exit 2 ;;
  esac
done

RC_BEGIN="# >>> brandon-fox/dotfiles >>>"
RC_END="# <<< brandon-fox/dotfiles <<<"
MD_BEGIN="<!-- >>> brandon-fox/dotfiles >>> -->"
MD_END="<!-- <<< brandon-fox/dotfiles <<< -->"
OLD_GIT_INCLUDE="${DOTFILES_DIR}/config/git/config"

git_path() {
  # Git for Windows can't read Git Bash paths such as /c/dir from a config file.
  if [[ -n "${MSYSTEM:-}" ]]; then cygpath -m "$1"; else printf '%s\n' "$1"; fi
}
GIT_INCLUDE="$(git_path "$OLD_GIT_INCLUDE")"
RC_FILES=("${HOME}/.bashrc" "${HOME}/.bash_profile" "${HOME}/.zshrc" "${HOME}/.gitconfig")
# Markers count even with spaces or a CRLF ending around them, as in sync_agents.py
AWK_TRIM='function trim(s) { gsub(/^[ \t\r]+|[ \t\r]+$/, "", s); return s }'

TMP_WORK="$(mktemp -d)"
trap 'rm -rf "$TMP_WORK"' EXIT

has_whole_blocks() {
  # True when every begin marker $2 in file $1 is closed by an end marker $3 before the next one.
  LC_ALL=C awk -v begin="$2" -v end="$3" "$AWK_TRIM"'
    trim($0) == begin { if (open) bad = 1; open = 1 }
    trim($0) == end { if (!open) bad = 1; open = 0 }
    END { exit (bad || open) }
  ' "$1"
}

check_editable() {
  # Refuse before the first change, so a file we can't edit safely never leaves a partial install.
  local f begin end why
  for f in "${RC_FILES[@]}" "${AGENT_FILES[@]}"; do
    why=""
    if [[ -L "$f" && ! -e "$f" ]]; then
      why="is a link to a missing file"
    elif [[ -e "$f" ]]; then
      begin="$RC_BEGIN"; end="$RC_END"
      case "$f" in *.md) begin="$MD_BEGIN"; end="$MD_END" ;; esac
      if [[ ! -f "$f" || ! -r "$f" || ! -w "$f" ]]; then
        why="is not a writable file"
      elif ! has_whole_blocks "$f" "$begin" "$end"; then
        why="has a damaged dotfiles block"
      fi
    fi
    if [[ -n "$why" ]]; then
      printf '%s %s. Nothing changed.\n' "$f" "$why" >&2
      exit 1
    fi
  done
}

strip_block() {
  # Print file $1 without the block between lines $2 and $3, or the blank line added above it.
  LC_ALL=C awk -v begin="$2" -v end="$3" "$AWK_TRIM"'
    function flush() { if (held) print ""; held = 0 }
    trim($0) == begin { skip = 1; held = 0; next }
    trim($0) == end { skip = 0; next }
    skip { next }
    $0 == "" { flush(); held = 1; next }
    { flush(); print }
    END { flush() }
  ' "$1"
}

strip_git() {
  # Print ~/.gitconfig without our blocks, or the unmarked include that older installs appended.
  # git may have added someone's own include inside our section, so carry those lines over.
  LC_ALL=C awk -v begin="$RC_BEGIN" -v end="$RC_END" -v ours="	path = ${GIT_INCLUDE}" -v old="	path = ${OLD_GIT_INCLUDE}" \
    -v last="	path = \"$(git_path "${XDG_CONFIG_HOME}/git/config.local")\"" "$AWK_TRIM"'
    trim($0) == begin { skip = 1; first = 1; if (n && out[n] == "") n--; next }
    trim($0) == end { skip = 0; next }
    skip && trim($0) == "[include]" { next }
    # The first path in each block is always ours, even if the clone has moved since
    skip && (first || trim($0) == trim(last)) { first = 0; next }
    skip { extra[++e] = $0; next }
    { out[++n] = $0 }
    END {
      for (i = 1; i <= n; i++) {
        if (out[i] == ours || out[i] == old) {
          if (kept[k] == "[include]" && out[i + 1] !~ /^[ \t]+[^ \t#;]/) {
            k--
            if (k && kept[k] == "") k--
          }
        } else kept[++k] = out[i]
      }
      for (i = 1; i <= k; i++) print kept[i]
      if (e) print "[include]"
      for (i = 1; i <= e; i++) print extra[i]
    }
  ' "$1"
}

is_shipped_version() {
  # True when installed file $1 is byte-identical to a committed version of repo file $2.
  command -v git >/dev/null 2>&1 || return 1
  blob="$(git hash-object --no-filters "$1" 2>/dev/null)" || return 1
  [[ -n "$(git -C "$DOTFILES_DIR" log -1 --format=%H --find-object="$blob" HEAD -- "${2#"${DOTFILES_DIR}/"}" 2>/dev/null)" ]]
}

back_up() {
  local bak="${1}.bak" stamp n=0
  stamp="$(date +%Y%m%d-%H%M%S)"
  while [[ -e "$bak" || -L "$bak" ]]; do
    bak="${1}.bak.${stamp}"
    [[ "$n" -eq 0 ]] || bak="${bak}.${n}"
    n=$((n + 1))
  done
  mv "$1" "$bak"
  printf 'Kept your edited copy: %s\n' "$bak"
}

managed_configs() {
  # Source and destination of every config file, tab separated.
  local f
  for f in "${DOTFILES_DIR}/config/mise"/config*.toml; do
    printf '%s\t%s\n' "$f" "${XDG_CONFIG_HOME}/mise/$(basename "$f")"
  done
  printf '%s\t%s\n' "${DOTFILES_DIR}/config/git/ignore" "${XDG_CONFIG_HOME}/git/ignore"
  printf '%s\t%s\n' "${DOTFILES_DIR}/config/starship/starship.toml" "${XDG_CONFIG_HOME}/starship.toml"
}

install_config_file() {
  local src="$1" dest="$2"

  # Already linked to exact source, or already an identical regular file
  if [[ -L "$dest" && "$(readlink "$dest" 2>/dev/null || true)" == "$src" ]]; then
    return 0
  fi
  if [[ -f "$dest" && ! -L "$dest" ]] && cmp -s "$src" "$dest"; then
    return 0
  fi

  # A work machine's own config wins; everywhere else it is backed up and replaced
  if [[ "$ACTIVE_PROFILE" == work && ( -e "$dest" || -L "$dest" ) ]] &&
    ! is_shipped_version "$dest" "$src"; then
    printf 'Kept your existing %s, so the dotfiles version is not used\n' "$dest"
    return 0
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] install %s -> %s\n' "$src" "$dest"
    return 0
  fi

  mkdir -p "$(dirname "$dest")"

  # Never discard an edit: unedited older versions are in git, anything else gets its own backup
  if [[ -f "$dest" && ! -L "$dest" ]] && is_shipped_version "$dest" "$src"; then
    rm -f "$dest"
  elif [[ -e "$dest" || -L "$dest" ]]; then
    back_up "$dest"
  fi

  if [[ -n "${MSYSTEM:-}" ]] || ! ln -s "$src" "$dest" 2>/dev/null; then
    cp "$src" "$dest"
  fi
}

upsert_block() {
  # Rewrite file $1 with stdin as its managed block, writing through links and keeping its mode.
  # Shell and agent files get the block last; git lets later values win, so there it goes first.
  local target="$1" begin="$RC_BEGIN" end="$RC_END" old="${TMP_WORK}/old" new="${TMP_WORK}/new"
  case "$target" in *.md) begin="$MD_BEGIN"; end="$MD_END" ;; esac

  if [[ "$DRY_RUN" -eq 1 ]]; then
    cat > /dev/null
    printf '[dry-run] update managed block in %s\n' "$target"
    return 0
  fi

  { printf '%s\n' "$begin"; cat; printf '%s\n' "$end"; } > "${TMP_WORK}/block"
  mkdir -p "$(dirname "$target")"
  : > "$old"

  if [[ "$target" == "${HOME}/.gitconfig" ]]; then
    [[ ! -f "$target" ]] || strip_git "$target" > "$old"
    {
      cat "${TMP_WORK}/block" "$old"
      # Your own overlay and local file go last, so they still win over everything above
      printf '\n%s\n[include]\n' "$begin"
      printf '\tpath = "%s"\n' "$(git_path "${XDG_CONFIG_HOME}/dotfiles/overlay/gitconfig")" "$(git_path "${XDG_CONFIG_HOME}/git/config.local")"
      printf '%s\n' "$end"
    } > "$new"
  else
    [[ ! -f "$target" ]] || strip_block "$target" "$begin" "$end" > "$old"
    { cat "$old"; [[ ! -s "$old" ]] || printf '\n'; cat "${TMP_WORK}/block"; } > "$new"
  fi
  cat "$new" > "$target"
}

# shellcheck disable=SC2016  # these lines are for the shell that reads the file
rc_block() {
  printf 'export DOTFILES_DIR="%s"\n' "$DOTFILES_DIR"
  # A new ~/.bash_profile would hide these from bash, so read them first
  if [[ "$1" == bash_profile ]] && hides_profile; then
    printf '%s\n' 'if [ -r "$HOME/.bash_login" ]; then . "$HOME/.bash_login"; elif [ -r "$HOME/.profile" ]; then . "$HOME/.profile"; fi'
  fi
  printf '[ -r "${DOTFILES_DIR}/shell/%s" ] && . "${DOTFILES_DIR}/shell/%s"\n' "$1" "$1"
}

# shellcheck disable=SC2016  # looks for the literal line rc_block prints
hides_profile() {
  # True when ~/.bash_profile exists only because we created it, even if others added to it since.
  local f="${HOME}/.bash_profile"
  [[ ! -f "$f" ]] || grep -Fq '"$HOME/.bash_login"' "$f" ||
    [[ -z "$(strip_block "$f" "$RC_BEGIN" "$RC_END")" ]]
}

managed_skill_names() {
  # The marker is JSON with one skill name per line. Never accept a path.
  [[ -f "${1}/.dotfiles-managed.json" ]] || return 0
  sed -n 's/^[[:space:]]*"\([^"/]*\)",\{0,1\}$/\1/p' "${1}/.dotfiles-managed.json" | sed '/^\.*$/d'
}

sync_skills_dir_posix() {
  local target_dir="$1" root skill_dir name dest ours managed placed="" copying=false
  # Git Bash always copies, and markers from older installs don't say so
  local copied="${MSYSTEM:+true}"
  shift
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] sync skills -> %s\n' "$target_dir"
    return 0
  fi
  managed="$(managed_skill_names "$target_dir")"
  ! grep -Fqs '"copied": true' "${target_dir}/.dotfiles-managed.json" || copied=true
  for root in "$@"; do
    [[ -d "$root" ]] || continue
    for skill_dir in "${root}"/*; do
      [[ -f "${skill_dir}/SKILL.md" ]] || continue
      name="$(basename "$skill_dir")"
      dest="${target_dir}/${name}"
      if [[ -e "$dest" || -L "$dest" ]]; then
        ours=0
        if [[ "$(readlink "$dest" 2>/dev/null || true)" == "$skill_dir" ]] || grep -Fxq -- "$name" <<< "$placed"; then
          ours=1
        elif grep -Fxq -- "$name" <<< "$managed"; then
          # Where skills are links, a real folder in that place is someone's own work
          if [[ "$copied" == true || -L "$dest" ]] || diff -rq "$skill_dir" "$dest" >/dev/null 2>&1; then
            ours=1
          fi
        fi
        if [[ "$ours" -eq 0 ]]; then
          printf 'Kept your existing skill: %s\n' "$dest" >&2
          continue
        fi
        rm -rf "$dest"
      fi
      if [[ -n "${MSYSTEM:-}" ]] || ! ln -s "$skill_dir" "$dest" 2>/dev/null; then
        cp -R "$skill_dir" "$dest"
        copying=true
      fi
      placed="${placed}${name}"$'\n'
    done
  done
  {
    printf '{\n  "copied": %s,\n  "managed": [\n' "$copying"
    printf '%s' "$placed" | sort -u | sed -e 's/.*/    "&",/' -e '$s/,$//'
    printf '  ]\n}\n'
  } > "${target_dir}/.dotfiles-managed.json"
}

sync_agents_posix() {
  local overlay_dir="$OVERLAY" body_tmp="${TMP_WORK}/context" ctx item
  if [[ -z "$overlay_dir" && -d "${XDG_CONFIG_HOME}/dotfiles/overlay" ]]; then
    overlay_dir="${XDG_CONFIG_HOME}/dotfiles/overlay"
  fi

  : > "$body_tmp"
  for ctx in \
    "${DOTFILES_DIR}/context/base.md" \
    "${DOTFILES_DIR}/context/profiles/${ACTIVE_PROFILE}.md" \
    "${overlay_dir:+${overlay_dir}/context.md}" \
    "${XDG_CONFIG_HOME}/dotfiles/context.local.md"; do
    if [[ -n "$ctx" && -r "$ctx" ]]; then
      cat "$ctx" >> "$body_tmp"
      printf '\n' >> "$body_tmp"
    fi
  done

  upsert_block "${XDG_CONFIG_HOME}/agents/AGENTS.md" < "$body_tmp"
  skill_roots=("${DOTFILES_DIR}/skills")
  if [[ -n "$overlay_dir" && -d "${overlay_dir}/skills" ]]; then
    skill_roots+=("${overlay_dir}/skills")
  fi
  sync_skills_dir_posix "${XDG_CONFIG_HOME}/agents/skills" "${skill_roots[@]}"

  if [[ "$AGENTS_SET" -eq 1 && "$DRY_RUN" -eq 0 ]]; then
    printf '%s\n' "$AGENT_LIST" | paste -s -d , - > "${XDG_CONFIG_HOME}/dotfiles/agents"
  fi
  for item in $AGENT_LIST; do
    case "$item" in
      claude) upsert_block "${HOME}/.claude/CLAUDE.md" < "$body_tmp" ;;
      gemini)
        upsert_block "${HOME}/.gemini/GEMINI.md" < "$body_tmp"
        if [[ "$DRY_RUN" -eq 0 && ! -e "$GEMINI_JSON" ]]; then
          printf '{\n  "entries": [\n    {\n      "path": "~/.config/agents/skills"\n    }\n  ]\n}\n' > "$GEMINI_JSON"
        fi
        ;;
      codex) upsert_block "${HOME}/.codex/AGENTS.md" < "$body_tmp" ;;
    esac
    sync_skills_dir_posix "${HOME}/.${item}/skills" "${skill_roots[@]}"
  done
}

sync_agents() {
  local py="" item
  for item in python3 python; do
    if command -v "$item" >/dev/null 2>&1 &&
      "$item" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
      py="$(command -v "$item")"
      break
    fi
  done

  if [[ "$DRY_RUN" -eq 0 ]]; then
    mkdir -p "${XDG_CONFIG_HOME}/agents/skills"
    for item in $AGENT_LIST; do
      mkdir -p "${HOME}/.${item}/skills"
    done
    [[ "$AGENT_LIST" != *gemini* ]] || mkdir -p "$(dirname "$GEMINI_JSON")"
  fi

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
  else
    sync_agents_posix
  fi
}

ensure_git_include() {
  local gitconfig="${HOME}/.gitconfig"

  # Leave an include from an older install where it is, unless this is a work machine
  if [[ "$ACTIVE_PROFILE" != work && -f "$gitconfig" ]] &&
    grep -Fq -e "$GIT_INCLUDE" -e "$OLD_GIT_INCLUDE" "$gitconfig" && ! grep -Fxq "$RC_BEGIN" "$gitconfig"; then
    return 0
  fi

  printf '[include]\n\tpath = "%s"\n' "$GIT_INCLUDE" | upsert_block "$gitconfig"
}

check_editable

# 1. Create base XDG directories
for dir in "${XDG_CONFIG_HOME}/dotfiles" "${XDG_CONFIG_HOME}/mise" "${XDG_CONFIG_HOME}/git" "${HOME}/.local/bin"; do
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] mkdir -p %s\n' "$dir"
  else
    mkdir -p "$dir"
  fi
done

# 2. Persist profile if specified or not yet set
if [[ -n "$PROFILE" ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] write profile "%s" -> %s/dotfiles/profile\n' "$PROFILE" "$XDG_CONFIG_HOME"
  else
    printf '%s\n' "$PROFILE" > "${XDG_CONFIG_HOME}/dotfiles/profile"
  fi
fi

# 3. Link or copy managed tool configs
while IFS='	' read -r src dest; do
  install_config_file "$src" "$dest"
done < <(managed_configs)

# 4. Inject managed pointer blocks into shell rc files
rc_block bashrc | upsert_block "${HOME}/.bashrc"
rc_block bash_profile | upsert_block "${HOME}/.bash_profile"
rc_block zshrc | upsert_block "${HOME}/.zshrc"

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
