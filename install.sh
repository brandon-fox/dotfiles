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
UNINSTALL=0

usage() {
  cat <<'EOF'
Usage: install.sh [options]

Options:
  --profile <personal|work|devcontainer>  Set dotfiles profile
  --overlay <dir>                         Attach private overlay directory
  --agents <list|all|none>                Opt-in harnesses: claude,gemini,codex, all, or none
  --install-mise                          Install mise into ~/.local/bin if missing, and pinned tools
  --skip-mise                             Skip mise installation (default)
  --uninstall                             Remove dotfiles and put the original files back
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
    --uninstall)
      UNINSTALL=1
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

# In the shell, local.env has the last word. Read it as text, because a preview runs nothing of yours.
LOCAL_PROFILE=""
if [[ -r "${XDG_CONFIG_HOME}/dotfiles/local.env" ]]; then
  LOCAL_PROFILE="$(sed -nE 's/^(export[[:space:]]+)?DOTFILES_PROFILE=//p' "${XDG_CONFIG_HOME}/dotfiles/local.env" |
    tail -n 1 | sed 's/#.*//' | tr -d "\"'[:space:]")"
  # Only a plain name counts, not an expression
  case "$LOCAL_PROFILE" in personal|work|devcontainer) ;; *) LOCAL_PROFILE="" ;; esac
fi

if [[ -z "$PROFILE" && ! -r "${XDG_CONFIG_HOME}/dotfiles/profile" ]]; then
  PROFILE="${LOCAL_PROFILE:-${DOTFILES_PROFILE:-$(detect_default_profile)}}"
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

# Same precedence as the shell: flag, then local.env, then environment, then the saved profile
ACTIVE_PROFILE="${PROFILE:-${LOCAL_PROFILE:-${DOTFILES_PROFILE:-}}}"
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
GIT_INCLUDE="$(git_path "${DOTFILES_DIR}/config/git/defaults")"
GITHUB_HOST="github.com"
WORK_GIT="${XDG_CONFIG_HOME}/dotfiles/gitconfig.work"
RC_FILES=("${HOME}/.bashrc" "${HOME}/.bash_profile" "${HOME}/.zshrc" "${HOME}/.gitconfig")
# Markers count even with spaces or a CRLF ending around them, as in sync_agents.py
AWK_TRIM='function trim(s) { gsub(/^[ \t\r]+|[ \t\r]+$/, "", s); return s }'

MD_FILES=("${XDG_CONFIG_HOME}/agents/AGENTS.md" "${HOME}/.claude/CLAUDE.md" "${HOME}/.gemini/GEMINI.md" "${HOME}/.codex/AGENTS.md")

# What uninstall needs to put a home back: created dirs, replaced configs, and original copies.
STATE="${XDG_CONFIG_HOME}/dotfiles/uninstall"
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
  LC_ALL=C awk -v begin="$RC_BEGIN" -v end="$RC_END" -v ours="path = $(git_path "$OLD_GIT_INCLUDE")" -v old="path = ${OLD_GIT_INCLUDE}" -v new="path = ${GIT_INCLUDE}" \
    -v work="path = \"$(git_path "$WORK_GIT")\"" -v last="path = \"$(git_path "${XDG_CONFIG_HOME}/git/config.local")\"" "$AWK_TRIM"'
    trim($0) == begin { skip = 1; first = 1; if (n && out[n] == "") n--; next }
    trim($0) == end { skip = 0; next }
    skip && trim($0) == "[include]" { next }
    # The first path in each block is always ours, even if the clone has moved since
    skip && (first || trim($0) == work || trim($0) == last) { first = 0; next }
    skip { extra[++e] = $0; next }
    { out[++n] = $0 }
    END {
      for (i = 1; i <= n; i++) {
        t = trim(out[i])
        if (t == ours || t == old || t == new) {
          if (trim(kept[k]) == "[include]" && out[i + 1] !~ /^[ \t]+[^ \t#;]/) {
            k--
            if (k && trim(kept[k]) == "") k--
          }
        } else kept[++k] = out[i]
      }
      for (i = 1; i <= k; i++) print kept[i]
      if (e) print "[include]"
      for (i = 1; i <= e; i++) print extra[i]
    }
  ' "$1"
}

