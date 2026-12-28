# Cross-platform PowerShell helper functions for brandon-fox/dotfiles.

# Pinned release, verified by sha256. Bump with MISE_VERSION and hashes in bin/dotfiles-mise-bootstrap
# from https://github.com/jdx/mise/releases/download/v<version>/SHASUMS256.txt
$DotfilesMiseVersion = "2026.12.6"
$DotfilesMiseSha256 = @{
    "windows-x64"   = "fb7f1e496c64343c94170e21a21a2d8ec944df98930c3b608d043ed4281a85b2"
    "windows-arm64" = "73a65913a2c89a5b51b895409d29519f0faf358b196d17a2b03066aaed299246"
}

function Install-DotfilesMise {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$InstallDir)

    $target = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "windows-arm64" } else { "windows-x64" }
    $asset = "mise-v$DotfilesMiseVersion-$target.zip"
    $base = if ($env:MISE_DOWNLOAD_BASE) { $env:MISE_DOWNLOAD_BASE } else { "https://github.com/jdx/mise/releases/download" }
    $url = "$base/v$DotfilesMiseVersion/$asset"

    $workDir = Join-Path ([System.IO.Path]::GetTempPath()) ("dotfiles-mise-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $workDir -Force | Out-Null
    $zipPath = Join-Path $workDir $asset
    $prevProgress = $ProgressPreference
    try {
        # Windows PowerShell 5.1 defaults to old TLS and slows large downloads with its progress bar.
        $ProgressPreference = "SilentlyContinue"
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing -ErrorAction Stop

        $expected = $DotfilesMiseSha256[$target]
        $actual = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -ne $expected) {
            throw "sha256 mismatch for ${asset}: expected $expected, got $actual"
        }

        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
        try {
            foreach ($exe in @("mise.exe", "mise-shim.exe")) {
                $entry = $zip.GetEntry("mise/bin/$exe")
                if (-not $entry) { throw "$exe missing from $asset" }
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $workDir $exe), $true)
            }
        } finally {
            $zip.Dispose()
        }
        # Move only complete files into place, mise.exe last, so an interrupted run can be repeated.
        New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
        foreach ($exe in @("mise-shim.exe", "mise.exe")) {
            Move-Item -LiteralPath (Join-Path $workDir $exe) -Destination (Join-Path $InstallDir $exe) -Force
        }
    } finally {
        $ProgressPreference = $prevProgress
        Remove-Item -LiteralPath $workDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Output "Installed mise $DotfilesMiseVersion to $InstallDir"
}

