using System.Windows;
using System.IO;
using System.Text.Json;
using Forms=System.Windows.Forms;
namespace ShutdownTimer;
public partial class MainWindow {
    Forms.NotifyIcon? tray; System.Drawing.Icon? trayIcon; bool closing; bool exitRequested; bool forceLibraryRefresh;
    void InitializeTray(){
        trayIcon=System.Drawing.Icon.ExtractAssociatedIcon(Environment.ProcessPath!) ?? (System.Drawing.Icon)System.Drawing.SystemIcons.Application.Clone();
        var menu=new Forms.ContextMenuStrip();
        menu.Items.Add("Открыть",null,(_,_)=>Dispatcher.Invoke(RestoreFromTray));
        menu.Items.Add("Отменить системный таймер",null,(_,_)=>Dispatcher.Invoke(()=>{if(target!=null)Cancel(this,new RoutedEventArgs());}));
        menu.Items.Add("Выход",null,(_,_)=>Dispatcher.Invoke(ExitApplication));
        tray=new Forms.NotifyIcon{Icon=trayIcon,Text="ShutdownTimer",ContextMenuStrip=menu,Visible=true};
        tray.DoubleClick+=(_,_)=>Dispatcher.Invoke(RestoreFromTray);
        Closed+=(_,_)=>menu.Dispose();
    }
    void ExitApplication(){exitRequested=true;Close();}
    internal void AllowSessionExit(){exitRequested=true;}
    public void RestoreFromTray(){if(closing)return;Show();if(WindowState==WindowState.Minimized)WindowState=WindowState.Normal;Activate();}
    static void AtomicWrite(string path,string content){Directory.CreateDirectory(Path.GetDirectoryName(path)!);var temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";try{using(var stream=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){using(var writer=new StreamWriter(stream,leaveOpen:true)){writer.Write(content);writer.Flush();}stream.Flush(true);}File.Move(temp,path,true);}finally{try{File.Delete(temp);}catch{}}}
    sealed record LibraryCache(string[] Roots,DateTime Created,List<string> Files,List<string> Log,string Summary);
    static string CachePath=>Path.Combine(Path.GetDirectoryName(PreferencesPath)!,"music-cache.json");
    (List<string> Files,List<string> Log,string Summary) CachedScan(string[] roots,CancellationToken token,bool force){
        if(!force)try{var cache=JsonSerializer.Deserialize<LibraryCache>(File.ReadAllText(CachePath));if(cache!=null&&cache.Roots.SequenceEqual(roots,StringComparer.OrdinalIgnoreCase)&&DateTime.UtcNow-cache.Created<TimeSpan.FromHours(12)&&cache.Files.Count<=10000){var files=cache.Files.Where(p=>{token.ThrowIfCancellationRequested();return AudioFile(p)&&File.Exists(p);}).ToList();if(files.Count==cache.Files.Count)return(files,cache.Log,cache.Summary+" (кэш)");}}catch(Exception ex) when(ex is not OperationCanceledException){}
        var result=ScanMusic(roots,token);token.ThrowIfCancellationRequested();try{AtomicWrite(CachePath,JsonSerializer.Serialize(new LibraryCache(roots,DateTime.UtcNow,result.Files,result.Log,result.Summary)));}catch{}return result;
    }
    void RefreshLibrary(object s,RoutedEventArgs e){forceLibraryRefresh=true;ReloadMusicFolders();}
}
