using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Windows.Automation;

static class Program
{
    [DllImport("user32.dll")]
    static extern bool IsIconic(IntPtr window);

    static void Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        object snapshot;
        try { snapshot = Observe(args.Length == 0 ? 0 : long.Parse(args[0])); }
        catch (Exception error) { snapshot = new { ok = false, reason = error.GetType().Name }; }
        Console.WriteLine(JsonSerializer.Serialize(snapshot));
    }

    static object Observe(long selected)
    {
        var handles = new List<IntPtr>();
        foreach (var app in Process.GetProcessesByName("ChatGPT"))
        {
            using (app)
            {
                var handle = app.MainWindowHandle;
                if (handle != IntPtr.Zero && (selected == 0 || handle.ToInt64() == selected))
                    handles.Add(handle);
            }
        }
        if (handles.Count != 1 || IsIconic(handles[0]))
            return new { ok = false, reason = "ChatGPT 窗口未打开、已最小化或有多个窗口" };
        var root = AutomationElement.FromHandle(handles[0]);
        if (root.Current.IsOffscreen)
            return new { ok = false, reason = "ChatGPT 窗口不可见" };
        var filter = new AndCondition(Automation.ControlViewCondition,
            new PropertyCondition(AutomationElement.IsOffscreenProperty, false),
            new OrCondition(
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button),
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Document)));
        var cache = new CacheRequest();
        cache.Add(AutomationElement.NameProperty);
        cache.Add(AutomationElement.AutomationIdProperty);
        cache.Add(AutomationElement.ControlTypeProperty);
        cache.Add(AutomationElement.IsEnabledProperty);
        cache.Add(AutomationElement.RuntimeIdProperty);
        AutomationElementCollection matches;
        using (cache.Activate()) matches = root.FindAll(TreeScope.Descendants, filter);
        if (matches.Count > 2500) return new { ok = false, reason = "界面控件过多" };
        var documents = new List<string>();
        var buttons = new List<object>();
        foreach (AutomationElement element in matches)
        {
            if (element.Cached.ControlType == ControlType.Document)
                documents.Add(string.Join(".", (int[])element.GetCachedPropertyValue(AutomationElement.RuntimeIdProperty)));
            else
                buttons.Add(new { name = element.Cached.Name, id = element.Cached.AutomationId, enabled = element.Cached.IsEnabled });
        }
        var title = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(root.Current.Name ?? "")));
        return new { ok = true, window = handles[0].ToInt64(), scope = string.Join("|", documents), title_hash = title, buttons };
    }
}
