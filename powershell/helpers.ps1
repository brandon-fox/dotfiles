# Cross-platform PowerShell helper functions for brandon-fox/dotfiles.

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

function Update-DotfilesMarkdownBlock {
    param(
        [string]$TargetPath,
        [string]$ManagedContent,
        [switch]$DryRun
    )
    $beginMarker = "<!-- >>> brandon-fox/dotfiles >>> -->"
    $endMarker = "<!-- <<< brandon-fox/dotfiles <<< -->"

    $kept = New-Object System.Collections.Generic.List[string]
    if (Test-Path -LiteralPath $TargetPath -PathType Leaf) {
        $raw = ([System.IO.File]::ReadAllText($TargetPath)) -replace "`r`n", "`n"
        $inBlock = $false
        foreach ($line in ($raw -split "`n")) {
            $trimmed = $line.Trim()
            if ($trimmed -eq $beginMarker) {
                $inBlock = $true
                continue
            }
            if ($trimmed -eq $endMarker) {
                $inBlock = $false
                continue
            }
            if (-not $inBlock) {
                $kept.Add($line)
            }
        }
    }

    while ($kept.Count -gt 0 -and $kept[$kept.Count - 1] -eq "") {
        $kept.RemoveAt($kept.Count - 1)
    }

    if ($kept.Count -gt 0) {
        $kept.Add("")
    }
    $kept.Add($beginMarker)
    $normManaged = ($ManagedContent -replace "`r`n", "`n").TrimEnd("`n")
    foreach ($line in ($normManaged -split "`n")) {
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
            if ($parsed -and $parsed.managed) {
                $prevManaged = @($parsed.managed)
            }
        } catch {
            $prevManaged = @()
        }
    }

    $syncedNames = @($SkillsMap.Keys | Sort-Object)
    $removed = @($prevManaged | Where-Object { $syncedNames -notcontains $_ })

    if (-not $DryRun) {
        if (-not (Test-Path -LiteralPath $TargetDir -PathType Container)) {
            New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
        }
        foreach ($oldName in $removed) {
            $oldPath = Join-Path $TargetDir $oldName
            if (Test-Path -LiteralPath $oldPath) {
                Remove-Item -LiteralPath $oldPath -Recurse -Force
            }
        }
        foreach ($skillName in $syncedNames) {
            $src = $SkillsMap[$skillName]
            $dest = Join-Path $TargetDir $skillName
            if (Test-Path -LiteralPath $dest) {
                Remove-Item -LiteralPath $dest -Recurse -Force
            }
            Copy-Item -LiteralPath $src -Destination $dest -Recurse -Force
        }
        $markerJson = ([ordered]@{ managed = @($syncedNames) } | ConvertTo-Json -Depth 4) -replace "`r`n", "`n"
        Write-DotfilesUtf8NoBom -Path $markerPath -Content ($markerJson + "`n")
    }

    return [ordered]@{
        synced  = $syncedNames
        removed = $removed
    }
}

