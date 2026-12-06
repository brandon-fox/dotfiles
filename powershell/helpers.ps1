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

function Get-DotfilesStatus {
    [CmdletBinding()]
    param(
        [switch]$AsJson
    )

    $misePath = Resolve-MiseBinaryPath
    $gitCmd = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $uvCmd = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1

    $status = [ordered]@{
        os            = "windows"
        pwsh          = $PSVersionTable.PSVersion.ToString()
        dotfilesDir   = $env:DOTFILES_DIR
        profile       = $env:DOTFILES_PROFILE
        overlayDir    = $env:DOTFILES_OVERLAY_DIR
        overlayActive = [bool]($env:DOTFILES_OVERLAY_DIR -and (Test-Path -LiteralPath $env:DOTFILES_OVERLAY_DIR))
        caBundle      = $env:DOTFILES_CA_BUNDLE
        caBundleOk    = [bool]($env:DOTFILES_CA_BUNDLE -and (Test-Path -LiteralPath $env:DOTFILES_CA_BUNDLE -PathType Leaf))
        proxyActive   = [bool]($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:http_proxy -or $env:https_proxy)
        noProxy       = $env:NO_PROXY
        misePath      = $misePath
        gitPath       = if ($gitCmd) { $gitCmd.Source } else { $null }
        uvPath        = if ($uvCmd) { $uvCmd.Source } else { $null }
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

    # 4. mise binary & tasks
    $miseBin = Resolve-MiseBinaryPath
    if ($miseBin) {
        Add-Check "mise_binary" "pass" $miseBin
    } else {
        Add-Check "mise_binary" "warn" "mise not installed"
    }

    # 5. Core aliases loaded
    $missingAliases = @()
    foreach ($fn in @("mr", "mh", "ddoc")) {
        if (-not (Get-Command $fn -ErrorAction SilentlyContinue)) {
            $missingAliases += $fn
        }
    }
    if ($missingAliases.Count -eq 0) {
        Add-Check "aliases" "pass" "mr, mh, ddoc loaded"
    } else {
        Add-Check "aliases" "fail" ("Missing: " + ($missingAliases -join ", "))
    }

    # 6. Corporate CA bundle & proxy hygiene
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
