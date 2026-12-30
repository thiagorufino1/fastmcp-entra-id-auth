Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Write-Step {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Message)
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Info {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Message)
    Write-Host "    $Message" -ForegroundColor DarkGray
}

function Write-Ok {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Message)
    Write-Host "    [OK] $Message" -ForegroundColor Green
}

function Invoke-AzJson {
    # Forward CLI flags verbatim. Advanced binding treats -o as OutVariable/OutBuffer.
    $output = & az @args 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Azure CLI failed (exit $LASTEXITCODE)"
    }
    if (-not $output) { return $null }
    return ($output | Out-String | ConvertFrom-Json)
}

function Resolve-McpObject {
    param([ValidateSet('applications','groups')][string]$Kind,
          [string]$Name, [string]$ExpectedId, [string]$OwnerId)
    if ([string]::IsNullOrWhiteSpace($Name)) { throw 'Missing display name' }
    $filter = [Uri]::EscapeDataString("displayName eq '" + $Name.Replace("'", "''") + "'")
    $uri = "https://graph.microsoft.com/v1.0/${Kind}?`$filter=$filter"
    $result = Invoke-AzJson rest --method GET --uri $uri -o json
    if ($result.PSObject.Properties['@odata.nextLink'] -or @($result.value).Count -gt 1) {
        throw "Ambiguous $Kind name: $Name"
    }
    if (-not $result.value) {
        if ($ExpectedId) { throw "Expected object missing: $Name" }
        return
    }
    $item = $result.value | Select-Object -First 1
    if (-not $ExpectedId -or [guid]$ExpectedId -ne [guid]$item.id) {
        throw "Explicit matching object ID required for $Name"
    }
    if ($Kind -eq 'groups' -and (-not $item.securityEnabled -or $item.groupTypes -contains 'DynamicMembership')) {
        throw "Expected assigned security group: $Name"
    }
    if ($Kind -eq 'applications' -and $item.signInAudience -ne 'AzureADMyOrg') {
        throw 'Expected single-tenant application'
    }
    $owners = Invoke-AzJson rest --method GET --uri "https://graph.microsoft.com/v1.0/$Kind/$($item.id)/owners" -o json
    if ($owners.PSObject.Properties['@odata.nextLink'] -or @($owners.value).Count -ne 1 -or
        [guid]$owners.value[0].id -ne [guid]$OwnerId) { throw "Unverified owners for $Name" }
    return $item
}

function Get-McpDeployment {
    param([string]$AppName, [string]$ReadName, [string]$AdminName,
          [string]$AppId, [string]$ReadId, [string]$AdminId, [guid[]]$ApprovedAdminMembers)
    if ($ReadName -eq $AdminName) { throw 'Distinct group names required' }
    $user = Invoke-AzJson ad signed-in-user show -o json
    $app = Resolve-McpObject applications $AppName $AppId $user.id
    $read = Resolve-McpObject groups $ReadName $ReadId $user.id
    $admin = Resolve-McpObject groups $AdminName $AdminId $user.id
    if ($admin) {
        $members = Invoke-AzJson rest --method GET --uri "https://graph.microsoft.com/v1.0/groups/$($admin.id)/members" -o json
        if ($members.PSObject.Properties['@odata.nextLink']) { throw 'Admin membership requires review' }
        foreach ($member in $members.value) {
            if ($member.'@odata.type' -ne '#microsoft.graph.user' -or [guid]$member.id -notin $ApprovedAdminMembers) {
                throw 'Unapproved admin member'
            }
        }
    }
    return @{ App=$app; Read=$read; Admin=$admin; Owner=$user.id }
}

function Write-McpPrivateFile {
    param([string]$Path, [string]$Content)
    $target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    if ($env:OS -eq 'Windows_NT') {
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
        $acl = [Security.AccessControl.FileSecurity]::new()
        $acl.SetAccessRuleProtection($true, $false)
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','Allow'))
        if ($PSVersionTable.PSEdition -eq 'Desktop') {
            $stream = [IO.FileStream]::new($target,'CreateNew','FullControl','None',4096,'None',$acl)
        } else {
            $stream = [IO.FileSystemAclExtensions]::Create([IO.FileInfo]::new($target),'CreateNew','FullControl','None',4096,'None',$acl)
        }
    } else {
        $options = [IO.FileStreamOptions]::new()
        $options.Mode = 'CreateNew'
        $options.Access = 'Write'
        $options.Share = 'None'
        $options.UnixCreateMode = 'UserRead, UserWrite'
        $stream = [IO.FileStream]::new($target,$options)
    }
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($Content)
        $stream.Write($bytes,0,$bytes.Length)
    } finally { $stream.Dispose() }
}