record() {
  grep -Fxq -- "$1" "${STATE}/manifest" || printf '%s\n' "$1" >> "${STATE}/manifest"
}

make_dir() {
  local d="$1" missing=""
  while [[ ! -d "$d" ]]; do
    missing="${d}"$'\n'"${missing}"
    d="$(dirname "$d")"
  done
  mkdir -p "$1"
  [[ -f "${STATE}/manifest" ]] || { mkdir -p "$STATE"; chmod 700 "$STATE"; : > "${STATE}/manifest"; }
  while IFS= read -r d; do
    [[ -z "$d" ]] || record "dir	${d}"
  done <<< "$missing"
}

save_original() {
  # Copy file $1 as it is before our first edit. Text $2 marks a file we already edited.
  if [[ -f "$1" ]]; then
    ! grep -Fq -- "$2" "$1" || return 0
    mkdir -p "${STATE}/saved$(dirname "$1")"
    cp -pL "$1" "${STATE}/saved$1"
  else
    rm -f "${STATE}/saved$1"
  fi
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
  BACKUP="$bak"
}

is_recorded_config() {
  # With "backed-up" as $2, only when the original was moved to a backup.
  [[ -f "${STATE}/manifest" ]] && LC_ALL=C awk -F '\t' -v dest="$1" -v backed="${2:-}" \
    '$1 == "config" && $2 == dest && (backed == "" || $3 != "") { found = 1 } END { exit !found }' "${STATE}/manifest"
}

is_our_link() {
  # True when $1 links to repo file $2, or to the same file in a clone that has since moved.
  local target
  target="$(readlink "$1" 2>/dev/null)" || return 1
  [[ "$target" == "$2" || ( ! -e "$1" && "$target" == */"${2#"${DOTFILES_DIR}/"}" ) ]]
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
    ! is_our_link "$dest" "$src" && ! is_shipped_version "$dest" "$src"; then
    printf 'Kept your existing %s, so the dotfiles version is not used\n' "$dest"
    return 0
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] install %s -> %s\n' "$src" "$dest"
    return 0
  fi

  make_dir "$(dirname "$dest")"

  # Never discard an edit: unedited older versions are in git, anything else gets its own backup
  BACKUP=""
  if is_our_link "$dest" "$src" || { [[ -f "$dest" && ! -L "$dest" ]] && is_shipped_version "$dest" "$src"; }; then
    rm -f "$dest"
  elif [[ -e "$dest" || -L "$dest" ]]; then
    back_up "$dest"
  fi
  # Uninstall restores the first backup, even when a later install made it
  if ! is_recorded_config "$dest" || { [[ -n "$BACKUP" ]] && ! is_recorded_config "$dest" backed-up; }; then
    record "config	${dest}	${BACKUP}"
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
  make_dir "$(dirname "$target")"
  save_original "$target" "$begin"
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
  # Drop skills this repo no longer ships; a real folder among links is someone's own work
  while IFS= read -r name; do
    dest="${target_dir}/${name}"
    [[ -n "$name" ]] || continue
    [[ "$copied" == true || -L "$dest" ]] || continue
    for root in "$@"; do
      [[ ! -f "${root}/${name}/SKILL.md" ]] || continue 2
    done
    rm -rf "$dest"
  done <<< "$managed"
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

has_skills_entry() {
  # shellcheck disable=SC2088
  grep -Fqs -e '"~/.config/agents/skills"' -e "\"$(git_path "$XDG_CONFIG_HOME")/agents/skills\"" "$GEMINI_JSON"
}

