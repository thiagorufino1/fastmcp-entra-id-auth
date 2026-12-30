$ErrorActionPreference = 'Stop'
Import-Module "$PSScriptRoot/../../scripts/modules/McpEntra.psm1" -Force
& (Get-Module McpEntra) {
    $owner = [guid]::NewGuid()
    $appId = [guid]::NewGuid()
    $adminId = [guid]::NewGuid()
    $member = [guid]::NewGuid()
    $script:ownerResult = $owner
    $script:duplicate = $false
    function az {
        $global:LASTEXITCODE = 0
        $cmd = $args -join ' '
        if ($cmd -like 'ad signed-in-user show*') { return (@{id=$owner} | ConvertTo-Json) }
        if ($cmd -notlike 'rest --method GET * -o json') { throw "Unexpected request: $cmd" }
        $items = @()
        if ($cmd -match '/owners ') { $items = @(@{id=$script:ownerResult}) }
        elseif ($cmd -match '/members ') { $items = @(@{id=$member;'@odata.type'='#microsoft.graph.user'}) }
        elseif ($cmd -match 'applications\?') {
            $items = @(@{id=$appId;signInAudience='AzureADMyOrg'})
            if ($script:duplicate) { $items += $items }
        } elseif ($cmd -match 'admin') {
            $items = @(@{id=$adminId;securityEnabled=$true;groupTypes=@()})
        }
        return (@{value=$items} | ConvertTo-Json -Depth 5)
    }
    function Check-Rejection([scriptblock]$Action,[string]$Reason) {
        try { & $Action } catch {
            if ($_.Exception.Message -match $Reason) { return }
            throw
        }
        throw "Expected refusal: $Reason"
    }
    $params = @{AppName='app'; ReadName='read'; AdminName='admin'; AppId=$appId; AdminId=$adminId}
    Check-Rejection { Get-McpDeployment @params } 'Unapproved admin'
    $params.ApprovedAdminMembers = @($member)
    $verified = Get-McpDeployment @params
    if ($verified.App.id -ne $appId -or $verified.Admin.id -ne $adminId) { throw 'Unexpected IDs' }
    $script:ownerResult = [guid]::NewGuid()
    Check-Rejection { Get-McpDeployment @params } 'Unverified owners'
    $script:duplicate = $true
    Check-Rejection { Get-McpDeployment @params } 'Ambiguous'
    $script:duplicate = $false
    $params.AppId = ''
    Check-Rejection { Get-McpDeployment @params } 'Explicit matching'
    $script:assignmentType = 'User'
    function Invoke-AzJson {
        return [pscustomobject]@{ value=@([pscustomobject]@{
            principalType=$script:assignmentType; principalId=$adminId; appRoleId='role'
        }) }
    }
    foreach ($kind in 'User','ServicePrincipal') {
        $script:assignmentType = $kind
        Check-Rejection { Assert-McpGroupAssignments $appId @{role=$adminId} } 'Unexpected app'
    }
    $script:assignmentType = 'Group'
    Check-Rejection { Assert-McpGroupAssignments $appId @{role=$owner} } 'Unexpected app'
    Assert-McpGroupAssignments $appId @{role=$adminId}
    $file = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
    Write-McpPrivateFile -Path $file -Content 'fixture'
    try {
        Check-Rejection { Write-McpPrivateFile -Path $file -Content 'overwrite' } '.'
        if ([IO.File]::ReadAllText($file) -ne 'fixture') { throw 'Existing file overwritten' }
        if ($env:OS -eq 'Windows_NT') {
            $acl = Get-Acl -LiteralPath $file
            if (-not $acl.AreAccessRulesProtected -or $acl.Access.Count -ne 1) { throw 'Unsafe ACL' }
        } elseif ([int][IO.File]::GetUnixFileMode($file) -ne 384) { throw 'Expected 0600' }
    } finally { Remove-Item -LiteralPath $file }
}
Write-Host 'Provisioning checks passed'