function New-McpAppRegistration {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$DisplayName,
        [string]$SignInAudience = 'AzureADMyOrg'
    )
    Write-Step "App Registration: $DisplayName"
    $created = Invoke-AzJson ad app create --display-name $DisplayName --sign-in-audience $SignInAudience --web-redirect-uris http://localhost:8000/auth/callback --query "{appId:appId, objectId:id, displayName:displayName}" -o json
    Write-Ok "created (appId=$($created.appId))"
    return $created
}

function Set-McpTokenVersion2 {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$ObjectId)
    Write-Step "Token version v2"
    $bodyFile = New-TemporaryFile
    try {
        '{"api":{"requestedAccessTokenVersion":2}}' | Out-File $bodyFile -Encoding utf8 -NoNewline
        Invoke-AzJson rest --method PATCH `
            --uri "https://graph.microsoft.com/v1.0/applications/$ObjectId" `
            --headers "Content-Type=application/json" `
            --body "@$bodyFile" | Out-Null
        Write-Ok "set to 2"
    }
    finally { Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue }
}

function Set-McpIdentifierUri {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$AppId,
        [Parameter(Mandatory)][string]$Uri
    )
    Write-Step "Identifier URI"
    $current = Invoke-AzJson ad app show --id $AppId --query "identifierUris" -o json
    if ($current -and ($current -contains $Uri)) {
        Write-Ok "already set ($Uri)"
        return
    }
    & az ad app update --id $AppId --identifier-uris $Uri 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Failed to set identifier URI" }
    Write-Ok "set to $Uri"
}

function Set-McpAccessAsUserScope {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$ObjectId)
    Write-Step "OAuth scope: access_as_user"
    $app = Invoke-AzJson rest --method GET --uri "https://graph.microsoft.com/v1.0/applications/$ObjectId" -o json
    $api = @{}
    if ($app.api) {
        foreach ($prop in $app.api.PSObject.Properties) {
            $api[$prop.Name] = $prop.Value
        }
    }

    $currentScopes = @()
    if ($api.ContainsKey('oauth2PermissionScopes') -and $api.oauth2PermissionScopes) {
        $currentScopes = @($api.oauth2PermissionScopes | Where-Object { $_ })
    }

    $existingScopes = @($currentScopes | Where-Object { $_.value -eq 'access_as_user' })
    $scopeId = $null
    if ($existingScopes.Count -gt 0) {
        $scopeId = $existingScopes[0].id
    }
    else {
        $scopeId = [System.Guid]::NewGuid().ToString()
        $api.oauth2PermissionScopes = @(
            @($currentScopes) + @(@{
                adminConsentDescription = 'Acessar mcp-lab como o usuario autenticado'
                adminConsentDisplayName = 'Acessar mcp-lab'
                id                      = $scopeId
                isEnabled               = $true
                type                    = 'User'
                userConsentDescription  = 'Acessar mcp-lab em seu nome'
                userConsentDisplayName  = 'Acessar mcp-lab'
                value                   = 'access_as_user'
            })
        )
    }

    if ($api.requestedAccessTokenVersion -ne 2) {
        $api.requestedAccessTokenVersion = 2
    }

    $body = @{
        api = $api
    } | ConvertTo-Json -Depth 8 -Compress

    $bodyFile = New-TemporaryFile
    try {
        $body | Out-File $bodyFile -Encoding utf8 -NoNewline
        Invoke-AzJson rest --method PATCH `
            --uri "https://graph.microsoft.com/v1.0/applications/$ObjectId" `
            --headers "Content-Type=application/json" `
            --body "@$bodyFile" | Out-Null
        if ($existingScopes.Count -gt 0) {
            Write-Ok "already exists (id=$scopeId)"
        }
        else {
            Write-Ok "created (id=$scopeId)"
        }
        return $scopeId
    }
    finally { Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue }
}

