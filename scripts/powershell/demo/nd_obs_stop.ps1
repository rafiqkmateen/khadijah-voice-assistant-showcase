param([int]$ObsPid = 0, [switch]$ListOnly)
# Purpose: stop OBS (which is recording) by pressing the button of its own "Active Outputs" box
# with a window message sent straight to that box. No keystroke and no mouse click is sent, so
# nothing can land in another program the person is using.
# Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).
Add-Type -TypeDefinition @"
using System; using System.Collections.Generic; using System.Text; using System.Runtime.InteropServices;
public class ObsBox {
 public delegate bool EP(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] static extern bool EnumWindows(EP p, IntPtr l);
 [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EP p, IntPtr l);
 [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
 [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
 [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
 public static void Enter(IntPtr box) { PostMessage(box, 0x100, (IntPtr)0x0D, (IntPtr)0x001C0001); PostMessage(box, 0x101, (IntPtr)0x0D, unchecked((IntPtr)0xC01C0001)); }
 static string Text(IntPtr h) { var t = new StringBuilder(300); GetWindowText(h, t, 300); return t.ToString(); }
 static string Cls(IntPtr h) { var t = new StringBuilder(300); GetClassName(h, t, 300); return t.ToString(); }
 public static IntPtr Box(uint pid) {
  IntPtr found = IntPtr.Zero;
  EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p);
   if (p == pid && Text(h) == "Active Outputs") found = h; return true; }, IntPtr.Zero);
  return found; }
 public static List<string> Buttons(IntPtr box) {
  var r = new List<string>();
  EnumChildWindows(box, (h, l) => { r.Add(h.ToInt64() + "|" + Cls(h) + "|" + Text(h)); return true; }, IntPtr.Zero);
  return r; }
 public static bool Press(IntPtr box, string label) {
  bool done = false;
  EnumChildWindows(box, (h, l) => { if (!done && Cls(h).Contains("Button") && Text(h).Replace("&", "").StartsWith(label))
   { SendMessage(h, 0xF5, IntPtr.Zero, IntPtr.Zero); done = true; } return true; }, IntPtr.Zero);
  return done; }
}
"@
if ($ObsPid -le 0) { "give the process number of the OBS this demo started (-ObsPid)"; exit 2 }
$obs = Get-Process -Id $ObsPid -ErrorAction SilentlyContinue
if (-not $obs -or $obs.ProcessName -ne "obs64") { "OBS $ObsPid is not running"; exit 0 }
[void]$obs.CloseMainWindow()
$box = [IntPtr]::Zero
for ($i = 0; $i -lt 20 -and $box -eq [IntPtr]::Zero; $i++) { Start-Sleep 1; $box = [ObsBox]::Box([uint32]$obs.Id) }
if ($box -eq [IntPtr]::Zero) { "no Active Outputs box"; exit 1 }
$buttons = [ObsBox]::Buttons($box)
if ($ListOnly) { $buttons; exit 0 }
[ObsBox]::Enter($box)
"sent Enter to the box only"
for ($i = 0; $i -lt 30 -and (Get-Process -Id $ObsPid -ErrorAction SilentlyContinue); $i++) { Start-Sleep 1 }
"obs left: $((Get-Process -Id $ObsPid -ErrorAction SilentlyContinue | Measure-Object).Count)"
