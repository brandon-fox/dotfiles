@{
    Severity = @('Error', 'Warning')
    ExcludeRules = @(
        # Intentional short shell aliases in powershell/aliases.ps1 (mr, mh, ddoc, dverify, dagents, dclean)
        'PSUseApprovedVerbs',
        # Public F4/F5 helper names (Sync-DotfilesAgents, Add-NoProxyHosts) intentionally use plural nouns
        'PSUseSingularNouns',
        # Internal/idempotent Update-* and Copy-* helpers use explicit -DryRun rather than -WhatIf
        'PSUseShouldProcessForStateChangingFunctions',
        # Official mise activate pwsh & starship init powershell hooks require Invoke-Expression
        'PSAvoidUsingInvokeExpression',
        # UTF8 encoding in install.ps1 targets Windows PowerShell 5.1 & 7+ compatibility
        'PSAvoidUsingWMICmdlet'
    )
}