function Get-DotfilesCommitsBehind {
    # Commits the clone is behind origin/main, or $null when unknown (offline, not on main, no git).
    param([string]$DotfilesDir = $env:DOTFILES_DIR)

    # The work profile follows releases, which only the bash commands know about (ADR 0011).
    if ($env:DOTFILES_PROFILE -eq "work") { return $null }
    if (-not $DotfilesDir -or -not (Test-Path -LiteralPath (Join-Path $DotfilesDir ".git"))) { return $null }
    $git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $git) { return $null }
    $prevEap = $ErrorActionPreference
    $prevPrompt = $env:GIT_TERMINAL_PROMPT
    try {
        $ErrorActionPreference = "Continue"
        $env:GIT_TERMINAL_PROMPT = "0"
        $branch = & $git.Source -C $DotfilesDir symbolic-ref --short -q HEAD 2>$null
        if ($branch -ne "main") { return $null }

        # A blocked network can hang git for minutes, so give the fetch ten seconds.
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $git.Source
        $psi.Arguments = "-C `"$DotfilesDir`" fetch --quiet origin main"
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardError = $true
        $proc = [System.Diagnostics.Process]::Start($psi)
        [void]$proc.StandardError.ReadToEndAsync()
        if (-not $proc.WaitForExit(10000)) {
            $proc.Kill()
            return $null
        }
        if ($proc.ExitCode -ne 0) { return $null }

        $count = & $git.Source -C $DotfilesDir rev-list --count HEAD..origin/main 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        return [int]$count
    } finally {
        $ErrorActionPreference = $prevEap
        $env:GIT_TERMINAL_PROMPT = $prevPrompt
    }
}

function Update-Dotfiles {
    # Fast-forward the clone to origin/main, then reinstall configs, agent context, and pinned tools.
    [CmdletBinding()]
    param(
        [string]$HomeDir = "",
        [string]$ProfilePath = ""
    )
    $root = if ($env:DOTFILES_DIR) { $env:DOTFILES_DIR } else { Split-Path -Parent $PSScriptRoot }
    $configHome = if ($HomeDir) { Join-Path $HomeDir ".config" } elseif ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $HOME ".config" }
    $savedProfile = Join-Path $configHome "dotfiles/profile"
    $activeProfile = $env:DOTFILES_PROFILE
    if (-not $activeProfile -and (Test-Path -LiteralPath $savedProfile)) {
        $activeProfile = (Get-Content -LiteralPath $savedProfile -Raw).Trim()
    }
    if ($activeProfile -eq "work") {
        throw "The work profile updates only to published releases. Nothing changed. Run dotfiles-update in Git Bash."
    }
    $branch = & git -C $root symbolic-ref --short -q HEAD
    if ($branch -ne "main") {
        throw "Dotfiles clone is on '$branch', not main. Nothing changed. Switch first: git -C `"$root`" switch main"
    }
    $before = & git -C $root rev-parse --short HEAD
    & git -C $root fetch --quiet origin main
    if ($LASTEXITCODE -ne 0) { throw "Could not reach origin. Nothing changed." }
    & git -C $root merge --ff-only --quiet origin/main
    if ($LASTEXITCODE -ne 0) {
        throw "Local commits or edits in $root block the update. Nothing changed. Check: git -C `"$root`" status"
    }
    $after = & git -C $root rev-parse --short HEAD

    $installArgs = @{ InstallMise = [bool](Resolve-MiseBinaryPath) }
    if ($HomeDir) { $installArgs["HomeDir"] = $HomeDir }
    if ($ProfilePath) { $installArgs["ProfilePath"] = $ProfilePath }
    & (Join-Path $root "install.ps1") @installArgs
    Write-Output "Dotfiles updated: $before -> $after. Open a new terminal to load it."
}

function Resolve-MiseBinaryPath {
    $app = Get-Command mise -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($app -and $app.Source) {
        return $app.Source
    }
    $dotfilesHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $localMise = Join-Path $dotfilesHome ".local\bin\mise.exe"
    if (Test-Path -LiteralPath $localMise -PathType Leaf) {
        return $localMise
    }
    return $null
}

function Resolve-DotfilesPython {
    foreach ($name in @("python3", "python")) {
        $cand = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cand -and $cand.Source) {
            $prevEap = $ErrorActionPreference
            try {
                $ErrorActionPreference = "Continue"
                & $cand.Source -c "import sys" 2>$null | Out-Null
                if ($LASTEXITCODE -eq 0) {
                    return $cand.Source
                }
            } catch {
                Write-Verbose "Skipping unusable Python candidate '$name': $_"
            } finally {
                $ErrorActionPreference = $prevEap
            }
        }
    }
    return $null
}

function Write-DotfilesUtf8NoBom {
    param(
        [string]$Path,
        [string]$Content
    )
    $parent = Split-Path -Parent $Path
    if ($parent -and -not (Test-Path -LiteralPath $parent -PathType Container)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Content, $utf8NoBom)
}

function Assert-DotfilesBlockWhole {
    # Everything after an unclosed block would count as ours and be deleted, so refuse to edit the file.
    param([string]$Path, [string]$Begin, [string]$End)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    $open = $false
    $damaged = $false
    foreach ($line in [System.IO.File]::ReadAllLines($Path)) {
        $text = $line.Trim(" `t")
        if ($text -eq $Begin) { $damaged = $damaged -or $open; $open = $true }
        if ($text -eq $End) { $damaged = $damaged -or -not $open; $open = $false }
    }
    if ($damaged -or $open) { throw "$Path has a damaged dotfiles block. It was not changed." }
}

