[CmdletBinding()]
param(
    [ValidateSet("personal", "work", "devcontainer")]
    [string]$ProfileName = "",
    [string]$Overlay = "",
    [object]$Agents = "",
    [switch]$InstallMise,
    [switch]$DryRun,
    [string]$HomeDir = "",
    [string]$ProfilePath = ""
)

$ErrorActionPreference = "Stop"

$DotfilesDir = $PSScriptRoot
if (-not $HomeDir) {
    $HomeDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
}
if (-not $ProfilePath) {
    $ProfilePath = $PROFILE.CurrentUserAllHosts
    if (-not $ProfilePath) {
        $ProfilePath = Join-Path $HomeDir "Documents\WindowsPowerShell\profile.ps1"
    }
}

$XdgConfig = Join-Path $HomeDir ".config"
$DotfilesCfgDir = Join-Path $XdgConfig "dotfiles"
$MiseCfgDir = Join-Path $XdgConfig "mise"
$GitCfgDir = Join-Path $XdgConfig "git"
$LocalBinDir = Join-Path $HomeDir ".local\bin"

function Invoke-EnsureDir {
    param([string]$Path)
    if ($DryRun) {
        Write-Output "[dry-run] mkdir $Path"
        return
    }
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Test-ShippedVersion {
    # True when the installed file is byte-identical to a committed version of the repo file.
    param([string]$Path, [string]$Source)
    if (-not (Get-Command git -CommandType Application -ErrorAction SilentlyContinue)) { return $false }
    $prevEap = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $blob = & git hash-object --no-filters $Path 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $blob) { return $false }
        $rel = $Source.Substring($DotfilesDir.Length).TrimStart("\", "/") -replace "\\", "/"
        $commit = & git -C $DotfilesDir log -1 --format=%H "--find-object=$blob" HEAD -- $rel 2>$null
        return [bool]$commit
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

function Copy-ManagedFile {
    param(
        [string]$Source,
        [string]$Destination
    )
    if ($DryRun) {
        Write-Output "[dry-run] copy $Source -> $Destination"
        return
    }
    Invoke-EnsureDir (Split-Path -Parent $Destination)
    if (Test-Path -LiteralPath $Destination -PathType Leaf) {
        $srcHash = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash
        $dstHash = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash
        if ($srcHash -eq $dstHash) {
            return
        }
        # Never discard an edit: unedited older versions are in git, anything else gets its own backup.
        if (-not (Test-ShippedVersion -Path $Destination -Source $Source)) {
            $bak = "$Destination.bak"
            $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
            $n = 0
            while (Test-Path -LiteralPath $bak) {
                $bak = "$Destination.bak.$stamp" + $(if ($n) { ".$n" })
                $n++
            }
            Move-Item -LiteralPath $Destination -Destination $bak
            Write-Output "Kept your edited copy: $bak"
        }
    }
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
}

function Update-ManagedProfileBlock {
    param(
        [string]$TargetProfile,
        [string]$DotfilesRoot
    )
    if ($DryRun) {
        Write-Output "[dry-run] update managed block in $TargetProfile"
        return
    }

    Invoke-EnsureDir (Split-Path -Parent $TargetProfile)
    $keptLines = New-Object System.Collections.Generic.List[string]
    if (Test-Path -LiteralPath $TargetProfile -PathType Leaf) {
        $inBlock = $false
        foreach ($line in (Get-Content -LiteralPath $TargetProfile)) {
            if ($line.Trim(" `t") -eq $beginMarker) {
                $inBlock = $true
                continue
            }
            if ($line.Trim(" `t") -eq $endMarker) {
                $inBlock = $false
                continue
            }
            if (-not $inBlock) {
                $keptLines.Add($line)
            }
        }
    }

    while ($keptLines.Count -gt 0 -and $keptLines[$keptLines.Count - 1] -eq "") {
        $keptLines.RemoveAt($keptLines.Count - 1)
    }

    $psEntrypoint = Join-Path $DotfilesRoot "powershell\profile.ps1"
    if ($keptLines.Count -gt 0) {
        $keptLines.Add("")
    }
    $keptLines.Add($beginMarker)
    $keptLines.Add("`$env:DOTFILES_DIR = `"$DotfilesRoot`"")
    $keptLines.Add("if (Test-Path -LiteralPath `"$psEntrypoint`") { . `"$psEntrypoint`" }")
    $keptLines.Add($endMarker)

    Set-Content -LiteralPath $TargetProfile -Value $keptLines -Encoding UTF8
}

function Update-GitConfigInclude {
    param(
        [string]$HomeRoot,
        [string]$DotfilesRoot
    )
    $gitconfig = Join-Path $HomeRoot ".gitconfig"
    $includePath = (($DotfilesRoot -replace "\\", "/") + "/config/git/defaults")

    if ($DryRun) {
        Write-Output "[dry-run] ensure [include] path = $includePath in $gitconfig"
        return
    }

    if (Test-Path -LiteralPath $gitconfig -PathType Leaf) {
        $raw = Get-Content -LiteralPath $gitconfig -Raw
        if ($raw -and $raw -match ([regex]::Escape(($DotfilesRoot -replace "\\", "/") + "/config/git/") + "(config|defaults)\b")) {
            return
        }
    }

    # First in the file, so any value already set below it wins
    $snippet = "[include]`r`n`tpath = $includePath`r`n"
    # Your own overlay and local file go last, so they still win
    $own = "`r`n[include]`r`n`tpath = ~/.config/dotfiles/overlay/gitconfig`r`n`tpath = ~/.config/git/config.local`r`n"
    $existing = ""
    if (Test-Path -LiteralPath $gitconfig -PathType Leaf) {
        $existing = [System.IO.File]::ReadAllText($gitconfig)
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($gitconfig, ($snippet + $existing + $own), $utf8NoBom)
}

. (Join-Path $DotfilesDir "powershell\helpers.ps1")
$beginMarker = "# >>> brandon-fox/dotfiles >>>"
$endMarker = "# <<< brandon-fox/dotfiles <<<"
# Before the first change, so a damaged profile never leaves a partial install
Assert-DotfilesBlockWhole -Path $ProfilePath -Begin $beginMarker -End $endMarker

# 1. Create directories
foreach ($d in @($DotfilesCfgDir, $MiseCfgDir, $GitCfgDir, $LocalBinDir)) {
    Invoke-EnsureDir $d
}

# 2. Write profile
$profileFile = Join-Path $DotfilesCfgDir "profile"
if (-not $ProfileName -and -not (Test-Path -LiteralPath $profileFile)) {
    $ProfileName = "personal"
}
if ($ProfileName) {
    if ($DryRun) {
        Write-Output "[dry-run] write profile '$ProfileName' -> $profileFile"
    } else {
        Set-Content -LiteralPath $profileFile -Value $ProfileName -Encoding ASCII
    }
}

# 3. Copy managed config files (symlink-free on Windows)
foreach ($cfg in (Get-ChildItem -Path (Join-Path $DotfilesDir "config\mise") -Filter "config*.toml")) {
    Copy-ManagedFile -Source $cfg.FullName -Destination (Join-Path $MiseCfgDir $cfg.Name)
}
Copy-ManagedFile -Source (Join-Path $DotfilesDir "config\git\ignore") -Destination (Join-Path $GitCfgDir "ignore")
Copy-ManagedFile -Source (Join-Path $DotfilesDir "config\starship\starship.toml") -Destination (Join-Path $XdgConfig "starship.toml")

# 4. Update PowerShell profile managed block
Update-ManagedProfileBlock -TargetProfile $ProfilePath -DotfilesRoot $DotfilesDir

# 5. Wire gitconfig include
Update-GitConfigInclude -HomeRoot $HomeDir -DotfilesRoot $DotfilesDir

# 6. Attach private overlay if requested
$resolvedOverlay = ""
if ($Overlay) {
    if (-not (Test-Path -LiteralPath $Overlay -PathType Container)) {
        throw "Overlay directory does not exist: $Overlay"
    }
    $resolvedOverlay = (Resolve-Path -LiteralPath $Overlay).Path
    $localPs1 = Join-Path $DotfilesCfgDir "local.ps1"
    $localEnv = Join-Path $DotfilesCfgDir "local.env"
    if ($DryRun) {
        Write-Output "[dry-run] attach overlay $resolvedOverlay"
    } else {
        $psLines = @()
        if (Test-Path -LiteralPath $localPs1 -PathType Leaf) {
            $psLines = @(Get-Content -LiteralPath $localPs1 | Where-Object { $_ -notmatch '^\$env:DOTFILES_OVERLAY_DIR' })
        }
        $psLines += "`$env:DOTFILES_OVERLAY_DIR = `"$resolvedOverlay`""
        Set-Content -LiteralPath $localPs1 -Value $psLines -Encoding UTF8

        $unixOverlay = $resolvedOverlay -replace "\\", "/"
        $envLines = @()
        if (Test-Path -LiteralPath $localEnv -PathType Leaf) {
            $envLines = @(Get-Content -LiteralPath $localEnv | Where-Object { $_ -notmatch '^export DOTFILES_OVERLAY_DIR=' })
        }
        $envLines += "export DOTFILES_OVERLAY_DIR=`"$unixOverlay`""
        Set-Content -LiteralPath $localEnv -Value $envLines -Encoding ASCII

        $overlayCfgCopyDir = Join-Path $DotfilesCfgDir "overlay"
        $overlayGitCfg = Join-Path $resolvedOverlay "gitconfig"
        if (Test-Path -LiteralPath $overlayGitCfg -PathType Leaf) {
            Invoke-EnsureDir $overlayCfgCopyDir
            Copy-Item -LiteralPath $overlayGitCfg -Destination (Join-Path $overlayCfgCopyDir "gitconfig") -Force
        }
    }
}

# 7. Sync canonical ~/.config/agents context & skills (and opt-in harnesses)
$syncParams = @{
    DotfilesDir = $DotfilesDir
    HomeDir     = $HomeDir
    DryRun      = [bool]$DryRun
}
if ($ProfileName) {
    $syncParams["ProfileName"] = $ProfileName
}
if ($resolvedOverlay) {
    $syncParams["OverlayDir"] = $resolvedOverlay
}
if ($PSBoundParameters.ContainsKey("Agents")) {
    $syncParams["Agents"] = $Agents
    $syncParams["AgentsSpecified"] = $true
}
[void](Sync-DotfilesAgents @syncParams)

# 8. Optional user-space mise install, then trust dotfiles config and install the profile's tools
if ($InstallMise) {
    if ($DryRun) {
        Write-Output "[dry-run] install mise if missing, then the profile's pinned tools"
    } elseif (-not (Resolve-MiseBinaryPath)) {
        Install-DotfilesMise -InstallDir $LocalBinDir
    }
}
$miseBin = Resolve-MiseBinaryPath
if (-not $miseBin -and (Test-Path -LiteralPath (Join-Path $LocalBinDir "mise.exe") -PathType Leaf)) {
    $miseBin = Join-Path $LocalBinDir "mise.exe"
}
if ($miseBin -and -not $DryRun) {
    try {
        & $miseBin trust $DotfilesDir 2>$null | Out-Null
    } catch {
        Write-Verbose "Ignoring non-fatal mise trust failure during bootstrap: $_"
    }
}

if ($InstallMise -and -not $DryRun) {
    # Run from $HomeDir so only the global config applies, not a repo's own mise.toml.
    # Same precedence as the shell: explicit parameter, then environment, then the saved profile.
    $toolsProfile = @($ProfileName, $env:MISE_ENV, $env:DOTFILES_PROFILE) | Where-Object { $_ } | Select-Object -First 1
    if (-not $toolsProfile) { $toolsProfile = (Get-Content -LiteralPath $profileFile -Raw).Trim() }
    $prevEnv = @{ MISE_ENV = $env:MISE_ENV; DOTFILES_DIR = $env:DOTFILES_DIR }
    Push-Location -LiteralPath $HomeDir
    try {
        $env:MISE_ENV = $toolsProfile
        $env:DOTFILES_DIR = $DotfilesDir
        $ErrorActionPreference = "Continue"
        & $miseBin install
        $miseExit = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = "Stop"
        $env:MISE_ENV = $prevEnv.MISE_ENV
        $env:DOTFILES_DIR = $prevEnv.DOTFILES_DIR
        Pop-Location
    }
    if ($miseExit -ne 0) {
        throw "Configs are installed, but mise could not install every tool (exit $miseExit). Re-run: mise install"
    }
}

Write-Output "Dotfiles installed (Windows PowerShell) from $DotfilesDir"
Write-Output "Reload your PowerShell profile or run: . `"$ProfilePath`""
