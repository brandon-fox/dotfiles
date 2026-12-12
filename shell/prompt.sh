# shellcheck shell=bash
# Prompt initialization: starship when available, zero-dependency fallback otherwise.

# shellcheck disable=SC2317
case "$-" in
  *i*) ;;
  *) return 0 2>/dev/null || exit 0 ;;
esac

if [ "${TERM:-}" != "dumb" ] && command -v starship >/dev/null 2>&1; then
  if [ -n "${ZSH_VERSION:-}" ]; then
    eval "$(starship init zsh)"
  else
    eval "$(starship init bash)"
  fi
else
  _dotfiles_git_branch() {
    command -v git >/dev/null 2>&1 || return 0
    _br="$(git symbolic-ref --short HEAD 2>/dev/null || git rev-parse --short HEAD 2>/dev/null || true)"
    if [ -n "$_br" ]; then
      printf ' (%s)' "$_br"
    fi
    unset _br
  }

  _dotfiles_prompt_tag() {
    _tag=""
    case "${DOTFILES_PROMPT_PROFILE:-}" in
      1|true|yes|on)
        if [ -n "${DOTFILES_PROFILE:-}" ]; then
          _tag="[${DOTFILES_PROFILE}] "
        fi
        ;;
    esac
    printf '%s' "$_tag"
    unset _tag
  }

  if [ -n "${ZSH_VERSION:-}" ]; then
    setopt PROMPT_SUBST 2>/dev/null || true
    # shellcheck disable=SC2034,SC2016
    PROMPT='$(_dotfiles_prompt_tag)%~$(_dotfiles_git_branch) %# '
  else
    PS1='$(_dotfiles_prompt_tag)\w$(_dotfiles_git_branch) \$ '
  fi
fi