function Update-DotfilesMarkdownBlock {
    param(
        [string]$TargetPath,
        [string]$ManagedContent,
        [switch]$DryRun
    )
    $beginMarker = "<!-- >>> brandon-fox/dotfiles >>> -->"
    $endMarker = "<!-- <<< brandon-fox/dotfiles <<< -->"
    Assert-DotfilesBlockWhole -Path $TargetPath -Begin $beginMarker -End $endMarker

    $kept = New-Object System.Collections.Generic.List[string]
    if (Test-Path -LiteralPath $TargetPath -PathType Leaf) {
        $raw = ([System.IO.File]::ReadAllText($TargetPath)) -replace "`r`n", "`n"
        $inBlock = $false
        foreach ($line in ($raw -split "`n")) {
            $trimmed = $line.Trim(" `t")
            if ($trimmed -eq $beginMarker) { $inBlock = $true; continue }
            if ($trimmed -eq $endMarker) { $inBlock = $false; continue }
            if (-not $inBlock) { $kept.Add($line) }
        }
    }

    while ($kept.Count -gt 0 -and $kept[$kept.Count - 1] -eq "") {
        $kept.RemoveAt($kept.Count - 1)
    }

    if ($kept.Count -gt 0) { $kept.Add("") }
    $kept.Add($beginMarker)
    foreach ($line in ((($ManagedContent -replace "`r`n", "`n").TrimEnd("`n")) -split "`n")) {
        $kept.Add($line)
    }
    $kept.Add($endMarker)
    $rendered = ($kept -join "`n") + "`n"

    if (-not $DryRun) {
        Write-DotfilesUtf8NoBom -Path $TargetPath -Content $rendered
    }
    return $rendered
}

function Sync-DotfilesSkillTree {
    param(
        [hashtable]$SkillsMap,
        [string]$TargetDir,
        [switch]$DryRun
    )
    $markerPath = Join-Path $TargetDir ".dotfiles-managed.json"
    $prevManaged = @()
    if (Test-Path -LiteralPath $markerPath -PathType Leaf) {
        try {
            $parsed = (Get-Content -LiteralPath $markerPath -Raw) | ConvertFrom-Json
            if ($parsed -and $parsed.managed) { $prevManaged = @($parsed.managed) }
        } catch {
            $prevManaged = @()
        }
    }

    $syncedNames = @()
    foreach ($name in ($SkillsMap.Keys | Sort-Object)) {
        $dest = Join-Path $TargetDir $name
        if (($prevManaged -contains $name) -or -not (Test-Path -LiteralPath $dest)) {
            $syncedNames += $name
        } else {
            Write-Warning "Kept your existing skill: $dest"
        }
    }
    $removed = @($prevManaged | Where-Object { -not $SkillsMap.ContainsKey($_) })

    if (-not $DryRun) {
        if (-not (Test-Path -LiteralPath $TargetDir -PathType Container)) {
            New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
        }
        foreach ($oldName in $removed) {
            $oldPath = Join-Path $TargetDir $oldName
            if (Test-Path -LiteralPath $oldPath) { Remove-Item -LiteralPath $oldPath -Recurse -Force }
        }
        $writeMarker = {
            param([string[]]$Names)
            $json = ([ordered]@{ managed = @($Names) } | ConvertTo-Json -Depth 4) -replace "`r`n", "`n"
            Write-DotfilesUtf8NoBom -Path $markerPath -Content ($json + "`n")
        }
        # Put each skill in place whole and record it at once, so a sync that stops half way can resume
        $placed = @($prevManaged | Where-Object { $syncedNames -contains $_ })
        foreach ($skillName in $syncedNames) {
            $dest = Join-Path $TargetDir $skillName
            $staged = "$dest.dotfiles-tmp"
            if (Test-Path -LiteralPath $staged) { Remove-Item -LiteralPath $staged -Recurse -Force }
            Copy-Item -LiteralPath $SkillsMap[$skillName] -Destination $staged -Recurse -Force
            if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
            Move-Item -LiteralPath $staged -Destination $dest
            if ($placed -notcontains $skillName) { $placed += $skillName; & $writeMarker $placed }
        }
        & $writeMarker $syncedNames
    }

    return [ordered]@{ synced = $syncedNames; removed = $removed }
}