function Update-GeminiSkillsJson {
    param(
        [string]$GeminiDir,
        [string]$CanonicalSkillsDir,
        [string]$HomeRoot,
        [switch]$DryRun
    )
    $cfgPath = Join-Path $GeminiDir "config\skills.json"
    $defaultCanonical = Join-Path $HomeRoot ".config\agents\skills"
    $entryStr = if ($CanonicalSkillsDir -eq $defaultCanonical) {
        "~/.config/agents/skills"
    } else {
        $CanonicalSkillsDir -replace "\\", "/"
    }

    $data = [ordered]@{}
    if (Test-Path -LiteralPath $cfgPath -PathType Leaf) {
        try {
            $loaded = (Get-Content -LiteralPath $cfgPath -Raw) | ConvertFrom-Json
            if ($loaded) {
                foreach ($prop in $loaded.PSObject.Properties) {
                    $data[$prop.Name] = $prop.Value
                }
            }
        } catch {
            $data = [ordered]@{}
        }
    }

    $entriesList = New-Object System.Collections.Generic.List[object]
    $hasEntry = $false
    if ($data.Contains("entries") -and $data["entries"]) {
        foreach ($item in @($data["entries"])) {
            $entriesList.Add($item)
            if ($item.path -eq $entryStr) {
                $hasEntry = $true
            }
        }
    }
    if (-not $hasEntry) {
        $entriesList.Add([ordered]@{ path = $entryStr })
    }
    $data["entries"] = @($entriesList.ToArray())

    if (-not $DryRun) {
        $jsonText = (($data | ConvertTo-Json -Depth 6) -replace "`r`n", "`n") + "`n"
        Write-DotfilesUtf8NoBom -Path $cfgPath -Content $jsonText
    }
    return $cfgPath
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

    if (-not $DotfilesDir) {
        $DotfilesDir = Split-Path -Parent $PSScriptRoot
    }
    $homeRoot = if ($HomeDir) { $HomeDir } elseif ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $xdgConfig = if ($HomeDir) { Join-Path $homeRoot ".config" } elseif ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $homeRoot ".config" }

    if (-not $ProfileName) {
        if ($env:DOTFILES_PROFILE) {
            $ProfileName = $env:DOTFILES_PROFILE
        } else {
            $profileFile = Join-Path $xdgConfig "dotfiles\profile"
            if (Test-Path -LiteralPath $profileFile -PathType Leaf) {
                $ProfileName = (Get-Content -LiteralPath $profileFile -Raw).Trim()
            } else {
                $ProfileName = "personal"
            }
        }
    }
    if (@("personal", "work", "devcontainer") -notcontains $ProfileName) {
        throw "Invalid profile '$ProfileName'"
    }

    if (-not $OverlayDir) {
        if ($env:DOTFILES_OVERLAY_DIR) {
            $OverlayDir = $env:DOTFILES_OVERLAY_DIR
        } else {
            $localPs1 = Join-Path $xdgConfig "dotfiles\local.ps1"
            if (Test-Path -LiteralPath $localPs1 -PathType Leaf) {
                foreach ($line in (Get-Content -LiteralPath $localPs1)) {
                    if ($line -match '^\$env:DOTFILES_OVERLAY_DIR\s*=\s*["'']?([^"'']+)["'']?\s*$') {
                        $OverlayDir = $Matches[1].Trim()
                    }
                }
            }
            if (-not $OverlayDir) {
                $defaultOverlay = Join-Path $xdgConfig "dotfiles\overlay"
                if (Test-Path -LiteralPath $defaultOverlay -PathType Container) {
                    $OverlayDir = $defaultOverlay
                }
            }
        }
    }

    $validAgents = @("claude", "gemini", "codex")
    $agentsFile = Join-Path $xdgConfig "dotfiles\agents"
    $selectedAgents = @()
    $rawAgents = $null
    if ($AgentsSpecified -or $PSBoundParameters.ContainsKey("Agents")) {
        $rawAgents = $Agents
    } elseif ($env:DOTFILES_AGENTS) {
        $rawAgents = $env:DOTFILES_AGENTS
    } elseif (Test-Path -LiteralPath $agentsFile -PathType Leaf) {
        $rawAgents = (Get-Content -LiteralPath $agentsFile -Raw)
    }

    if ($null -ne $rawAgents) {
        $cleaned = $rawAgents.Trim().ToLowerInvariant()
        if ($cleaned -eq "all") {
            $selectedAgents = @("claude", "gemini", "codex")
        } elseif ($cleaned -ne "" -and $cleaned -ne "none") {
            $dedup = New-Object System.Collections.Generic.List[string]
            foreach ($part in ($cleaned -split '[,\s]+')) {
                $item = $part.Trim()
                if (-not $item) { continue }
                if ($validAgents -notcontains $item) {
                    throw "Unknown agent harness '$item'"
                }
                if (-not $dedup.Contains($item)) {
                    $dedup.Add($item)
                }
            }
            $selectedAgents = @($dedup.ToArray())
        }
        if (($AgentsSpecified -or $PSBoundParameters.ContainsKey("Agents")) -and -not $DryRun) {
            $payload = if ($selectedAgents.Count -gt 0) { ($selectedAgents -join ",") + "`n" } else { "" }
            Write-DotfilesUtf8NoBom -Path $agentsFile -Content $payload
        }
    }

    $contextParts = New-Object System.Collections.Generic.List[string]
    $ctxFiles = @(
        (Join-Path $DotfilesDir "context\base.md"),
        (Join-Path $DotfilesDir ("context\profiles\" + $ProfileName + ".md"))
    )
    if ($OverlayDir) {
        $ctxFiles += (Join-Path $OverlayDir "context.md")
    }
    $ctxFiles += (Join-Path $xdgConfig "dotfiles\context.local.md")
    foreach ($cf in $ctxFiles) {
        if ($cf -and (Test-Path -LiteralPath $cf -PathType Leaf)) {
            $txt = (([System.IO.File]::ReadAllText($cf)) -replace "`r`n", "`n").Trim()
            if ($txt) {
                $contextParts.Add($txt)
            }
        }
    }
    $composedContext = if ($contextParts.Count -gt 0) { ($contextParts -join "`n`n") + "`n" } else { "" }

    $skillRoots = New-Object System.Collections.Generic.List[string]
    $skillRoots.Add((Join-Path $DotfilesDir "skills"))
    if ($OverlayDir -and (Test-Path -LiteralPath (Join-Path $OverlayDir "skills") -PathType Container)) {
        $skillRoots.Add((Join-Path $OverlayDir "skills"))
    }
    $confPaths = @((Join-Path $xdgConfig "dotfiles\skills.conf"))
    if ($OverlayDir) {
        $confPaths += (Join-Path $OverlayDir "skills.conf")
    }
    foreach ($conf in $confPaths) {
        if (Test-Path -LiteralPath $conf -PathType Leaf) {
            foreach ($rawLine in (Get-Content -LiteralPath $conf)) {
                $trimmed = $rawLine.Trim()
                if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
                if ($trimmed.StartsWith("~/")) {
                    $trimmed = Join-Path $homeRoot ($trimmed.Substring(2) -replace "/", "\")
                } elseif ($trimmed.StartsWith('${HOME}/')) {
                    $trimmed = Join-Path $homeRoot ($trimmed.Substring(8) -replace "/", "\")
                } elseif ($trimmed.StartsWith('$HOME/')) {
                    $trimmed = Join-Path $homeRoot ($trimmed.Substring(6) -replace "/", "\")
                }
                if (Test-Path -LiteralPath $trimmed -PathType Container) {
                    $skillRoots.Add($trimmed)
                }
            }
        }
    }

    $skillsMap = @{}
    foreach ($root in $skillRoots) {
        if (-not (Test-Path -LiteralPath $root -PathType Container)) { continue }
        foreach ($dir in (Get-ChildItem -LiteralPath $root -Directory | Sort-Object Name)) {
            if (Test-Path -LiteralPath (Join-Path $dir.FullName "SKILL.md") -PathType Leaf) {
                $skillsMap[$dir.Name] = $dir.FullName
            }
        }
    }

    $canonicalDir = Join-Path $xdgConfig "agents"
    $canonicalContext = Join-Path $canonicalDir "AGENTS.md"
    $canonicalSkills = Join-Path $canonicalDir "skills"
    [void](Update-DotfilesMarkdownBlock -TargetPath $canonicalContext -ManagedContent $composedContext -DryRun:$DryRun)
    $canonicalRes = Sync-DotfilesSkillTree -SkillsMap $skillsMap -TargetDir $canonicalSkills -DryRun:$DryRun

    $harnesses = [ordered]@{}
    foreach ($agent in $selectedAgents) {
        if ($agent -eq "claude") {
            $claudeDir = Join-Path $homeRoot ".claude"
            [void](Update-DotfilesMarkdownBlock -TargetPath (Join-Path $claudeDir "CLAUDE.md") -ManagedContent $composedContext -DryRun:$DryRun)
            $res = Sync-DotfilesSkillTree -SkillsMap $skillsMap -TargetDir (Join-Path $claudeDir "skills") -DryRun:$DryRun
            $harnesses["claude"] = $res
        } elseif ($agent -eq "gemini") {
            $geminiDir = Join-Path $homeRoot ".gemini"
            [void](Update-DotfilesMarkdownBlock -TargetPath (Join-Path $geminiDir "GEMINI.md") -ManagedContent $composedContext -DryRun:$DryRun)
            [void](Update-GeminiSkillsJson -GeminiDir $geminiDir -CanonicalSkillsDir $canonicalSkills -HomeRoot $homeRoot -DryRun:$DryRun)
            $res = Sync-DotfilesSkillTree -SkillsMap $skillsMap -TargetDir (Join-Path $geminiDir "skills") -DryRun:$DryRun
            $harnesses["gemini"] = $res
        } elseif ($agent -eq "codex") {
            $codexDir = Join-Path $homeRoot ".codex"
            [void](Update-DotfilesMarkdownBlock -TargetPath (Join-Path $codexDir "AGENTS.md") -ManagedContent $composedContext -DryRun:$DryRun)
            $res = Sync-DotfilesSkillTree -SkillsMap $skillsMap -TargetDir (Join-Path $codexDir "skills") -DryRun:$DryRun
            $harnesses["codex"] = $res
        }
    }

    $output = [ordered]@{
        profile              = $ProfileName
        overlay_dir          = $OverlayDir
        canonical_context    = $canonicalContext
        canonical_skills_dir = $canonicalSkills
        skills               = @($canonicalRes.synced)
        agents               = @($selectedAgents)
        harnesses            = $harnesses
        dry_run              = [bool]$DryRun
    }

    if ($AsJson) {
        return ($output | ConvertTo-Json -Depth 6)
    }
    return [pscustomobject]$output
}

function Invoke-DotfilesCleanRoom {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$CleanArgs
    )
    $dotfilesRoot = if ($env:DOTFILES_DIR) { $env:DOTFILES_DIR } else { Split-Path -Parent $PSScriptRoot }
    $scriptPath = Join-Path $dotfilesRoot "scripts\cleanroom.py"
    if (-not $CleanArgs -or $CleanArgs.Count -eq 0) {
        $CleanArgs = @("test")
    }
    $pyCmd = Get-Command python3 -ErrorAction SilentlyContinue
    if (-not $pyCmd) { $pyCmd = Get-Command python -ErrorAction SilentlyContinue }
    if ($pyCmd) {
        & $pyCmd.Source $scriptPath @CleanArgs
        return
    }
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv run --script $scriptPath @CleanArgs
        return
    }
    throw "python3, python, or uv is required to run Invoke-DotfilesCleanRoom"
}

function Get-DotfilesStatus {
    [CmdletBinding()]
    param(
        [switch]$AsJson
    )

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
    }

    if ($AsJson) {
        return ($status | ConvertTo-Json -Depth 4)
    }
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

    # 1. PowerShell version
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        Add-Check "powershell_version" "pass" ("PowerShell " + $PSVersionTable.PSVersion.ToString())
    } else {
        Add-Check "powershell_version" "warn" ("Windows PowerShell " + $PSVersionTable.PSVersion.ToString() + " (install pwsh 7+ for mise chpwd)")
    }

    # 2. DOTFILES_DIR
    if ($env:DOTFILES_DIR -and (Test-Path -LiteralPath (Join-Path $env:DOTFILES_DIR "powershell\profile.ps1") -PathType Leaf)) {
        Add-Check "dotfiles_dir" "pass" $env:DOTFILES_DIR
    } else {
        Add-Check "dotfiles_dir" "fail" "DOTFILES_DIR missing or invalid"
    }

    # 3. Managed mise & git configs
    $miseCfg = Join-Path $xdgConfig "mise\config.toml"
    if (Test-Path -LiteralPath $miseCfg -PathType Leaf) {
        Add-Check "mise_config" "pass" $miseCfg
    } else {
        Add-Check "mise_config" "fail" "Missing $miseCfg"
    }

    $gitconfig = Join-Path $homeRoot ".gitconfig"
    if ((Test-Path -LiteralPath $gitconfig -PathType Leaf) -and ((Get-Content -LiteralPath $gitconfig -Raw) -match "config/git/config")) {
        Add-Check "git_include" "pass" $gitconfig
    } else {
        Add-Check "git_include" "fail" "Missing dotfiles include in $gitconfig"
    }

    # 4. Canonical agent context & skills
    $agentsMd = Join-Path $xdgConfig "agents\AGENTS.md"
    if (Test-Path -LiteralPath $agentsMd -PathType Leaf) {
        Add-Check "agents_context" "pass" $agentsMd
    } else {
        Add-Check "agents_context" "fail" "Missing $agentsMd"
    }

    $agentsSkillsDir = Join-Path $xdgConfig "agents\skills"
    $skillsCount = 0
    if (Test-Path -LiteralPath $agentsSkillsDir -PathType Container) {
        $skillsCount = @(Get-ChildItem -LiteralPath $agentsSkillsDir -Directory | Where-Object {
            Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf
        }).Count
    }
    if ($skillsCount -ge 7) {
        Add-Check "agents_skills" "pass" ("{0} skills synced" -f $skillsCount)
    } else {
        Add-Check "agents_skills" "fail" ("Expected >=7 skills in {0} (found {1})" -f $agentsSkillsDir, $skillsCount)
    }

    # 5. mise binary & tasks
    $miseBin = Resolve-MiseBinaryPath
    if ($miseBin) {
        Add-Check "mise_binary" "pass" $miseBin
    } else {
        Add-Check "mise_binary" "warn" "mise not installed"
    }

    # 6. Core aliases loaded
    $missingAliases = @()
    foreach ($fn in @("mr", "mh", "ddoc", "dagents", "dclean")) {
        if (-not (Get-Command $fn -ErrorAction SilentlyContinue)) {
            $missingAliases += $fn
        }
    }
    if ($missingAliases.Count -eq 0) {
        Add-Check "aliases" "pass" "mr, mh, ddoc, dagents, dclean loaded"
    } else {
        Add-Check "aliases" "fail" ("Missing: " + ($missingAliases -join ", "))
    }

    # 7. Corporate CA bundle & proxy hygiene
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

    if ($AsJson) {
        return ($result | ConvertTo-Json -Depth 5)
    }

    foreach ($c in $checks) {
        $tag = $c.status.ToUpper().PadRight(4)
        Write-Output ("[{0}] {1,-20} {2}" -f $tag, $c.name, $c.detail)
    }
    Write-Output ("Summary: passed={0} warnings={1} failed={2} ok={3}" -f $result.passed, $result.warnings, $result.failed, $result.ok)
    return $ok
}

Set-Alias -Name dotfiles-verify-ps -Value Test-DotfilesSetup -Scope Global

function Invoke-PytestIsolated {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$PytestArgs
    )

    $basetemp = Join-Path ([System.IO.Path]::GetTempPath()) ("pytest-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv run pytest "--basetemp=$basetemp" @PytestArgs
    } else {
        & pytest "--basetemp=$basetemp" @PytestArgs
    }
}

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
