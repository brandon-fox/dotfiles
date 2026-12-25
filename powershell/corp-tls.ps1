# Corporate TLS / CA bundle & proxy NO_PROXY hygiene for PowerShell 5.1+ / 7+.

$dotfilesHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
$xdgConfig = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $dotfilesHome ".config" }

function Resolve-DotfilesCaBundle {
    $candidates = @()
    if ($env:DOTFILES_CA_BUNDLE) {
        $candidates += $env:DOTFILES_CA_BUNDLE
    }
    if ($env:DOTFILES_OVERLAY_DIR) {
        $candidates += (Join-Path $env:DOTFILES_OVERLAY_DIR "certs\ca-bundle.pem")
    }
    $candidates += (Join-Path $xdgConfig "dotfiles\certs\corp-ca-bundle.pem")

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            return $candidate
        }
    }
    return $null
}

$resolvedCa = Resolve-DotfilesCaBundle
if ($resolvedCa) {
    $env:DOTFILES_CA_BUNDLE = $resolvedCa
    if (-not $env:SSL_CERT_FILE) { $env:SSL_CERT_FILE = $resolvedCa }
    if (-not $env:MISE_EXTRA_CA_CERTS) { $env:MISE_EXTRA_CA_CERTS = $resolvedCa }
    if (-not $env:REQUESTS_CA_BUNDLE) { $env:REQUESTS_CA_BUNDLE = $resolvedCa }
    if (-not $env:CURL_CA_BUNDLE) { $env:CURL_CA_BUNDLE = $resolvedCa }
    if (-not $env:NODE_EXTRA_CA_CERTS) { $env:NODE_EXTRA_CA_CERTS = $resolvedCa }
    if (-not $env:GIT_SSL_CAINFO) { $env:GIT_SSL_CAINFO = $resolvedCa }
    if (-not $env:PIP_CERT) { $env:PIP_CERT = $resolvedCa }
    if (-not $env:AWS_CA_BUNDLE) { $env:AWS_CA_BUNDLE = $resolvedCa }
    if (-not $env:UV_SYSTEM_CERTS) { $env:UV_SYSTEM_CERTS = "true" }
}

function Add-NoProxyHosts {
    param(
        [string]$Existing,
        [string[]]$RequiredHosts = @("localhost", "127.0.0.1", "::1")
    )
    $items = @()
    if ($Existing) {
        $items = $Existing.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    }
    foreach ($h in $RequiredHosts) {
        if ($items -notcontains $h) {
            $items += $h
        }
    }
    return ($items -join ",")
}

if ($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:http_proxy -or $env:https_proxy) {
    $currentNp = if ($env:NO_PROXY) { $env:NO_PROXY } else { $env:no_proxy }
    $updatedNp = Add-NoProxyHosts -Existing $currentNp
    $env:NO_PROXY = $updatedNp
    $env:no_proxy = $updatedNp
}
