param([switch]$Revert)
cls
<#
  Reboot investigation, row 2: switches off three power-saving features that are known to leave laptop
  firmware in a stale state, so we can test whether the random reboots stop.
    1. Fast Startup (HiberbootEnabled -> 0)
    2. USB selective suspend, plugged in and on battery -> Disabled
    3. "Allow the computer to turn off this device" for the MediaTek Bluetooth adapter -> off
  Your own values are saved to logs\reboot_test_settings_before.json first. A second run keeps that first
  record. Run with -Revert to put them back; with nothing saved it changes nothing. Needs an administrator PowerShell window. Changes nothing else.
#>

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$record = Join-Path $root 'logs\reboot_test_settings_before.json'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { Write-Host 'Not an administrator window. Right-click PowerShell, Run as administrator, then run this again.' -ForegroundColor Red; return }

$powerKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
$usbSub = '2a737441-1930-4402-8d77-b2bebba308a3'
$usbSet = '48e6b7a6-50f5-4782-a5d4-53bb8f07e226'
$btMatch = 'USB\VID_0489&PID_E0F6*'

function Get-UsbSuspend($which) {
    $line = (powercfg /q SCHEME_CURRENT $usbSub $usbSet | Select-String "Current $which Power Setting Index").ToString()
    [Convert]::ToInt32($line.Split(':')[1].Trim(), 16)
}

function Get-State {
    $bt = Get-CimInstance -Namespace root\wmi -ClassName MSPower_DeviceEnable | Where-Object { $_.InstanceName -like $btMatch } |
        ForEach-Object { [pscustomobject]@{ InstanceName = $_.InstanceName; Enable = $_.Enable } }
    [pscustomobject]@{
        FastStartup = (Get-ItemProperty $powerKey).HiberbootEnabled
        UsbSuspendAC = Get-UsbSuspend 'AC'
        UsbSuspendDC = Get-UsbSuspend 'DC'
        Bluetooth = @($bt)
    }
}

# $bt lists each adapter and whether it may be switched off; an adapter not listed gets $btOther,
# or is left alone when $btOther is $null.
function Set-All($fast, $usbAc, $usbDc, $bt, $btOther) {
    if ($null -eq $fast) { Remove-ItemProperty -Path $powerKey -Name HiberbootEnabled }
    else { Set-ItemProperty -Path $powerKey -Name HiberbootEnabled -Value $fast -Type DWord }
    powercfg /setacvalueindex SCHEME_CURRENT $usbSub $usbSet $usbAc | Out-Null
    powercfg /setdcvalueindex SCHEME_CURRENT $usbSub $usbSet $usbDc | Out-Null
    powercfg /setactive SCHEME_CURRENT | Out-Null
    foreach ($device in @(Get-CimInstance -Namespace root\wmi -ClassName MSPower_DeviceEnable | Where-Object { $_.InstanceName -like $btMatch })) {
        $saved = @($bt | Where-Object { $_.InstanceName -eq $device.InstanceName })
        $enable = if ($saved.Count) { $saved[0].Enable } else { $btOther }
        if ($null -ne $enable) { Set-CimInstance -InputObject $device -Property @{ Enable = [bool]$enable } }
    }
}

function Read-Record($path) {
    if (Test-Path -LiteralPath $path) { Get-Content -LiteralPath $path -Raw | ConvertFrom-Json }
}

function Write-Record($path, $saved) {
    $saved | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $path -Encoding utf8
}

# Saved once: a record not yet put back still holds his own values, so it is kept.
function Save-Before($path, $state) {
    $saved = Read-Record $path
    if ($saved -and -not $saved.PutBack) {
        Write-Host "Your earlier saved values are kept: $path" -ForegroundColor Green
        return
    }
    $state | Add-Member -NotePropertyName PutBack -NotePropertyValue $false -Force
    Write-Record $path $state
    Write-Host "Previous values saved to $path" -ForegroundColor Green
}

function Restore-Before($path) {
    $saved = Read-Record $path
    if (-not $saved) {
        Write-Host "No saved values at $path, so nothing was changed." -ForegroundColor Yellow
        return
    }
    Write-Host 'Putting your saved values back.' -ForegroundColor Yellow
    Set-All $saved.FastStartup $saved.UsbSuspendAC $saved.UsbSuspendDC $saved.Bluetooth $null
    $saved.PutBack = $true
    Write-Record $path $saved
}

$before = Get-State
if ($Revert) {
    Restore-Before $record
} else {
    Save-Before $record $before
    Set-All 0 0 0 @() $false
}
$after = Get-State
Write-Host "`nBEFORE" -ForegroundColor Cyan; $before | Format-List
Write-Host 'AFTER' -ForegroundColor Cyan; $after | Format-List
Write-Host 'Done. Restart is not required. Fast Startup only takes effect at your next shutdown.' -ForegroundColor Green
