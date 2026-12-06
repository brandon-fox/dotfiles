# PowerShell aliases. Dot-source from $PROFILE: . "$HOME\dotfiles\powershell\aliases.ps1"
# Document every alias with a trailing comment; `mise run help` lists them.
function mr { mise run @args } # run a mise task: mr <task>
function mh { mise run help } # list mise tasks and these aliases