function Update-GeminiSkillsJson {
    param(
        [string]$GeminiDir,
        [string]$CanonicalSkillsDir,
        [string]$HomeRoot,
        [switch]$DryRun
    )
    $cfgPath = Join-Path $GeminiDir "config\skills.json"
    $entryStr = if ($CanonicalSkillsDir -eq (Join-Path $HomeRoot ".config\agents\skills")) {
        "~/.config/agents/skills"
    } else {
        $CanonicalSkillsDir -replace "\\", "/"
    }

    $data = [ordered]@{}
    if (Test-Path -LiteralPath $cfgPath -PathType Leaf) {
        try {
            $loaded = (Get-Content -LiteralPath $cfgPath -Raw) | ConvertFrom-Json
            if ($loaded) {
                foreach ($prop in $loaded.PSObject.Properties) { $data[$prop.Name] = $prop.Value }
            }
        } catch {
            Write-Warning "Left $cfgPath alone: it is not a JSON object"
            return $cfgPath
        }
    }

    $entriesList = New-Object System.Collections.Generic.List[object]
    $hasEntry = $false
    if ($data.Contains("entries") -and $data["entries"]) {
        foreach ($item in @($data["entries"])) {
            $entriesList.Add($item)
            if ($item.path -eq $entryStr) { $hasEntry = $true }
        }
    }
    if (-not $hasEntry) { $entriesList.Add([ordered]@{ path = $entryStr }) }
    $data["entries"] = @($entriesList.ToArray())

    if (-not $DryRun) {
        $jsonText = (($data | ConvertTo-Json -Depth 6) -replace "`r`n", "`n") + "`n"
        Write-DotfilesUtf8NoBom -Path $cfgPath -Content $jsonText
    }
    return $cfgPath
}