sync_agents() {
  local py="" item json_was_ours=0
  # Apple's Python would otherwise leave a bytecode cache in ~/Library
  local -x PYTHONDONTWRITEBYTECODE=1
  for item in python3 python; do
    if command -v "$item" >/dev/null 2>&1 &&
      "$item" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
      py="$(command -v "$item")"
      break
    fi
  done

  if [[ "$DRY_RUN" -eq 0 ]]; then
    make_dir "${XDG_CONFIG_HOME}/agents/skills"
    for item in $AGENT_LIST; do
      make_dir "${HOME}/.${item}/skills"
    done
    for item in "${MD_FILES[@]}"; do
      [[ " ${AGENT_FILES[*]} " != *" ${item} "* ]] || save_original "$item" "$MD_BEGIN"
    done
    ! has_skills_entry || json_was_ours=1
    if [[ "$AGENT_LIST" == *gemini* ]]; then
      make_dir "$(dirname "$GEMINI_JSON")"
      [[ "$json_was_ours" -eq 1 ]] || save_original "$GEMINI_JSON" "$MD_BEGIN"
    fi
  fi

  if [[ -n "$py" && -r "${DOTFILES_DIR}/scripts/sync_agents.py" ]]; then
    sync_args=(sync --dotfiles-dir "$DOTFILES_DIR" --profile "$ACTIVE_PROFILE")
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

  # Remember the JSON we wrote: uninstall restores the original only if nobody edited it since
  if [[ "$DRY_RUN" -eq 0 && "$json_was_ours" -eq 0 ]] && has_skills_entry; then
    cp "$GEMINI_JSON" "${STATE}/skills.json.installed"
  fi
}

company_git() {
  # System-wide and XDG git settings only. ~/.gitconfig already wins by coming after our include.
  local xdg="${XDG_CONFIG_HOME}/git/config"
  [[ -f "$xdg" ]] || xdg=/dev/null
  (cd / && GIT_CONFIG_GLOBAL="$xdg" git config "$@" 2>/dev/null)
}

block_push() {
  git config -f "$WORK_GIT" --add url./push-blocked-on-work-profile/.pushInsteadOf "$1"
}

