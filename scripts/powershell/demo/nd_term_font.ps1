param([int]$Size = 30, [string]$Face = "Consolas")
# Purpose: set the font of THIS console window only (not the system's console settings).
# Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18).
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public class NdFont {
 [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
 public struct CFI { public uint cbSize; public uint nFont; public short X; public short Y;
  public int FontFamily; public int FontWeight;
  [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string FaceName; }
 [DllImport("kernel32.dll", SetLastError = true)] static extern IntPtr GetStdHandle(int n);
 [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetCurrentConsoleFontEx(
  IntPtr h, bool max, ref CFI i);
 public static bool Set(string face, short size) {
  CFI i = new CFI(); i.cbSize = (uint)Marshal.SizeOf(typeof(CFI)); i.nFont = 0; i.X = 0; i.Y = size;
  i.FontFamily = 54; i.FontWeight = 400; i.FaceName = face;
  return SetCurrentConsoleFontEx(GetStdHandle(-11), false, ref i); }
}
"@
[void][NdFont]::Set($Face, [int16]$Size)
