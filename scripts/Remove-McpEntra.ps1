<#
.SYNOPSIS
    Removes Entra resources provisioned by Provision-McpEntra.ps1:
    App Registration (cascades Service Principal + secrets + assignments)
    and the security groups.

.PARAMETER TenantId
    Azure AD tenant GUID. Required.

.PARAMETER DisplayName
    Display name of the App Registration. Default: mcp-lab.

.PARAMETER ReadGroupName
    Display name of the read group. Default: mcp-trc-read.

.PARAMETER AdminGroupName
    Display name of the admin group. Default: mcp-trc-admin.

.PARAMETER Force
    Skip interactive confirmation.

.EXAMPLE
    ./scripts/Remove-McpEntra.ps1 -TenantId 00000000-0000-0000-0000-000000000000
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory)][string]$TenantId,
    [string]$AppObjectId,
    [string]$ReadGroupObjectId,
    [string]$AdminGroupObjectId,
    [guid[]]$ApprovedAdminMembers = @(),
    [string]$DisplayName = 'mcp-lab',
    [string]$ReadGroupName = 'mcp-trc-read',
    [string]$AdminGroupName = 'mcp-trc-admin',
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Import-Module (Join-Path $PSScriptRoot 'modules/McpEntra.psm1') -Force

$current = & az account show --query "tenantId" -o tsv 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "az CLI not authenticated. Run: az login --tenant $TenantId"
}
if ($current -ne $TenantId) {
    throw "az is on tenant $current, expected $TenantId."
}

Write-Host ""
Write-Warning "About to delete in tenant ${TenantId}:"
Write-Warning "  - App Registration '$DisplayName' (cascades SP, secrets, role assignments)"
Write-Warning "  - Security group  '$ReadGroupName'"
Write-Warning "  - Security group  '$AdminGroupName'"
Write-Host ""

if (-not $Force) {
    $answer = Read-Host "Type 'delete' to proceed"
    if ($answer -ne 'delete') {
        Write-Host "Aborted." -ForegroundColor Yellow
        return
    }
}

$deployment = Get-McpDeployment -AppName $DisplayName -ReadName $ReadGroupName -AdminName $AdminGroupName `
    -AppId $AppObjectId -ReadId $ReadGroupObjectId -AdminId $AdminGroupObjectId -ApprovedAdminMembers $ApprovedAdminMembers
if ($deployment.App -and $PSCmdlet.ShouldProcess($DisplayName, 'Remove App Registration')) {
    Remove-McpAppRegistration -ObjectId $deployment.App.id
}
if ($deployment.Read -and $PSCmdlet.ShouldProcess($ReadGroupName, 'Remove Security Group')) {
    Remove-McpSecurityGroup -ObjectId $deployment.Read.id
}
if ($deployment.Admin -and $PSCmdlet.ShouldProcess($AdminGroupName, 'Remove Security Group')) {
    Remove-McpSecurityGroup -ObjectId $deployment.Admin.id
}

Write-Host ""
Write-Host "Done." -ForegroundColor Green
