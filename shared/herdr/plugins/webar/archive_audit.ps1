param(
    [Parameter(Mandatory)][string]$Account,
    [Parameter(Mandatory)][DateTimeOffset]$Since,
    [Parameter(Mandatory)][DateTimeOffset]$Until
)

$ErrorActionPreference = 'Stop'
$WarningPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

function Get-ArchivedMessageCount($Records, [string]$Mailbox, [string]$ArchivePath) {
    $seen = [System.Collections.Generic.HashSet[string]]::new()
    $count = 0
    foreach ($record in $Records) {
        $data = $record.AuditData | ConvertFrom-Json
        if ($data.Operation -ne 'Move' -or $data.UserId -ne $Mailbox -or
            $data.MailboxOwnerUPN -ne $Mailbox -or $data.ResultStatus -notin @('Succeeded', 'Success')) {
            continue
        }
        $destination = if ($data.DestFolder.Path) { $data.DestFolder.Path } else { $data.DestFolderPathName }
        if (!$destination -or $destination.Replace('\', '/') -ne $ArchivePath) {
            continue
        }
        if ($data.Id -and !$seen.Add([string]$data.Id)) { continue }
        if ($data.AffectedItems) { $count += @($data.AffectedItems).Count }
        elseif ($data.Item) { $count++ }
        else { throw 'An archive event did not identify the affected messages.' }
    }
    return $count
}

if ($MyInvocation.InvocationName -eq '.') { return }

try {
    $active = az account show --query user.name -o tsv
    if ($LASTEXITCODE -ne 0 -or $active -ne $Account) { throw 'Wrong Azure account.' }
    $token = az account get-access-token --resource https://outlook.office365.com --query accessToken -o tsv
    if ($LASTEXITCODE -ne 0 -or !$token) { throw 'Exchange token unavailable.' }
    Import-Module ExchangeOnlineManagement
    Connect-ExchangeOnline -AccessToken $token -UserPrincipalName $Account -ShowBanner:$false `
        -CommandName Get-MailboxFolderStatistics,Search-UnifiedAuditLog
    $token = $null
    $folders = @(Get-MailboxFolderStatistics -Identity $Account | Where-Object FolderType -eq 'Archive')
    if ($folders.Count -ne 1 -or !$folders[0].FolderPath) { throw 'Archive folder unavailable.' }
    $archivePath = $folders[0].FolderPath.Replace('\', '/')
    $records = @(Search-UnifiedAuditLog -StartDate $Since.UtcDateTime -EndDate $Until.UtcDateTime `
        -UserIds $Account -Operations Move -ResultSize 1000)
    if ($records.Count -ge 1000 -or @($records | Where-Object ResultCount -gt $records.Count).Count) {
        throw 'Archive audit results are incomplete.'
    }
    @{ count = (Get-ArchivedMessageCount $records $Account $archivePath) } | ConvertTo-Json -Compress
}
finally {
    if (Get-Command Disconnect-ExchangeOnline -ErrorAction SilentlyContinue) {
        Disconnect-ExchangeOnline -Confirm:$false -ErrorAction SilentlyContinue
    }
}
