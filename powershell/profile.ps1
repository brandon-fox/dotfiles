# Managed PowerShell entrypoint (Windows PowerShell 5.1 & PowerShell 7+ compatible).

if (-not $env:DOTFILES_DIR) {
    $env:DOTFILES_DIR = Split-Path -Parent $PSScriptRoot
}

$dotfilesHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
$xdgConfig = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $dotfilesHome ".config" }
$xdgData = if ($env:XDG_DATA_HOME) { $env:XDG_DATA_HOME } else { Join-Path $dotfilesHome ".local\share" }

function Add-DotfilesPathPrepend {
    param([string]$Dir)
    if (-not $Dir -or -not (Test-Path -LiteralPath $Dir -PathType Container)) {
        return
    }
    $sep = [System.IO.Path]::PathSeparator
    $parts = @()
    if ($env:PATH) {
        $parts = $env:PATH -split [regex]::Escape($sep)
    }
    if ($parts -notcontains $Dir) {
        $env:PATH = "$Dir$sep$($env:PATH)"
    }
}

# Resolve profile: env -> ~/.config/dotfiles/profile -> personal
$profileFile = Join-Path $xdgConfig "dotfiles\profile"
if (-not $env:DOTFILES_PROFILE) {
    if (Test-Path -LiteralPath $profileFile -PathType Leaf) {
        $env:DOTFILES_PROFILE = (Get-Content -LiteralPath $profileFile -Raw).Trim()
    } else {
        $env:DOTFILES_PROFILE = "personal"
    }
}

if (-not $env:MISE_ENV) {
    $env:MISE_ENV = $env:DOTFILES_PROFILE
}

if ($env:DOTFILES_PROFILE -eq "work" -or $env:DOTFILES_PROFILE -eq "devcontainer") {
    $env:DOTFILES_NO_SUDO = "1"
    if (-not $env:UV_SYSTEM_CERTS) { $env:UV_SYSTEM_CERTS = "true" }
}

# Load local machine overrides
$localPs1 = Join-Path $xdgConfig "dotfiles\local.ps1"
if (Test-Path -LiteralPath $localPs1 -PathType Leaf) {
    . $localPs1
}

if ($env:DOTFILES_PROMPT_PROFILE -match '^(1|true|yes|on)$') {
    $env:DOTFILES_PROMPT_TAG = $env:DOTFILES_PROFILE
} else {
    Remove-Item Env:DOTFILES_PROMPT_TAG -ErrorAction SilentlyContinue
}

# Resolve overlay directory and optional leak-scan terms
if (-not $env:DOTFILES_OVERLAY_DIR) {
    $env:DOTFILES_OVERLAY_DIR = Join-Path $xdgConfig "dotfiles\overlay"
}

if (-not $env:LEAK_SCAN_TERMS) {
    $overlayTerms = Join-Path $env:DOTFILES_OVERLAY_DIR "leak-scan\terms.txt"
    $xdgTerms = Join-Path $xdgConfig "leak-scan\terms.txt"
    if (Test-Path -LiteralPath $overlayTerms -PathType Leaf) {
        $env:LEAK_SCAN_TERMS = $overlayTerms
    } elseif (Test-Path -LiteralPath $xdgTerms -PathType Leaf) {
        $env:LEAK_SCAN_TERMS = $xdgTerms
    }
}

# Prepend user-space bins
Add-DotfilesPathPrepend (Join-Path $env:DOTFILES_DIR "bin")
Add-DotfilesPathPrepend (Join-Path $dotfilesHome ".local\bin")

# Corporate TLS / CA bundle & proxy hygiene
. (Join-Path $PSScriptRoot "corp-tls.ps1")

# Activate mise if installed (silent no-op if missing)
$miseCmd = Get-Command mise -ErrorAction SilentlyContinue
if (-not $miseCmd) {
    $localMise = Join-Path $dotfilesHome ".local\bin\mise.exe"
    if (Test-Path -LiteralPath $localMise -PathType Leaf) {
        $miseCmd = Get-Command $localMise -ErrorAction SilentlyContinue
    }
}
if ($miseCmd) {
    if ($PSVersionTable.PSVersion.Major -lt 7 -and -not $env:MISE_PWSH_CHPWD_WARNING) {
        $env:MISE_PWSH_CHPWD_WARNING = "0"
    }
    try {
        $miseHook = (& $miseCmd.Source activate pwsh --quiet 2>$null) -join "`n"
        if ($miseHook) {
            Invoke-Expression $miseHook
        }
    } catch {
        Add-DotfilesPathPrepend (Join-Path $xdgData "mise\shims")
    }
}

# Re-ensure user/dotfiles bins stay on PATH even if mise hook-env restores __MISE_ORIG_PATH
Add-DotfilesPathPrepend (Join-Path $env:DOTFILES_DIR "bin")
Add-DotfilesPathPrepend (Join-Path $dotfilesHome ".local\bin")

# Initialize starship prompt if installed and terminal is not dumb
if ($env:TERM -ne "dumb" -and (Get-Command starship -ErrorAction SilentlyContinue)) {
    try {
        $starshipInit = (& starship init powershell 2>$null) -join "`n"
        if ($starshipInit) {
            Invoke-Expression $starshipInit
        }
    } catch {
        Write-Verbose "Keeping default prompt after starship init error: $_"
    }
}

# Load PowerShell helper functions and aliases
. (Join-Path $PSScriptRoot "helpers.ps1")
$psAliases = Join-Path $PSScriptRoot "aliases.ps1"
if (Test-Path -LiteralPath $psAliases -PathType Leaf) {
    . $psAliases
}

# Load overlay & post-init local PowerShell hooks
if ($env:DOTFILES_OVERLAY_DIR) {
    $overlayPs1 = Join-Path $env:DOTFILES_OVERLAY_DIR "profile.ps1"
    if (Test-Path -LiteralPath $overlayPs1 -PathType Leaf) {
        . $overlayPs1
    }
}

$localPostPs1 = Join-Path $xdgConfig "dotfiles\local.post.ps1"
if (Test-Path -LiteralPath $localPostPs1 -PathType Leaf) {
    . $localPostPs1
}