function Sync-DotfilesAgentsFallback {
    param(
        [string]$DotfilesDir,
        [string]$HomeRoot,
        [string]$XdgConfig,
        [string]$ProfileName,
        [string]$OverlayDir,
        [string]$RawAgents,
        [bool]$PersistAgents,
        [switch]$DryRun
    )
    if (-not $ProfileName) {
        $profileFile = Join-Path $XdgConfig "dotfiles\profile"
        if ($env:DOTFILES_PROFILE) {
            $ProfileName = $env:DOTFILES_PROFILE
        } elseif (Test-Path -LiteralPath $profileFile -PathType Leaf) {
            $ProfileName = (Get-Content -LiteralPath $profileFile -Raw).Trim()
        } else {
            $ProfileName = "personal"
        }
    }
    if (@("personal", "work", "devcontainer") -notcontains $ProfileName) {
        throw "Invalid profile '$ProfileName'"
    }
    if (-not $OverlayDir) {
        $defaultOverlay = Join-Path $XdgConfig "dotfiles\overlay"
        if ($env:DOTFILES_OVERLAY_DIR) {
            $OverlayDir = $env:DOTFILES_OVERLAY_DIR
        } elseif (Test-Path -LiteralPath $defaultOverlay -PathType Container) {
            $OverlayDir = $defaultOverlay
        }
    }

    $validAgents = @("claude", "gemini", "codex")
    $agentsFile = Join-Path $XdgConfig "dotfiles\agents"
    if ($null -eq $RawAgents -and (Test-Path -LiteralPath $agentsFile -PathType Leaf)) {
        $RawAgents = (Get-Content -LiteralPath $agentsFile -Raw)
    }
    $selectedAgents = @()
    if ($null -ne $RawAgents) {
        $cleaned = $RawAgents.Trim().ToLowerInvariant()
        if ($cleaned -eq "all") {
            $selectedAgents = $validAgents
        } elseif ($cleaned -ne "" -and $cleaned -ne "none") {
            $dedup = New-Object System.Collections.Generic.List[string]
            foreach ($part in ($cleaned -split '[,\s]+')) {
                $item = $part.Trim()
                if (-not $item) { continue }
                if ($validAgents -notcontains $item) { throw "Unknown agent harness '$item'" }
                if (-not $dedup.Contains($item)) { $dedup.Add($item) }
            }
            $selectedAgents = @($dedup.ToArray())
        }
        if ($PersistAgents -and -not $DryRun) {
            $payload = if ($selectedAgents.Count -gt 0) { ($selectedAgents -join ",") + "`n" } else { "" }
            Write-DotfilesUtf8NoBom -Path $agentsFile -Content $payload
        }
    }

    $ctxParts = New-Object System.Collections.Generic.List[string]
    $ctxFiles = @((Join-Path $DotfilesDir "context\base.md"), (Join-Path $DotfilesDir "context\profiles\$ProfileName.md"))
    if ($OverlayDir) { $ctxFiles += (Join-Path $OverlayDir "context.md") }
    $ctxFiles += (Join-Path $XdgConfig "dotfiles\context.local.md")
    foreach ($cf in $ctxFiles) {
        if ($cf -and (Test-Path -LiteralPath $cf -PathType Leaf)) {
            $txt = (([System.IO.File]::ReadAllText($cf)) -replace "`r`n", "`n").Trim()
            if ($txt) { $ctxParts.Add($txt) }
        }
    }
    $composed = if ($ctxParts.Count -gt 0) { ($ctxParts -join "`n`n") + "`n" } else { "" }

    $skillsMap = @{}
    $roots = @((Join-Path $DotfilesDir "skills"))
    if ($OverlayDir -and (Test-Path -LiteralPath (Join-Path $OverlayDir "skills") -PathType Container)) {
        $roots += (Join-Path $OverlayDir "skills")
    }
    foreach ($root in $roots) {
        if (-not (Test-Path -LiteralPath $root -PathType Container)) { continue }
        foreach ($dir in (Get-ChildItem -LiteralPath $root -Directory | Sort-Object Name)) {
            if (Test-Path -LiteralPath (Join-Path $dir.FullName "SKILL.md") -PathType Leaf) {
                $skillsMap[$dir.Name] = $dir.FullName
            }
        }
    }

    $canonicalDir = Join-Path $XdgConfig "agents"
    $canonicalContext = Join-Path $canonicalDir "AGENTS.md"
    $canonicalSkills = Join-Path $canonicalDir "skills"
    [void](Update-DotfilesMarkdownBlock -TargetPath $canonicalContext -ManagedContent $composed -DryRun:$DryRun)
    $canonicalRes = Sync-DotfilesSkillTree -SkillsMap $skillsMap -TargetDir $canonicalSkills -DryRun:$DryRun

    $harnessSpecs = @{
        claude = @(".claude", "CLAUDE.md")
        gemini = @(".gemini", "GEMINI.md")
        codex  = @(".codex", "AGENTS.md")
    }
    $harnesses = [ordered]@{}
    foreach ($agent in $selectedAgents) {
        $dirRel, $ctxName = $harnessSpecs[$agent]
        $harnessDir = Join-Path $HomeRoot $dirRel
        [void](Update-DotfilesMarkdownBlock -TargetPath (Join-Path $harnessDir $ctxName) -ManagedContent $composed -DryRun:$DryRun)
        if ($agent -eq "gemini") {
            [void](Update-GeminiSkillsJson -GeminiDir $harnessDir -CanonicalSkillsDir $canonicalSkills -HomeRoot $HomeRoot -DryRun:$DryRun)
        }
        $harnesses[$agent] = Sync-DotfilesSkillTree -SkillsMap $skillsMap -TargetDir (Join-Path $harnessDir "skills") -DryRun:$DryRun
    }

    return [ordered]@{
        profile              = $ProfileName
        overlay_dir          = $OverlayDir
        canonical_context    = $canonicalContext
        canonical_skills_dir = $canonicalSkills
        skills               = @($canonicalRes.synced)
        agents               = @($selectedAgents)
        harnesses            = $harnesses
        dry_run              = [bool]$DryRun
    }
}

