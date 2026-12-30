param([string]$Do = "info", [int]$X = 30, [int]$Y = 15, [int]$W = 0, [int]$H = 0, [string]$Text = "", [int]$ClickX = 0, [int]$ClickY = 0, [string]$Out = "")
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @"
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Text; using System.Drawing; using System.Drawing.Imaging;
public class WinQ {
 public delegate bool EnumProc(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
 [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int w, int hh, bool r);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h, out RECT r);
 [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h, ref POINT p);
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
 [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
 [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
 [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
 public static IntPtr Handle = IntPtr.Zero;
 public static string Find() {
  string res = ""; Handle = IntPtr.Zero;
  EnumWindows((h,l)=>{ var c=new StringBuilder(100); GetClassName(h,c,100); if (c.ToString()=="Chrome_WidgetWin_1" && IsWindowVisible(h)) { var t=new StringBuilder(300); GetWindowText(h,t,300); if (t.ToString().StartsWith("Khadijah") && !t.ToString().Contains("Edge")) { Handle = h; } } return true; }, IntPtr.Zero);
  if (Handle != IntPtr.Zero) { RECT r,cr; GetWindowRect(Handle,out r); GetClientRect(Handle,out cr); POINT p; p.X=0; p.Y=0; ClientToScreen(Handle, ref p); res = "win "+r.L+","+r.T+" "+(r.R-r.L)+"x"+(r.B-r.T)+" client "+cr.R+"x"+cr.B+" clientOrigin "+p.X+","+p.Y; }
  return res; }
 public static void Click(int cx, int cy) {
  POINT p; p.X = cx; p.Y = cy; ClientToScreen(Handle, ref p); SetForegroundWindow(Handle); System.Threading.Thread.Sleep(250);
  SetCursorPos(p.X, p.Y); System.Threading.Thread.Sleep(150); mouse_event(2,0,0,0,UIntPtr.Zero); mouse_event(4,0,0,0,UIntPtr.Zero); }
 public static void Shot(string path) {
  RECT cr; GetClientRect(Handle,out cr);
  using (var bmp = new Bitmap(cr.R, cr.B)) { using (var g = Graphics.FromImage(bmp)) { IntPtr dc = g.GetHdc(); PrintWindow(Handle, dc, 3); g.ReleaseHdc(dc); } bmp.Save(path, ImageFormat.Png); } }
}
"@
[void][WinQ]::SetProcessDPIAware()
$info = [WinQ]::Find()
if (-not $info) { "no Khadijah app window"; exit 1 }
Add-Type -AssemblyName System.Windows.Forms
switch ($Do) {
  "info" { $info }
  "move" { [void][WinQ]::MoveWindow([WinQ]::Handle, $X, $Y, $W, $H, $true); Start-Sleep 2; [WinQ]::Find() }
  "shot" { [WinQ]::Shot($Out); "saved" }
  "key" { [WinQ]::Click($ClickX, $ClickY); [System.Windows.Forms.SendKeys]::SendWait($Text); "keyed" }
  "click" { [WinQ]::Click($ClickX, $ClickY); "clicked" }
  "say" {
    [WinQ]::Click($ClickX, $ClickY)
    [System.Windows.Forms.SendKeys]::SendWait("^a")
    Start-Sleep -Milliseconds 200
    Set-Clipboard -Value $Text
    Start-Sleep -Milliseconds 300
    [System.Windows.Forms.SendKeys]::SendWait("^v")
    Start-Sleep -Milliseconds 300
    [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
    "sent"
  }
}
