# PowerShell aliases. Dot-source from $PROFILE (handled automatically by powershell/profile.ps1).
# Document every alias with a trailing `# description` comment; `mise run help` lists them.

function mr { mise run @args } # run a mise task: mr <task>
function mh { mise run help } # list mise tasks and dotfiles aliases
function ddoc { Get-DotfilesStatus @args } # show dotfiles environment status
function dverify { Test-DotfilesSetup @args } # run local dotfiles setup confirmation
function dupdate { Update-Dotfiles @args } # update dotfiles to main and reinstall
function dagents { Sync-DotfilesAgents @args } # sync canonical and opt-in agent context and skills
function dclean { Invoke-DotfilesCleanRoom @args } # run hermetic clean-room dotfiles verification