function Sync-DotfilesAgents {
    [CmdletBinding()]
    param(
        [string]$DotfilesDir = $env:DOTFILES_DIR,
        [string]$HomeDir = "",
        [string]$ProfileName = "",
        [string]$OverlayDir = "",
        [object]$Agents = "",
        [switch]$AgentsSpecified,
        [switch]$DryRun,
        [switch]$AsJson
    )

    if ($Agents -is [System.Array]) {
        $Agents = ($Agents | ForEach-Object { [string]$_ }) -join ","
    } elseif ($null -eq $Agents) {
        $Agents = ""
    } else {
        $Agents = [string]$Agents
    }

    if (-not $DotfilesDir) { $DotfilesDir = Split-Path -Parent $PSScriptRoot }
    $homeRoot = if ($HomeDir) { $HomeDir } elseif ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $xdgConfig = if ($HomeDir) { Join-Path $homeRoot ".config" } elseif ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $homeRoot ".config" }
    $agentsProvided = ($AgentsSpecified -or $PSBoundParameters.ContainsKey("Agents"))

    $pyExe = Resolve-DotfilesPython
    $syncPy = Join-Path $DotfilesDir "scripts\sync_agents.py"
    if ($pyExe -and (Test-Path -LiteralPath $syncPy -PathType Leaf)) {
        $pyArgs = @($syncPy, "sync", "--json", "--dotfiles-dir", $DotfilesDir)
        if ($ProfileName) { $pyArgs += @("--profile", $ProfileName) }
        if ($OverlayDir) { $pyArgs += @("--overlay", $OverlayDir) }
        if ($agentsProvided) {
            $agentArg = if ([string]::IsNullOrWhiteSpace($Agents)) { "none" } else { $Agents }
            $pyArgs += @("--agents", $agentArg)
        }
        if ($DryRun) { $pyArgs += "--dry-run" }

        $prev = @{
            USERPROFILE     = $env:USERPROFILE
            HOME            = $env:HOME
            XDG_CONFIG_HOME = $env:XDG_CONFIG_HOME
        }
        $prevEap = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $env:USERPROFILE = $homeRoot
            $env:HOME = $homeRoot
            $env:XDG_CONFIG_HOME = $xdgConfig
            $outLines = & $pyExe @pyArgs 2>&1
            $exitCode = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
            foreach ($k in $prev.Keys) {
                if ($null -eq $prev[$k]) {
                    Remove-Item "Env:$k" -ErrorAction SilentlyContinue
                } else {
                    Set-Item "Env:$k" $prev[$k]
                }
            }
        }
        $joined = ($outLines | ForEach-Object { [string]$_ }) -join "`n"
        if ($exitCode -ne 0) { throw $joined }
        if ($AsJson) { return $joined }
        return ($joined | ConvertFrom-Json)
    }

    $rawAgents = if ($agentsProvided) { $Agents } elseif ($env:DOTFILES_AGENTS) { $env:DOTFILES_AGENTS } else { $null }
    $fallbackOut = Sync-DotfilesAgentsFallback `
        -DotfilesDir $DotfilesDir `
        -HomeRoot $homeRoot `
        -XdgConfig $xdgConfig `
        -ProfileName $ProfileName `
        -OverlayDir $OverlayDir `
        -RawAgents $rawAgents `
        -PersistAgents:$agentsProvided `
        -DryRun:$DryRun
    if ($AsJson) { return ($fallbackOut | ConvertTo-Json -Depth 6) }
    return [pscustomobject]$fallbackOut
}

