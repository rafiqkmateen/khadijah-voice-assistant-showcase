param(
  [string]$Do = "info",
  [string]$Title = "Network Doctor",
  [string]$Class = "",
  [int]$X = 0, [int]$Y = 0, [int]$W = 0, [int]$H = 0,
  [int]$ClickX = 0, [int]$ClickY = 0,
  [string]$Out = ""
)
# Purpose: look at, place, click and photograph one window of the Network Doctor demo.
# Owner: maintainer. Version 0.1.0 (0.1.0: first version, 2026-11-18). Never touches his own pages:
# a window is chosen only when its title equals -Title (default "Network Doctor") and,
# when given, its class equals -Class. "chrome-list" only reads the titles of Chrome windows.
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @"
using System; using System.Collections.Generic; using System.Runtime.InteropServices;
using System.Text; using System.Drawing; using System.Drawing.Imaging;
public class NdWin {
 public delegate bool EnumProc(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
 [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool MoveWindow(IntPtr h, int x, int y, int w, int hh, bool r);
 [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h, out RECT r);
 [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h, ref POINT p);
 [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
 [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
 [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
 [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
 public static IntPtr Handle = IntPtr.Zero;
 public static List<string> Titles(string cls) {
  var l = new List<string>();
  EnumWindows((h,p)=>{ var c=new StringBuilder(200); GetClassName(h,c,200);
   if (c.ToString()==cls && IsWindowVisible(h)) { var t=new StringBuilder(400); GetWindowText(h,t,400); l.Add(t.ToString()); }
   return true; }, IntPtr.Zero);
  return l; }
 public static string Find(string title, string cls) {
  Handle = IntPtr.Zero;
  EnumWindows((h,p)=>{ if (!IsWindowVisible(h)) return true;
   var c=new StringBuilder(200); GetClassName(h,c,200);
   if (cls != "" && c.ToString() != cls) return true;
   var t=new StringBuilder(400); GetWindowText(h,t,400);
   if (t.ToString() == title) { Handle = h; }
   return true; }, IntPtr.Zero);
  if (Handle == IntPtr.Zero) return "";
  RECT r,cr; GetWindowRect(Handle,out r); GetClientRect(Handle,out cr);
  POINT q; q.X=0; q.Y=0; ClientToScreen(Handle, ref q);
  return "win "+r.L+","+r.T+" "+(r.R-r.L)+"x"+(r.B-r.T)+" client "+cr.R+"x"+cr.B+" clientOrigin "+q.X+","+q.Y; }
 public static void Move(int x,int y,int w,int h) { MoveWindow(Handle,x,y,w,h,true); }
 public static void Click(int cx,int cy) {
  POINT p; p.X=cx; p.Y=cy; ClientToScreen(Handle, ref p); SetForegroundWindow(Handle);
  System.Threading.Thread.Sleep(250); SetCursorPos(p.X,p.Y); System.Threading.Thread.Sleep(150);
  mouse_event(2,0,0,0,UIntPtr.Zero); mouse_event(4,0,0,0,UIntPtr.Zero); }
 public static void Shot(string path) {
  RECT cr; GetClientRect(Handle,out cr);
  using (var bmp = new Bitmap(cr.R, cr.B)) { using (var g = Graphics.FromImage(bmp)) {
   IntPtr dc = g.GetHdc(); PrintWindow(Handle, dc, 3); g.ReleaseHdc(dc); } bmp.Save(path, ImageFormat.Png); } }
}
"@
[void][NdWin]::SetProcessDPIAware()
if ($Do -eq "chrome-list") { [NdWin]::Titles("Chrome_WidgetWin_1") | Sort-Object; exit 0 }
$info = [NdWin]::Find($Title, $Class)
if (-not $info) { "no window titled '$Title'"; exit 1 }
switch ($Do) {
  "info" { $info }
  "move" { [NdWin]::Move($X, $Y, $W, $H); [NdWin]::Find($Title, $Class) }
  "click" { [NdWin]::Click($ClickX, $ClickY); "clicked" }
  "shot" { [NdWin]::Shot($Out); "saved $Out" }
  default { "unknown -Do $Do"; exit 2 }
}
