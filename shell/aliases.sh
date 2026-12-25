# shellcheck shell=bash
# Portable cross-platform aliases.
# Document every alias with a trailing `# description` comment; `mise run help` lists them.

alias mr='mise run'  # run a mise task: mr <task>
alias mh='mise run help'  # list mise tasks and dotfiles aliases

alias ..='cd ..'  # go up one directory
alias ...='cd ../..'  # go up two directories
alias ....='cd ../../..'  # go up three directories

if command -v eza >/dev/null 2>&1; then
  alias ll='eza -la --group-directories-first'  # long listing with hidden files (eza)
  alias la='eza -a --group-directories-first'  # list all entries (eza)
  alias ls='eza --group-directories-first'  # list directory entries (eza)
else
  alias ll='ls -la'  # long listing with hidden files
  alias la='ls -A'  # list almost all entries
fi

if command -v bat >/dev/null 2>&1; then
  alias catp='bat --paging=never'  # print file with syntax highlighting (bat)
elif command -v batcat >/dev/null 2>&1; then
  alias catp='batcat --paging=never'  # print file with syntax highlighting (batcat)
fi

alias gs='git status -sb'  # short git status with branch
alias gd='git diff'  # show unstaged git diff
alias gl='git log --oneline -n 20'  # show last 20 git commits
alias gp='git pull --rebase --autostash'  # rebase-pull with autostash

alias dotfiles-reload='if [ -n "${ZSH_VERSION:-}" ]; then . "${HOME}/.zshrc"; else . "${HOME}/.bashrc"; fi'  # reload interactive shell config
alias dupdate='dotfiles-update'  # update dotfiles to main and reinstall
alias dagents='dotfiles-agents status'  # inspect canonical and opt-in agent context status
alias dclean='dotfiles-cleanroom test'  # run hermetic clean-room dotfiles verification