function Get-DotfilesStatus {
    [CmdletBinding()]
    param([switch]$AsJson)

    $dotfilesHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $xdgConfig = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $dotfilesHome ".config" }

    $misePath = Resolve-MiseBinaryPath
    $gitCmd = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $uvCmd = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1

    $agentsMd = Join-Path $xdgConfig "agents\AGENTS.md"
    $agentsSkillsDir = Join-Path $xdgConfig "agents\skills"
    $skillsCount = 0
    if (Test-Path -LiteralPath $agentsSkillsDir -PathType Container) {
        $skillsCount = @(Get-ChildItem -LiteralPath $agentsSkillsDir -Directory | Where-Object {
            Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf
        }).Count
    }

    $behind = Get-DotfilesCommitsBehind
    if ($behind -and -not $AsJson) {
        Write-Warning "Dotfiles are $behind commit(s) behind main. Run dupdate (Update-Dotfiles)."
    }

    $status = [ordered]@{
        os              = "windows"
        pwsh            = $PSVersionTable.PSVersion.ToString()
        dotfilesDir     = $env:DOTFILES_DIR
        profile         = $env:DOTFILES_PROFILE
        overlayDir      = $env:DOTFILES_OVERLAY_DIR
        overlayActive   = [bool]($env:DOTFILES_OVERLAY_DIR -and (Test-Path -LiteralPath $env:DOTFILES_OVERLAY_DIR))
        caBundle        = $env:DOTFILES_CA_BUNDLE
        caBundleOk      = [bool]($env:DOTFILES_CA_BUNDLE -and (Test-Path -LiteralPath $env:DOTFILES_CA_BUNDLE -PathType Leaf))
        proxyActive     = [bool]($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:http_proxy -or $env:https_proxy)
        noProxy         = $env:NO_PROXY
        misePath        = $misePath
        gitPath         = if ($gitCmd) { $gitCmd.Source } else { $null }
        uvPath          = if ($uvCmd) { $uvCmd.Source } else { $null }
        agentsContextOk = [bool](Test-Path -LiteralPath $agentsMd -PathType Leaf)
        skillsCount     = $skillsCount
        commitsBehind   = $behind
    }

    if ($AsJson) { return ($status | ConvertTo-Json -Depth 4) }
    return [pscustomobject]$status
}

Set-Alias -Name dotfiles-doctor-ps -Value Get-DotfilesStatus -Scope Global