function Set-McpAppRoles {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ObjectId,
        [Parameter(Mandatory)][hashtable]$Roles
    )
    Write-Step "App Roles"
    $app = Invoke-AzJson rest --method GET --uri "https://graph.microsoft.com/v1.0/applications/$ObjectId" -o json
    $existingByValue = @{}
    foreach ($r in $app.appRoles) { $existingByValue[$r.value] = $r }

    $result = @{}
    $needsPatch = $false
    $newAppRoles = @()
    foreach ($r in $app.appRoles) { $newAppRoles += $r }

    foreach ($key in $Roles.Keys) {
        $spec = $Roles[$key]
        if ($existingByValue.ContainsKey($spec.Value)) {
            $existing = $existingByValue[$spec.Value]
            if (-not $existing.isEnabled) { throw "Disabled role requires review: $($spec.Value)" }
            if (($existing.allowedMemberTypes -join ',') -ne 'User') {
                $existing.allowedMemberTypes = @('User')
                $needsPatch = $true
            }
            Write-Ok "role '$($spec.Value)' already exists (id=$($existing.id))"
            $result[$spec.Value] = $existing.id
            continue
        }
        $roleId = [System.Guid]::NewGuid().ToString()
        $newAppRoles += @{
            allowedMemberTypes = @('User')
            description        = $spec.Description
            displayName        = $spec.DisplayName
            id                 = $roleId
            isEnabled          = $true
            value              = $spec.Value
        }
        $result[$spec.Value] = $roleId
        $needsPatch = $true
        Write-Info "queued role '$($spec.Value)' (id=$roleId)"
    }

    if ($needsPatch) {
        $body = @{ appRoles = $newAppRoles } | ConvertTo-Json -Depth 6 -Compress
        $bodyFile = New-TemporaryFile
        try {
            $body | Out-File $bodyFile -Encoding utf8 -NoNewline
            Invoke-AzJson rest --method PATCH `
                --uri "https://graph.microsoft.com/v1.0/applications/$ObjectId" `
                --headers "Content-Type=application/json" `
                --body "@$bodyFile" | Out-Null
            Write-Ok "patched appRoles"
        }
        finally { Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue }
    }

    return $result
}

function New-McpServicePrincipal {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$AppId)
    Write-Step "Service Principal"
    $existing = Invoke-AzJson ad sp list --filter "appId eq '$AppId'" --query "[0].{id:id, appId:appId}" -o json
    if ($existing) {
        Write-Ok "already exists (id=$($existing.id))"
        return $existing
    }
    $sp = Invoke-AzJson ad sp create --id $AppId --query "{id:id, appId:appId}" -o json
    Write-Ok "created (id=$($sp.id))"
    return $sp
}

function New-McpClientSecret {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$AppId,
        [int]$Years = 1,
        [string]$DisplayName = 'mcp-lab-secret'
    )
    Write-Step "Client Secret (append only)"
    $secret = Invoke-AzJson ad app credential reset --append --id $AppId --years $Years --display-name $DisplayName --query "{password:password, endDateTime:endDateTime}" -o json --only-show-errors
    Write-Ok "issued (expires=$($secret.endDateTime))"
    return $secret.password
}

function Grant-McpAdminConsent {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ServicePrincipalId,
        [Parameter(Mandatory)][string]$ScopeName
    )
    Write-Step "Admin consent (AllPrincipals): $ScopeName"
    $existing = Invoke-AzJson rest --method GET `
        --uri "https://graph.microsoft.com/v1.0/oauth2PermissionGrants?`$filter=clientId eq '$ServicePrincipalId' and resourceId eq '$ServicePrincipalId'" `
        -o json
    if ($existing.value -and (@($existing.value | Where-Object { $_.scope -like "*$ScopeName*" }).Count -gt 0)) {
        Write-Ok "already granted"
        return
    }
    $body = @{
        clientId    = $ServicePrincipalId
        consentType = 'AllPrincipals'
        resourceId  = $ServicePrincipalId
        scope       = $ScopeName
    } | ConvertTo-Json -Compress

    $bodyFile = New-TemporaryFile
    try {
        $body | Out-File $bodyFile -Encoding utf8 -NoNewline
        Invoke-AzJson rest --method POST `
            --uri "https://graph.microsoft.com/v1.0/oauth2PermissionGrants" `
            --headers "Content-Type=application/json" `
            --body "@$bodyFile" | Out-Null
        Write-Ok "granted"
    }
    finally { Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue }
}

