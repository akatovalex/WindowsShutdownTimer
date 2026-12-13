using System.Diagnostics;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;
namespace ShutdownTimer;
internal static class SystemCommand
{
    [DllImport("kernel32.dll")] static extern uint GetOEMCP();
    static SystemCommand() => Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
    public static async Task<string> Run(string file,params string[] args){var info=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,file)){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.GetEncoding((int)GetOEMCP()),StandardErrorEncoding=Encoding.GetEncoding((int)GetOEMCP())};foreach(var a in args)info.ArgumentList.Add(a);using var p=Process.Start(info)??throw new Exception("Не удалось запустить системную команду.");var output=p.StandardOutput.ReadToEndAsync();var error=p.StandardError.ReadToEndAsync();using var cts=new CancellationTokenSource(TimeSpan.FromSeconds(15));try{await p.WaitForExitAsync(cts.Token);}catch(OperationCanceledException){try{p.Kill();}catch(InvalidOperationException){}throw new Exception("Истекло время ожидания. Проверьте состояние Windows.");}var result=await output;var err=await error;if(p.ExitCode!=0)throw new Exception($"Windows: код {p.ExitCode}. {err} {result}");return result;}
}
