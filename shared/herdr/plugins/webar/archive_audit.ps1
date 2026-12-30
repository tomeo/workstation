param(
    [Parameter(Mandatory)][string]$Account,
    [Parameter(Mandatory)][DateTimeOffset]$Since,
    [Parameter(Mandatory)][DateTimeOffset]$Until
)

$ErrorActionPreference = 'Stop'
$WarningPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

function Get-ArchivedConversationCount($Records, [string]$Mailbox, [string]$ArchivePath,
                                      [scriptblock]$ResolveConversations) {
    $seen = [System.Collections.Generic.HashSet[string]]::new()
    $messages = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($record in $Records) {
        $data = $record.AuditData | ConvertFrom-Json
        if ($data.Operation -ne 'Move' -or $data.UserId -ne $Mailbox -or
            $data.MailboxOwnerUPN -ne $Mailbox -or $data.ResultStatus -notin @('Succeeded', 'Success')) {
            continue
        }
        $destination = if ($data.DestFolder.Path) { $data.DestFolder.Path } else { $data.DestFolderPathName }
        if (!$destination -or $destination.Replace('\', '/').Trim('/') -ne $ArchivePath.Trim('/')) {
            continue
        }
        if ($data.Id -and !$seen.Add([string]$data.Id)) { continue }
        if ($data.AffectedItems) { $items = @($data.AffectedItems) }
        elseif ($data.Item) { $items = @($data.Item) }
        else { throw 'An archive event did not identify the affected messages.' }
        foreach ($item in $items) {
            if (!$item.InternetMessageId) { throw 'An archived message did not have an Internet message ID.' }
            [void]$messages.Add([string]$item.InternetMessageId)
        }
    }
    if (!$messages.Count) { return 0 }
    $conversations = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($id in (& $ResolveConversations @($messages))) {
        [void]$conversations.Add([string]$id)
    }
    return $conversations.Count
}

function Get-ConversationIds([string[]]$MessageIds, [string]$Mailbox) {
    $token = wsg graph token --scopes Mail.ReadWrite
    if ($LASTEXITCODE -ne 0 -or !$token) { throw 'Graph token unavailable.' }
    $headers = @{ Authorization = "Bearer $token" }
    $graph = 'https://graph.microsoft.com/v1.0'
    $me = Invoke-RestMethod -Uri ($graph + '/me?$select=mail,userPrincipalName') -Headers $headers -TimeoutSec 8
    if ($Mailbox -notin @($me.mail, $me.userPrincipalName)) { throw 'Wrong Graph mailbox.' }
    for ($start = 0; $start -lt $MessageIds.Count; $start += 20) {
        $end = [Math]::Min($start + 20, $MessageIds.Count)
        $requests = @(
            for ($i = $start; $i -lt $end; $i++) {
                $id = $MessageIds[$i].Replace("'", "''")
                $filter = [Uri]::EscapeDataString("internetMessageId eq '$id'")
                @{
                    id = [string]$i
                    method = 'GET'
                    url = '/me/messages?$select=conversationId&$top=20&$filter=' + $filter
                }
            }
        )
        $body = @{ requests = $requests } | ConvertTo-Json -Depth 5 -Compress
        $batch = Invoke-RestMethod -Uri ($graph + '/$batch') -Method Post -Headers $headers `
            -ContentType 'application/json' -Body $body -TimeoutSec 10
        $expected = [System.Collections.Generic.HashSet[string]]::new()
        foreach ($request in $requests) { [void]$expected.Add($request.id) }
        foreach ($response in $batch.responses) {
            if (!$expected.Remove([string]$response.id) -or $response.status -ne 200 -or
                $response.body.'@odata.nextLink') {
                throw 'A conversation lookup did not complete.'
            }
            $ids = @($response.body.value.conversationId | Where-Object { $_ } | Select-Object -Unique)
            if ($ids.Count -ne 1) { throw 'An archived message could not be resolved to one conversation.' }
            $ids[0]
        }
        if ($expected.Count) { throw 'Graph omitted a conversation lookup.' }
    }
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
    $count = Get-ArchivedConversationCount $records $Account $archivePath {
        param([string[]]$ids)
        Get-ConversationIds $ids $Account
    }
    @{ count = $count } | ConvertTo-Json -Compress
}
finally {
    if (Get-Command Disconnect-ExchangeOnline -ErrorAction SilentlyContinue) {
        Disconnect-ExchangeOnline -Confirm:$false -ErrorAction SilentlyContinue
    }
}
