# Cross-platform PowerShell helper functions for brandon-fox/dotfiles.

function Get-DotfilesStatus {
    [CmdletBinding()]
    param(
        [switch]$AsJson
    )

    $miseCmd = Get-Command mise -ErrorAction SilentlyContinue
    $gitCmd = Get-Command git -ErrorAction SilentlyContinue
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue

    $status = [ordered]@{
        os          = "windows"
        pwsh        = $PSVersionTable.PSVersion.ToString()
        dotfilesDir = $env:DOTFILES_DIR
        profile     = $env:DOTFILES_PROFILE
        overlayDir  = $env:DOTFILES_OVERLAY_DIR
        overlayActive = [bool]($env:DOTFILES_OVERLAY_DIR -and (Test-Path -LiteralPath $env:DOTFILES_OVERLAY_DIR))
        caBundle    = $env:DOTFILES_CA_BUNDLE
        caBundleOk  = [bool]($env:DOTFILES_CA_BUNDLE -and (Test-Path -LiteralPath $env:DOTFILES_CA_BUNDLE -PathType Leaf))
        proxyActive = [bool]($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:http_proxy -or $env:https_proxy)
        noProxy     = $env:NO_PROXY
        misePath    = if ($miseCmd) { $miseCmd.Source } else { $null }
        gitPath     = if ($gitCmd) { $gitCmd.Source } else { $null }
        uvPath      = if ($uvCmd) { $uvCmd.Source } else { $null }
    }

    if ($AsJson) {
        return ($status | ConvertTo-Json -Depth 4)
    }
    return [pscustomobject]$status
}

Set-Alias -Name dotfiles-doctor-ps -Value Get-DotfilesStatus -Scope Global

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
        HTTP_PROXY          = $env:HTTP_PROXY
        HTTPS_PROXY         = $env:HTTPS_PROXY
        NO_PROXY            = $env:NO_PROXY
        DOTFILES_CA_BUNDLE  = $env:DOTFILES_CA_BUNDLE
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
