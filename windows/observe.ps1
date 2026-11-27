param([int]$WindowId = 0)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class DesktopState {
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
}
'@
try {
 $apps = @(Get-Process -Name ChatGPT -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })
 if ($WindowId) { $apps = @($apps | Where-Object { $_.MainWindowHandle.ToInt64() -eq $WindowId }) }
 if ($apps.Count -ne 1) { throw "window_count=$($apps.Count); select one with --window" }
 $app = $apps[0]
 if ([DesktopState]::IsIconic($app.MainWindowHandle)) { throw 'window_minimized' }
 $root = [System.Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
 if ($root.Current.IsOffscreen) { throw 'window_offscreen' }
 # Walk only controls, never read ValuePattern, TextPattern, edit contents or chat text.
 $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
 $queue = [Collections.Generic.Queue[object]]::new()
 $queue.Enqueue(@($root,0))
 $buttons = [Collections.Generic.List[object]]::new()
 $docs = [Collections.Generic.List[string]]::new()
 $seen = 0
 while ($queue.Count -gt 0) {
  $entry = $queue.Dequeue(); $el = $entry[0]; $depth = $entry[1]
  $seen++
  if ($seen -gt 2500 -or $depth -gt 45) { throw 'tree_limit' }
  $cur = $el.Current
  if (-not $cur.IsOffscreen) {
   if ($cur.ControlType -eq [System.Windows.Automation.ControlType]::Document) {
    $docs.Add(($el.GetRuntimeId() -join '.'))
   }
   if ($cur.ControlType -eq [System.Windows.Automation.ControlType]::Button) {
    $buttons.Add(@{name=$cur.Name; id=$cur.AutomationId; enabled=$cur.IsEnabled})
   }
   $child = $walker.GetFirstChild($el)
   while ($null -ne $child) { $queue.Enqueue(@($child,($depth+1))); $child = $walker.GetNextSibling($child) }
  }
 }
 # Window title is used only as a local hash to reset state when a conversation changes.
 $sha = [Security.Cryptography.SHA256]::Create()
 $titleHash = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($root.Current.Name)))
 $sha.Dispose()
 @{ok=$true; window=$app.MainWindowHandle.ToInt64(); scope=($docs -join '|'); title_hash=$titleHash; buttons=@($buttons.ToArray())} | ConvertTo-Json -Depth 6 -Compress
} catch {
 @{ok=$false; reason=$_.Exception.Message} | ConvertTo-Json -Compress
}
