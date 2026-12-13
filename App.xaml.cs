using System.Windows;
using System.Threading;
namespace ShutdownTimer;
public partial class App : Application {
    Mutex? mutex; EventWaitHandle? activate; RegisteredWaitHandle? registration; bool owner;
    protected override void OnStartup(StartupEventArgs e) {
        base.OnStartup(e);
        var sid=System.Security.Principal.WindowsIdentity.GetCurrent().User!.Value;
        var name=@"Local\ShutdownTimer2_"+sid;
        activate=new EventWaitHandle(false,EventResetMode.AutoReset,name+"_activate");
        mutex=new Mutex(true,name,out owner);
        if(!owner){activate.Set();Shutdown();return;}
        var window=new MainWindow();MainWindow=window;
        registration=ThreadPool.RegisterWaitForSingleObject(activate,(_,_)=>Dispatcher.BeginInvoke(new Action(window.RestoreFromTray)),null,Timeout.Infinite,false);
        window.Show();
    }
    protected override void OnSessionEnding(SessionEndingCancelEventArgs e){base.OnSessionEnding(e);if(!e.Cancel && MainWindow is MainWindow window)window.AllowSessionExit();}
    protected override void OnExit(ExitEventArgs e){registration?.Unregister(null);activate?.Dispose();if(owner)mutex?.ReleaseMutex();mutex?.Dispose();base.OnExit(e);}
}