function New-McpSecurityGroup {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$DisplayName,
        [Parameter(Mandatory)][guid]$OwnerId,
        [string]$MailNickname = $null
    )
    Write-Step "Security Group: $DisplayName"
    if (-not $MailNickname) { $MailNickname = $DisplayName }
    $body = @{
        displayName     = $DisplayName
        mailEnabled     = $false
        mailNickname    = $MailNickname
        securityEnabled = $true
        'owners@odata.bind' = @("https://graph.microsoft.com/v1.0/users/$OwnerId")
    } | ConvertTo-Json -Compress

    $bodyFile = New-TemporaryFile
    try {
        $body | Out-File $bodyFile -Encoding utf8 -NoNewline
        $created = Invoke-AzJson rest --method POST `
            --uri "https://graph.microsoft.com/v1.0/groups" `
            --headers "Content-Type=application/json" `
            --body "@$bodyFile" -o json
        Write-Ok "created (id=$($created.id))"
        return $created.id
    }
    finally { Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue }
}

function Assert-McpGroupAssignments {
    param([guid]$ResourceId, [hashtable]$Expected)
    $assignments = Invoke-AzJson rest --method GET `
        --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$ResourceId/appRoleAssignedTo" -o json
    if ($assignments.PSObject.Properties['@odata.nextLink']) { throw 'Review all assignment pages' }
    foreach ($entry in $assignments.value) {
        $group = $Expected[[string]$entry.appRoleId]
        if ($entry.principalType -ne 'Group' -or -not $group -or $entry.principalId -ne $group) {
            throw 'Unexpected app role assignment. Review direct, application or unrelated grants.'
        }
    }
}

function Enable-McpGroupAccess {
    param([Parameter(Mandatory)][guid]$ResourceId,[Parameter(Mandatory)][hashtable]$Expected)
    Assert-McpGroupAssignments -ResourceId $ResourceId -Expected $Expected
    $file = New-TemporaryFile
    try {
        '{"appRoleAssignmentRequired":true}' | Set-Content -LiteralPath $file -Encoding ascii
        Invoke-AzJson rest --method PATCH `
            --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$ResourceId" `
            --headers "Content-Type=application/json" --body "@$file" | Out-Null
    } finally { Remove-Item -LiteralPath $file -Force }
}

function Set-McpAppRoleAssignment {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$PrincipalId,
        [Parameter(Mandatory)][string]$ResourceId,
        [Parameter(Mandatory)][string]$AppRoleId,
        [Parameter(Mandatory)][string]$RoleValue
    )
    Write-Step "Assign role '$RoleValue' to principal $PrincipalId"
    $existing = Invoke-AzJson rest --method GET `
        --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$ResourceId/appRoleAssignedTo" `
        -o json
    if ($existing.value -and @($existing.value).Count -gt 0) {
        $match = @($existing.value | Where-Object {
            $_.principalId -eq $PrincipalId -and $_.appRoleId -eq $AppRoleId
        })
        if ($match.Count -gt 0) {
            Write-Ok "already assigned"
            return
        }
    }

    $body = @{
        principalId = $PrincipalId
        resourceId  = $ResourceId
        appRoleId   = $AppRoleId
    } | ConvertTo-Json -Compress

    $bodyFile = New-TemporaryFile
    try {
        $body | Out-File $bodyFile -Encoding utf8 -NoNewline
        Invoke-AzJson rest --method POST `
            --uri "https://graph.microsoft.com/v1.0/groups/$PrincipalId/appRoleAssignments" `
            --headers "Content-Type=application/json" `
            --body "@$bodyFile" | Out-Null
        Write-Ok "assigned"
    }
    finally { Remove-Item $bodyFile -Force -ErrorAction SilentlyContinue }
}

function Remove-McpAppRegistration {
    param([Parameter(Mandatory)][guid]$ObjectId)
    Invoke-AzJson rest --method DELETE --uri "https://graph.microsoft.com/v1.0/applications/$ObjectId" | Out-Null
}

function Remove-McpSecurityGroup {
    param([Parameter(Mandatory)][guid]$ObjectId)
    Invoke-AzJson rest --method DELETE --uri "https://graph.microsoft.com/v1.0/groups/$ObjectId" | Out-Null
}

Export-ModuleMember -Function `
    Write-Step, Write-Info, Write-Ok, `
    Invoke-AzJson, Get-McpDeployment, Write-McpPrivateFile, `
    New-McpAppRegistration, Set-McpTokenVersion2, Set-McpIdentifierUri, `
    Set-McpAccessAsUserScope, Set-McpAppRoles, New-McpServicePrincipal, `
    New-McpClientSecret, Grant-McpAdminConsent, New-McpSecurityGroup, `
    Enable-McpGroupAccess, Set-McpAppRoleAssignment, Remove-McpAppRegistration, Remove-McpSecurityGroup
