param([Parameter(Mandatory = $true)][int]$ConsolePid, [string]$Text = "", [switch]$Enter, [int]$DelayMs = 90)
# Purpose: type text into ONE console (the demo terminal) by writing key events into that
# console's own input buffer. No window needs focus, so nothing can land in another program.
# Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices; using Microsoft.Win32.SafeHandles;
public class ConIn {
 [StructLayout(LayoutKind.Explicit, Size = 20)] public struct REC {
  [FieldOffset(0)] public ushort EventType; [FieldOffset(4)] public int KeyDown;
  [FieldOffset(8)] public ushort Repeat; [FieldOffset(10)] public ushort VKey;
  [FieldOffset(12)] public ushort Scan; [FieldOffset(14)] public char Ch; [FieldOffset(16)] public uint Ctrl; }
 [DllImport("kernel32.dll")] public static extern bool FreeConsole();
 [DllImport("kernel32.dll", SetLastError = true)] public static extern bool AttachConsole(uint pid);
 [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern IntPtr CreateFile(
  string n, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr t);
 [DllImport("kernel32.dll", SetLastError = true)] static extern bool WriteConsoleInput(
  IntPtr h, REC[] r, uint n, out uint written);
 [DllImport("user32.dll")] static extern short VkKeyScan(char c);
 static IntPtr h;
 public static bool Open() { h = CreateFile("CONIN$", 0xC0000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero); return h != (IntPtr)(-1); }
 public static void Key(char c, ushort vk) {
  REC[] r = new REC[2]; uint w;
  for (int i = 0; i < 2; i++) { r[i].EventType = 1; r[i].KeyDown = i == 0 ? 1 : 0; r[i].Repeat = 1;
   r[i].VKey = vk; r[i].Scan = 0; r[i].Ch = c; r[i].Ctrl = 0; }
  WriteConsoleInput(h, r, 2, out w); }
 public static void Type(char c) { Key(c, (ushort)(VkKeyScan(c) & 0xFF)); }
 public static void Return() { Key('\r', 0x0D); }
}
"@
[void][ConIn]::FreeConsole()
if (-not [ConIn]::AttachConsole([uint32]$ConsolePid)) { "could not attach to console $ConsolePid"; exit 1 }
if (-not [ConIn]::Open()) { "could not open the console input"; exit 1 }
foreach ($c in $Text.ToCharArray()) { [ConIn]::Type($c); Start-Sleep -Milliseconds $DelayMs }
if ($Enter) { Start-Sleep -Milliseconds 700; [ConIn]::Return() }
