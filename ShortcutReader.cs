using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
namespace ShutdownTimer;
internal static class ShortcutReader
{
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    class ShellLink { }
    [ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellLinkW
    {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int capacity, IntPtr findData, uint flags);
    }
    public static string Read(string path)
    {
        object link = new ShellLink();
        try {
            ((IPersistFile)link).Load(System.IO.Path.GetFullPath(path),0);
            var buffer=new StringBuilder(32768);
            ((IShellLinkW)link).GetPath(buffer,buffer.Capacity,IntPtr.Zero,0);
            if(buffer.Length==0)((IShellLinkW)link).GetPath(buffer,buffer.Capacity,IntPtr.Zero,4);
            var target=Environment.ExpandEnvironmentVariables(buffer.ToString());
            if(string.IsNullOrWhiteSpace(target))throw new InvalidOperationException("Ярлык не содержит файлового пути.");
            return System.IO.Path.GetFullPath(target,System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(path))!);
        } finally {Marshal.FinalReleaseComObject(link);}
    }
}
