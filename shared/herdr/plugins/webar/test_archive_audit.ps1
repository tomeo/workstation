$ErrorActionPreference = 'Stop'
$mailbox = 'owner@example.test'
$now = [DateTimeOffset]::UtcNow
. "$PSScriptRoot/archive_audit.ps1" -Account $mailbox -Since $now.AddHours(-1) -Until $now

function New-MoveRecord($Id, $Messages, $Destination = 'Archive', $Actor = $mailbox) {
    @{ AuditData = @{
        Id = $Id
        Operation = 'Move'
        UserId = $Actor
        MailboxOwnerUPN = $mailbox
        ResultStatus = 'Succeeded'
        DestFolder = @{ Path = $Destination }
        AffectedItems = @($Messages | ForEach-Object { @{ InternetMessageId = $_ } })
    } | ConvertTo-Json -Depth 4 -Compress }
}

$first = New-MoveRecord 'a' @('<one@example.test>', '<two@example.test>')
$records = @(
    $first,
    $first,
    (New-MoveRecord 'b' @('<three@example.test>', '<other@example.test>')),
    (New-MoveRecord 'c' @('<excluded@example.test>') 'Inbox'),
    (New-MoveRecord 'd' @('<excluded@example.test>') 'Archive' 'delegate@example.test')
)
$count = Get-ArchivedConversationCount $records $mailbox '/Archive' {
    param($ids)
    if ($ids.Count -ne 4 -or $ids -contains '<excluded@example.test>') {
        throw 'Unexpected messages handed to the conversation resolver.'
    }
    foreach ($id in $ids) {
        if ($id -eq '<other@example.test>') { 'thread-2' } else { 'thread-1' }
    }
}
if ($count -ne 2) { throw "Expected 2 conversations, got $count." }
if ((Get-ArchivedConversationCount @() $mailbox '/Archive' { throw 'No lookup expected' }) -ne 0) {
    throw 'Expected zero conversations when nothing was archived.'
}
Write-Output 'Archive conversation count tests passed.'
