param([switch]$Revert)
cls
<#
  Reboot investigation, row 2: switches off three power-saving features that are known to leave laptop
  firmware in a stale state, so we can test whether the random reboots stop.
    1. Fast Startup (HiberbootEnabled -> 0)
    2. USB selective suspend, plugged in and on battery -> Disabled
    3. "Allow the computer to turn off this device" for the MediaTek Bluetooth adapter -> off
  Every previous value is written to logs\reboot_test_settings_before.txt first. Run with -Revert to put
  them back. Needs an administrator PowerShell window. Changes nothing else.
#>

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$record = Join-Path $root 'logs\reboot_test_settings_before.txt'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { Write-Host 'Not an administrator window. Right-click PowerShell, Run as administrator, then run this again.' -ForegroundColor Red; return }

$powerKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
$usbSub = '2a737441-1930-4402-8d77-b2bebba308a3'
$usbSet = '48e6b7a6-50f5-4782-a5d4-53bb8f07e226'
$btMatch = 'USB\VID_0489&PID_E0F6*'

function Get-State {
    $ac = (powercfg /q SCHEME_CURRENT $usbSub $usbSet | Select-String 'Current AC Power Setting Index').ToString().Split(':')[1].Trim()
    $dc = (powercfg /q SCHEME_CURRENT $usbSub $usbSet | Select-String 'Current DC Power Setting Index').ToString().Split(':')[1].Trim()
    $bt = Get-CimInstance -Namespace root\wmi -ClassName MSPower_DeviceEnable | Where-Object { $_.InstanceName -like $btMatch } | ForEach-Object { "$($_.InstanceName)=$($_.Enable)" }
    [pscustomobject]@{
        FastStartup = (Get-ItemProperty $powerKey).HiberbootEnabled
        UsbSuspendAC = $ac
        UsbSuspendDC = $dc
        BluetoothPowerOff = $bt -join '; '
    }
}

function Set-All($fast, $usb, $btEnable) {
    Set-ItemProperty -Path $powerKey -Name HiberbootEnabled -Value $fast -Type DWord
    powercfg /setacvalueindex SCHEME_CURRENT $usbSub $usbSet $usb | Out-Null
    powercfg /setdcvalueindex SCHEME_CURRENT $usbSub $usbSet $usb | Out-Null
    powercfg /setactive SCHEME_CURRENT | Out-Null
    Get-CimInstance -Namespace root\wmi -ClassName MSPower_DeviceEnable | Where-Object { $_.InstanceName -like $btMatch } |
        ForEach-Object { Set-CimInstance -InputObject $_ -Property @{ Enable = $btEnable } }
}

$before = Get-State
if ($Revert) {
    Write-Host 'Putting the original values back (Fast Startup on, USB suspend enabled, Bluetooth power-saving on).' -ForegroundColor Yellow
    Set-All 1 1 $true
} else {
    ("Saved " + (Get-Date -Format 's') + "`r`n" + ($before | Format-List | Out-String)) | Set-Content -Path $record -Encoding utf8
    Write-Host "Previous values saved to $record" -ForegroundColor Green
    Set-All 0 0 $false
}
$after = Get-State
Write-Host "`nBEFORE" -ForegroundColor Cyan; $before | Format-List
Write-Host 'AFTER' -ForegroundColor Cyan; $after | Format-List
Write-Host 'Done. Restart is not required. Fast Startup only takes effect at your next shutdown.' -ForegroundColor Green