function Test-DotfilesSetup {
    [CmdletBinding()]
    param(
        [switch]$AsJson,
        [switch]$Strict,
        [string]$HomeDir = ""
    )

    $homeRoot = if ($HomeDir) { $HomeDir } elseif ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $xdgConfig = if ($HomeDir) { Join-Path $homeRoot ".config" } elseif ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $homeRoot ".config" }

    $checks = New-Object System.Collections.Generic.List[object]
    function Add-Check {
        param([string]$Name, [string]$Status, [string]$Detail)
        $checks.Add([ordered]@{ name = $Name; status = $Status; detail = $Detail })
    }

    if ($PSVersionTable.PSVersion.Major -ge 7) {
        Add-Check "powershell_version" "pass" ("PowerShell " + $PSVersionTable.PSVersion.ToString())
    } else {
        Add-Check "powershell_version" "warn" ("Windows PowerShell " + $PSVersionTable.PSVersion.ToString() + " (install pwsh 7+ for mise chpwd)")
    }

    if ($env:DOTFILES_DIR -and (Test-Path -LiteralPath (Join-Path $env:DOTFILES_DIR "powershell\profile.ps1") -PathType Leaf)) {
        Add-Check "dotfiles_dir" "pass" $env:DOTFILES_DIR
    } else {
        Add-Check "dotfiles_dir" "fail" "DOTFILES_DIR missing or invalid"
    }

    $miseCfg = Join-Path $xdgConfig "mise\config.toml"
    if (Test-Path -LiteralPath $miseCfg -PathType Leaf) { Add-Check "mise_config" "pass" $miseCfg }
    else { Add-Check "mise_config" "fail" "Missing $miseCfg" }

    $gitconfig = Join-Path $homeRoot ".gitconfig"
    if ((Test-Path -LiteralPath $gitconfig -PathType Leaf) -and ((Get-Content -LiteralPath $gitconfig -Raw) -match "/config/git/(config|defaults)\b")) {
        Add-Check "git_include" "pass" $gitconfig
    } else {
        Add-Check "git_include" "fail" "Missing dotfiles include in $gitconfig"
    }

    $agentsMd = Join-Path $xdgConfig "agents\AGENTS.md"
    if (Test-Path -LiteralPath $agentsMd -PathType Leaf) { Add-Check "agents_context" "pass" $agentsMd }
    else { Add-Check "agents_context" "fail" "Missing $agentsMd" }

    $agentsSkillsDir = Join-Path $xdgConfig "agents\skills"
    $skillsCount = 0
    if (Test-Path -LiteralPath $agentsSkillsDir -PathType Container) {
        $skillsCount = @(Get-ChildItem -LiteralPath $agentsSkillsDir -Directory | Where-Object {
            Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf
        }).Count
    }
    if ($skillsCount -ge 6) {
        Add-Check "agents_skills" "pass" ("{0} skills synced" -f $skillsCount)
    } else {
        Add-Check "agents_skills" "fail" ("Expected >=6 skills in {0} (found {1})" -f $agentsSkillsDir, $skillsCount)
    }

    $miseBin = Resolve-MiseBinaryPath
    if ($miseBin) { Add-Check "mise_binary" "pass" $miseBin }
    else { Add-Check "mise_binary" "warn" "mise not installed" }

    $missingAliases = @()
    foreach ($fn in @("mr", "mh", "ddoc", "dagents")) {
        if (-not (Get-Command $fn -ErrorAction SilentlyContinue)) { $missingAliases += $fn }
    }
    if ($missingAliases.Count -eq 0) {
        Add-Check "aliases" "pass" "mr, mh, ddoc, dagents loaded"
    } else {
        Add-Check "aliases" "fail" ("Missing: " + ($missingAliases -join ", "))
    }

    if ($env:DOTFILES_CA_BUNDLE) {
        if (Test-Path -LiteralPath $env:DOTFILES_CA_BUNDLE -PathType Leaf) {
            Add-Check "ca_bundle" "pass" $env:DOTFILES_CA_BUNDLE
        } else {
            Add-Check "ca_bundle" "fail" ("Unreadable CA bundle: " + $env:DOTFILES_CA_BUNDLE)
        }
    } else {
        Add-Check "ca_bundle" "pass" "not configured"
    }

    if ($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:http_proxy -or $env:https_proxy) {
        $np = if ($env:NO_PROXY) { $env:NO_PROXY } else { $env:no_proxy }
        if ($np -and $np.Contains("localhost") -and $np.Contains("127.0.0.1")) {
            Add-Check "no_proxy" "pass" $np
        } else {
            Add-Check "no_proxy" "warn" "NO_PROXY missing localhost or 127.0.0.1"
        }
    }

    $failed = @($checks | Where-Object { $_.status -eq "fail" }).Count
    $warned = @($checks | Where-Object { $_.status -eq "warn" }).Count
    $ok = ($failed -eq 0) -and (-not $Strict -or $warned -eq 0)

    $result = [ordered]@{
        ok       = $ok
        passed   = @($checks | Where-Object { $_.status -eq "pass" }).Count
        warnings = $warned
        failed   = $failed
        checks   = $checks
    }

    if ($AsJson) { return ($result | ConvertTo-Json -Depth 5) }

    foreach ($c in $checks) {
        $tag = $c.status.ToUpper().PadRight(4)
        Write-Output ("[{0}] {1,-20} {2}" -f $tag, $c.name, $c.detail)
    }
    Write-Output ("Summary: passed={0} warnings={1} failed={2} ok={3}" -f $result.passed, $result.warnings, $result.failed, $result.ok)
    return $ok
}

Set-Alias -Name dotfiles-verify-ps -Value Test-DotfilesSetup -Scope Global

function Get-ProxyStatus {
    [ordered]@{
        HTTP_PROXY         = $env:HTTP_PROXY
        HTTPS_PROXY        = $env:HTTPS_PROXY
        NO_PROXY           = $env:NO_PROXY
        DOTFILES_CA_BUNDLE = $env:DOTFILES_CA_BUNDLE
    }
}

function Clear-ProxyEnv {
    foreach ($varName in @("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")) {
        Remove-Item "Env:$varName" -ErrorAction SilentlyContinue
    }
    Write-Output "Cleared proxy environment variables for current PowerShell session."
}

function Get-PathList {
    $env:PATH -split [System.IO.Path]::PathSeparator | Where-Object { $_ }
}