write_work_git() {
  # Repeat company values for the keys we set, because ~/.gitconfig outranks system-wide files.
  local key value owner prefix base alias aliases
  : > "$WORK_GIT"
  while IFS= read -r key; do
    [[ "$key" != include.path ]] || continue
    if value="$(company_git --get "$key")"; then
      # A switch written without a value means true, but git prints it as empty
      if [[ -z "$value" && "$(company_git --type=bool --get "$key" || true)" == true ]]; then
        value=true
      fi
      git config -f "$WORK_GIT" "$key" "$value"
    elif [[ "$key" == gpg.format ]]; then
      # A GPG key needs no format of its own, and our ssh default would break signing with it
      case "$(cd / && git config --get user.signingkey 2>/dev/null || true)" in
        "")
          # Signing without a named key means git picks a GPG key by email
          [[ "$(cd / && git config --type=bool commit.gpgsign; git config --type=bool tag.gpgsign)" != *true* ]] ||
            git config -f "$WORK_GIT" "$key" openpgp
          ;;
        ssh-*|ecdsa-*|sk-*|key::*|*/*|*.pub) ;;
        *) git config -f "$WORK_GIT" "$key" openpgp ;;
      esac
    fi
  done < <(git config -f "$GIT_INCLUDE" --name-only --list)

  # Nothing may leave a work machine for these public accounts. Fetching is unaffected.
  # Git matches the address as typed, so shorthands such as gh: need their own entry.
  aliases="$(cd / && git config --get-regexp '^url\..*\.insteadof$' 2>/dev/null || true)"
  for owner in brandon-fox First-ADE vindicta-platform; do
    for prefix in "https://${GITHUB_HOST}/" "git@${GITHUB_HOST}:" "ssh://git@${GITHUB_HOST}/"; do
      prefix="${prefix}${owner}/"
      block_push "$prefix"
      while read -r base alias; do
        base="${base#url.}"
        base="${base%.insteadof}"
        if [[ -n "$base" && "$prefix" == "$base"* ]]; then
          block_push "${alias}${prefix#"$base"}"
        elif [[ "$base" == "$prefix"* ]]; then
          block_push "$alias"
        fi
      done <<< "$aliases"
    done
  done
}

ensure_git_include() {
  local gitconfig="${HOME}/.gitconfig"

  # Leave an include from an older install where it is, unless this is a work machine
  if [[ "$ACTIVE_PROFILE" != work && -f "$gitconfig" ]] &&
    grep -Fq -e "$GIT_INCLUDE" -e "$(git_path "$OLD_GIT_INCLUDE")" "$gitconfig" && ! grep -Fxq "$RC_BEGIN" "$gitconfig"; then
    return 0
  fi

  {
    printf '[include]\n\tpath = "%s"\n' "$GIT_INCLUDE"
    if [[ "$ACTIVE_PROFILE" == work ]]; then
      [[ "$DRY_RUN" -eq 1 ]] || write_work_git
      printf '[include]\n\tpath = "%s"\n' "$(git_path "$WORK_GIT")"
    fi
  } | upsert_block "$gitconfig"
}

plan() {
  # In a dry run, print the step and tell the caller to skip it.
  [[ "$DRY_RUN" -eq 1 ]] || return 1
  printf '[dry-run] %s\n' "$1"
}

same_text() {
  # Equal apart from carriage returns and blank lines at the end, which our edits may normalize.
  [[ "$(LC_ALL=C tr -d '\r\000' < "$1")" == "$(LC_ALL=C tr -d '\r\000' < "$2")" ]]
}

put_back() {
  # Replace file $1 with cleaned text $2, or with the exact original when only our part changed.
  local saved="${STATE}/saved$1"
  if [[ -f "$saved" ]] && same_text "$saved" "$2"; then
    cat "$saved" > "$1"
    touch -r "$saved" "$1"
  elif [[ ! -s "$2" && ! -f "$saved" ]]; then
    rm -f "$1"
  else
    cat "$2" > "$1"
  fi
}

uninstall_file_edits() {
  local f begin end clean="${TMP_WORK}/clean"
  for f in "${RC_FILES[@]}" "${MD_FILES[@]}"; do
    [[ -f "$f" ]] || continue
    begin="$RC_BEGIN"; end="$RC_END"
    case "$f" in *.md) begin="$MD_BEGIN"; end="$MD_END" ;; esac
    if [[ "$f" == "${HOME}/.gitconfig" ]]; then
      strip_git "$f" > "$clean"
    else
      strip_block "$f" "$begin" "$end" > "$clean"
    fi
    grep -Fxq -- "$begin" "$f" || ! same_text "$f" "$clean" || continue
    plan "remove the dotfiles block from $f" || put_back "$f" "$clean"
  done

  for f in "${XDG_CONFIG_HOME}/dotfiles/local.env" "${XDG_CONFIG_HOME}/dotfiles/local.ps1"; do
    grep -Fqs DOTFILES_OVERLAY_DIR "$f" || continue
    # shellcheck disable=SC2016
    grep -Ev '^(export |\$env:)DOTFILES_OVERLAY_DIR' "$f" > "$clean" || true
    if [[ -f "${STATE}/saved$f" ]]; then
      ! cmp -s "${STATE}/saved$f" "$f" || continue
      # shellcheck disable=SC2016
      grep -E '^(export |\$env:)DOTFILES_OVERLAY_DIR' "${STATE}/saved$f" >> "$clean" || true
    fi
    plan "detach the overlay in $f" || put_back "$f" "$clean"
  done

  if [[ -f "$GEMINI_JSON" && -f "${STATE}/skills.json.installed" ]]; then
    if ! cmp -s "$GEMINI_JSON" "${STATE}/skills.json.installed"; then
      printf 'Left %s because it changed since the install. Remove its agents/skills entry by hand.\n' "$GEMINI_JSON"
    elif ! plan "restore $GEMINI_JSON"; then
      : > "$clean"
      if [[ -f "${STATE}/saved${GEMINI_JSON}" ]]; then
        cp "${STATE}/saved${GEMINI_JSON}" "$clean"
      fi
      put_back "$GEMINI_JSON" "$clean"
    fi
  elif has_skills_entry; then
    printf 'Left the agents/skills entry in %s. Remove it by hand.\n' "$GEMINI_JSON"
  fi
}

uninstall_configs() {
  local src dest bak
  while IFS='	' read -r src dest; do
    [[ -e "$dest" || -L "$dest" ]] || continue
    if is_our_link "$dest" "$src"; then
      if [[ -f "$dest" ]] && ! is_shipped_version "$src" "$src"; then
        # Edits made through the link live only in the clone, so save them before it is deleted
        plan "back up your edited $dest" || { cp "$dest" "${TMP_WORK}/edited" && rm -f "$dest" && cp "${TMP_WORK}/edited" "$dest" && back_up "$dest"; }
      else
        plan "remove $dest" || rm -f "$dest"
      fi
    elif is_recorded_config "$dest"; then
      if [[ -f "$dest" && ! -L "$dest" ]] && is_shipped_version "$dest" "$src"; then
        plan "remove $dest" || rm -f "$dest"
      elif is_recorded_config "$dest" backed-up; then
        plan "back up your edited $dest" || back_up "$dest"
      else
        printf 'Left your own %s in place\n' "$dest"
      fi
    fi
  done < <(managed_configs)

  [[ -f "${STATE}/manifest" ]] || return 0
  while IFS='	' read -r src dest bak; do
    [[ "$src" == config && -n "$bak" ]] && [[ -e "$bak" || -L "$bak" ]] || continue
    plan "restore $dest from $bak" || mv "$bak" "$dest"
  done < "${STATE}/manifest"
}

uninstall_skills() {
  local dir name dest root ours overlay_dir="${XDG_CONFIG_HOME}/dotfiles/overlay" overlay_real
  overlay_real="$(cd -P "$overlay_dir" 2>/dev/null && pwd || printf '%s' "$overlay_dir")"
  for dir in "${XDG_CONFIG_HOME}/agents/skills" "${HOME}/.claude/skills" "${HOME}/.gemini/skills" "${HOME}/.codex/skills"; do
    [[ -d "$dir" ]] || continue
    for dest in "$dir"/*; do
      name="$(basename "$dest")"
      ours=0
      if [[ -L "$dest" ]]; then
        # Our links point into the clone or the overlay, unless either has moved since
        case "$(readlink "$dest")" in "${DOTFILES_DIR}/skills/${name}"|"${overlay_dir}/skills/${name}"|"${overlay_real}/skills/${name}") ours=1 ;; esac
        if [[ ! -e "$dest" ]] && managed_skill_names "$dir" | grep -Fxq -- "$name"; then ours=1; fi
      elif [[ -d "$dest" ]] && managed_skill_names "$dir" | grep -Fxq -- "$name"; then
        for root in "${DOTFILES_DIR}/skills" "${overlay_dir}/skills"; do
          ! diff -rq "${root}/${name}" "$dest" >/dev/null 2>&1 || ours=1
        done
        [[ "$ours" -eq 1 ]] || printf 'Left %s because it differs from the dotfiles version\n' "$dest"
      fi
      if [[ "$ours" -eq 1 ]]; then
        plan "remove $dest" || rm -rf "$dest"
      fi
    done
    [[ "$DRY_RUN" -eq 1 ]] || rm -f "${dir}/.dotfiles-managed.json"
  done
}

uninstall_all() {
  local cfg="${XDG_CONFIG_HOME}/dotfiles" f kind dir mise_bin
  f="$(sed -n 's|^[[:space:]]*path = "\(.*\)/dotfiles/gitconfig\.work"$|\1|p' "${HOME}/.gitconfig" 2>/dev/null || true)"
  if [[ -n "$f" && "$f" != "$(git_path "$XDG_CONFIG_HOME")" ]]; then
    printf 'This home was installed with XDG_CONFIG_HOME=%s. Set that and run again. Nothing changed.\n' "$f" >&2
    exit 1
  fi
  [[ -f "${STATE}/manifest" ]] ||
    printf 'No install record in %s. If you installed with another XDG_CONFIG_HOME, set it and run again.\n' "$STATE"
  # Our block may be in files of an agent that is no longer selected
  for f in "${MD_FILES[@]}"; do
    ! grep -Fqs "$MD_BEGIN" "$f" || AGENT_FILES+=("$f")
  done
  [[ ! -f "${STATE}/skills.json.installed" ]] || AGENT_FILES+=("$GEMINI_JSON")
  check_editable
  uninstall_file_edits
  uninstall_configs
  uninstall_skills

  mise_bin="$(command -v mise 2>/dev/null || true)"
  if [[ -z "$mise_bin" && -x "${HOME}/.local/bin/mise" ]]; then
    mise_bin="${HOME}/.local/bin/mise"
  fi
  if [[ -n "$mise_bin" ]]; then
    plan "stop trusting $DOTFILES_DIR in mise" || "$mise_bin" trust --untrust "$DOTFILES_DIR" >/dev/null 2>&1 || true
  fi
  if [[ -f "${STATE}/manifest" ]] && grep -Fxq mise "${STATE}/manifest"; then
    printf 'mise and the tools it installed are still here. "mise implode" removes all of them, including tools you added.\n'
  fi

  if [[ "$DRY_RUN" -eq 0 ]]; then
    for f in profile agents; do
      if [[ -f "${STATE}/saved${cfg}/${f}" ]]; then
        cp -p "${STATE}/saved${cfg}/${f}" "${cfg}/${f}"
      else
        rm -f "${cfg:?}/${f}"
      fi
    done
    [[ ! -L "${cfg}/overlay" ]] || rm -f "${cfg}/overlay"
    rm -f "$WORK_GIT"
    if [[ -f "${STATE}/manifest" ]]; then
      cp "${STATE}/manifest" "${TMP_WORK}/manifest"
      rm -rf "${STATE:?}"
      # Deepest first; rmdir leaves any directory that now holds something else
      while IFS='	' read -r kind dir; do
        [[ "$kind" != dir ]] || rmdir "$dir" 2>/dev/null || true
      done < <(LC_ALL=C sort -r "${TMP_WORK}/manifest")
    fi
    printf 'Dotfiles removed. Open a new shell, then delete %s if you no longer need it.\n' "$DOTFILES_DIR"
  fi
}

if [[ "$UNINSTALL" -eq 1 ]]; then
  uninstall_all
  exit 0
fi

# Git before 2.32 ignores GIT_CONFIG_GLOBAL, so company settings could not be told apart from ours
printf '[dotfiles]\n\tprobe = yes\n' > "${TMP_WORK}/probe"
if [[ "$ACTIVE_PROFILE" == work && "$(cd / && GIT_CONFIG_GLOBAL="${TMP_WORK}/probe" git config --get dotfiles.probe 2>/dev/null || true)" != yes ]]; then
  printf 'The work profile needs git 2.32 or newer to keep company settings. Nothing changed.\n' >&2
  exit 1
fi
check_editable

# 1. Create base XDG directories
FIRST_INSTALL=0
[[ -f "${STATE}/manifest" ]] || FIRST_INSTALL=1
OLDER_INSTALL=0
! grep -Fqs -- "$MD_BEGIN" "${MD_FILES[0]}" || OLDER_INSTALL=1
for dir in "${XDG_CONFIG_HOME}/dotfiles" "${XDG_CONFIG_HOME}/mise" "${XDG_CONFIG_HOME}/git" "${HOME}/.local/bin"; do
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] mkdir -p %s\n' "$dir"
  else
    make_dir "$dir"
  fi
done
if [[ "$FIRST_INSTALL" -eq 1 && "$DRY_RUN" -eq 0 && "$OLDER_INSTALL" -eq 0 ]]; then
  # On a home we never touched, these can only be the person's own
  save_original "${XDG_CONFIG_HOME}/dotfiles/profile" brandon-fox/dotfiles
  save_original "${XDG_CONFIG_HOME}/dotfiles/agents" brandon-fox/dotfiles
  save_original "${XDG_CONFIG_HOME}/dotfiles/local.env" brandon-fox/dotfiles
  save_original "${XDG_CONFIG_HOME}/dotfiles/local.ps1" brandon-fox/dotfiles
fi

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
    save_original "${XDG_CONFIG_HOME}/dotfiles/local.env" DOTFILES_OVERLAY_DIR
    save_original "${XDG_CONFIG_HOME}/dotfiles/local.ps1" DOTFILES_OVERLAY_DIR
    env DOTFILES_DIR="$DOTFILES_DIR" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" "${DOTFILES_DIR}/bin/dotfiles-overlay" attach "$OVERLAY"
  fi
fi

# 7. Sync canonical ~/.config/agents/ context & skills (and opt-in harnesses)
sync_agents

# 8. Optional user-space mise install & trust, with the same certificates a new shell will use
if [[ -n "${DOTFILES_CA_BUNDLE:-}" && -r "${OVERLAY:-/nonexistent}/certs/ca-bundle.pem" ]]; then
  # The shell that started us may still hold the certificate of the overlay this one replaces
  old_ca="$DOTFILES_CA_BUNDLE"
  for name in DOTFILES_CA_BUNDLE SSL_CERT_FILE MISE_EXTRA_CA_CERTS REQUESTS_CA_BUNDLE CURL_CA_BUNDLE \
    NODE_EXTRA_CA_CERTS GIT_SSL_CAINFO PIP_CERT AWS_CA_BUNDLE; do
    [[ "${!name:-}" != "$old_ca" ]] || unset "$name"
  done
fi
for name in DOTFILES_OVERLAY_DIR DOTFILES_CA_BUNDLE HTTPS_PROXY UV_SYSTEM_CERTS; do
  [[ "$DRY_RUN" -eq 0 ]] || break  # a preview runs nothing of yours
  # shellcheck disable=SC1091
  value="$(set +eu; . "${XDG_CONFIG_HOME}/dotfiles/local.env" >/dev/null 2>&1; printf '%s' "${!name:-}")"
  [[ -z "$value" ]] || export "$name=$value"
done
DOTFILES_OVERLAY_DIR="${DOTFILES_OVERLAY_DIR:-${XDG_CONFIG_HOME}/dotfiles/overlay}"
[[ -z "${DOTFILES_CA_BUNDLE:-}" || ! -r "${PWD}/${DOTFILES_CA_BUNDLE}" ]] || DOTFILES_CA_BUNDLE="${PWD}/${DOTFILES_CA_BUNDLE}"
# shellcheck source=shell/corp-tls.sh
. "${DOTFILES_DIR}/shell/corp-tls.sh"
[[ "$ACTIVE_PROFILE" != work ]] || export UV_SYSTEM_CERTS="${UV_SYSTEM_CERTS:-true}"
if [[ "$INSTALL_MISE" -eq 1 ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    "${DOTFILES_DIR}/bin/dotfiles-mise-bootstrap" --dry-run
  else
    [[ -x "${HOME}/.local/bin/mise" ]] || command -v mise >/dev/null 2>&1 || new_mise=1
    "${DOTFILES_DIR}/bin/dotfiles-mise-bootstrap"
    [[ -z "${new_mise:-}" ]] || record mise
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
    tools_profile="${PROFILE:-${MISE_ENV:-$ACTIVE_PROFILE}}"
    if ! (cd "$HOME" && MISE_ENV="$tools_profile" DOTFILES_DIR="$DOTFILES_DIR" "$mise_bin" install); then
      printf 'Configs are installed, but mise could not install every tool. Re-run: mise install\n' >&2
      exit 1
    fi
  fi
fi

printf 'Dotfiles installed from %s\n' "$DOTFILES_DIR"
printf 'Next: start a new shell or run "%s/bin/dotfiles-doctor"\n' "$DOTFILES_DIR"
