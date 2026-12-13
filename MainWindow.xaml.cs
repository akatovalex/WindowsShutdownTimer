using System.Diagnostics;
using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
namespace ShutdownTimer;
public partial class MainWindow : Window
{
    readonly DispatcherTimer clock = new() { Interval = TimeSpan.FromSeconds(1) };
    DateTimeOffset? target;
    readonly CheckBox[] days;
    bool busy;
    Alarm? editing;
    bool resettingDemo;
    void DemoChanged(object s, SelectionChangedEventArgs e) { if(preferencesReady && !resettingDemo) ApplyDemo(s,new RoutedEventArgs()); }
    void ApplyDemo(object s,RoutedEventArgs e){if(DemoDate.SelectedDate is DateTime date && TimeOnly.TryParseExact(DemoTime.Text,"HH:mm",CultureInfo.InvariantCulture,DateTimeStyles.None,out var time)) Sky.Offset=date.Date+time.ToTimeSpan()-DateTime.UtcNow.AddHours(3);else Status.Text="Выберите дату и время ЧЧ:ММ.";}
    void ResetDemo(object s,RoutedEventArgs e){resettingDemo=true;try{DemoDate.SelectedDate=DateTime.UtcNow.AddHours(3).Date;DemoTime.Text=DateTime.UtcNow.AddHours(3).ToString("HH:mm");Sky.Offset=TimeSpan.Zero;}finally{resettingDemo=false;}}
    DateTime? nextPower;
    int ticks; bool refreshing;
    readonly System.Windows.Media.MediaPlayer music = new();
    bool preferencesReady;
    void VolumeChanged(object s,RoutedPropertyChangedEventArgs<double> e){if(!preferencesReady)return;music.Volume=e.NewValue/100;SavePreferences();}
    void FpsChanged(object s,SelectionChangedEventArgs e){if(!preferencesReady)return;Sky.FramesPerSecond=new[]{15,30,60}[Math.Max(0,Fps.SelectedIndex)];SavePreferences();}
    void MusicToggle(object s,RoutedEventArgs e){ApplyMusic(); SavePreferences();}
    void PlaybackToggle(object s,RoutedEventArgs e){if(scanning)return;if(MusicEnabled.IsChecked!=true){MusicEnabled.IsChecked=true;MusicToggle(s,e);return;}if(paused){paused=false;music.Play();PlaybackButton.Content="Ⅱ";}else{paused=true;music.Pause();PlaybackButton.Content="▶";}SavePreferences();}
    void ResumeChanged(object s,RoutedEventArgs e){if(preferencesReady)SavePreferences();}
    string? savedTrack; double savedPosition; double pendingPosition; bool openingTrack;
    int metadataGeneration;
    async void ReadMetadata(string path){
        int generation=++metadataGeneration;CoverArt.Source=null;TrackTitle.Text=System.IO.Path.GetFileNameWithoutExtension(path);TrackArtist.Text=TrackAlbum.Text="";
        try{var data=await Task.Run(()=>{
            using var file=TagLib.File.Create(path);var tag=file.Tag;System.Windows.Media.Imaging.BitmapImage? image=null;
            var pic=tag.Pictures.FirstOrDefault(x=>x.Type==TagLib.PictureType.FrontCover)??tag.Pictures.FirstOrDefault();
            if(pic!=null&&pic.Data.Count<=20_000_000){using var stream=new System.IO.MemoryStream(pic.Data.Data);image=new();image.BeginInit();image.CacheOption=System.Windows.Media.Imaging.BitmapCacheOption.OnLoad;image.DecodePixelWidth=480;image.StreamSource=stream;image.EndInit();image.Freeze();}
            return (Title:tag.Title,Artist:string.Join(" · ",tag.Performers),Album:tag.Album,Image:image);
        });if(generation!=metadataGeneration||closing)return;if(!string.IsNullOrWhiteSpace(data.Title))TrackTitle.Text=data.Title;TrackArtist.Text=data.Artist;TrackAlbum.Text=data.Album??"";CoverArt.Source=data.Image;
        }catch(Exception ex){if(generation==metadataGeneration&&!closing)musicLog.Add("Метаданные: "+ex.Message);}
    }
    void MediaReady(){openingTrack=false;if(pendingPosition>0&&music.NaturalDuration.HasTimeSpan)music.Position=TimeSpan.FromSeconds(Math.Clamp(pendingPosition,0,Math.Max(0,music.NaturalDuration.TimeSpan.TotalSeconds-0.25)));pendingPosition=0;RefreshPosition();}

    readonly List<string> tracks = new();
    int trackIndex;
    readonly List<string> folders = new();
    bool paused;
    void UpdateFolders(){MusicFolders.ItemsSource=folders.ToArray();}
    void ChooseMusicFolder(object s,RoutedEventArgs e){var dialog=new Microsoft.Win32.OpenFolderDialog{Multiselect=true};if(folders.Count>0&&System.IO.Directory.Exists(folders[0]))dialog.InitialDirectory=folders[0];if(dialog.ShowDialog(this)==true){foreach(var folder in dialog.FolderNames)if(!SafeMusicRoot(folder)){MessageBox.Show(this,"Выберите музыкальную папку, а не корень диска или сетевого ресурса.");}else if(!folders.Contains(folder,StringComparer.OrdinalIgnoreCase))folders.Add(folder);UpdateFolders();BuiltInMusic.IsChecked=false;ReloadMusicFolders();}}
    void RemoveMusicFolder(object s,RoutedEventArgs e){if(MusicFolders.SelectedItem is string folder){folders.Remove(folder);UpdateFolders();ReloadMusicFolders();}}
    void ReloadMusicFolders(){if(!scanning){savedTrack=tracks.Count>0?tracks[trackIndex]:null;savedPosition=openingTrack?pendingPosition:music.Position.TotalSeconds;}ApplyMusic(true);SavePreferences();}
    void StopMusic(object s,RoutedEventArgs e){MusicEnabled.IsChecked=false;paused=false;ApplyMusic();SavePreferences();}
    void DefaultMusic(object s,RoutedEventArgs e){ApplyMusic();SavePreferences();}
    void PreviousMusic(object s,RoutedEventArgs e){if(MusicEnabled.IsChecked==true && tracks.Count>0){trackIndex=(trackIndex+tracks.Count-1)%tracks.Count;PlayTrack();}}
    void NextMusic(object s,RoutedEventArgs e){if(MusicEnabled.IsChecked==true && tracks.Count>0){trackIndex=(trackIndex+1)%tracks.Count;PlayTrack();}}
    static bool AudioFile(string p)=>new[]{".wav",".mp3",".wma",".m4a",".aac"}.Contains(System.IO.Path.GetExtension(p),StringComparer.OrdinalIgnoreCase);
    static string DefaultMusicFolder => System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"Музыка");
    readonly List<string> musicLog = new();
    string? ResolveTrack(string p,List<string> log)
    {
        if(!p.EndsWith(".lnk",StringComparison.OrdinalIgnoreCase))return p;
        try {
            var target=ShortcutReader.Read(p);
            log.Add($"{p} → {target}" + (!System.IO.File.Exists(target)?" [файл отсутствует]":!AudioFile(target)?" [неподдерживаемый формат]":" [OK]"));
            return target;
        } catch(Exception ex){log.Add($"{p}: {ex.Message}");return null;}
    }
    void MusicDiagnostics(object s,RoutedEventArgs e) => MessageBox.Show(this,musicLog.Count==0?"Ярлыки не обнаружены. Включите музыку и выберите папку с ярлыками.":string.Join(Environment.NewLine,musicLog),"Диагностика музыки");
    bool updatingPosition, seeking;
    void RefreshPosition(){if(seeking)return;updatingPosition=true;try{var duration=music.NaturalDuration;bool ready=duration.HasTimeSpan && duration.TimeSpan.TotalSeconds>0;TrackPosition.IsEnabled=ready;TrackPosition.Maximum=ready?duration.TimeSpan.TotalSeconds:1;TrackPosition.Value=ready?Math.Clamp(music.Position.TotalSeconds,0,TrackPosition.Maximum):0;PositionInfo.Text=FormatPosition(TrackPosition.Value)+" / "+(ready?FormatPosition(TrackPosition.Maximum):"--:--");}finally{updatingPosition=false;}}
    static string FormatPosition(double seconds){var t=TimeSpan.FromSeconds(seconds);return $"{(int)t.TotalMinutes:00}:{t.Seconds:00}";}
    void PositionChanged(object s,RoutedPropertyChangedEventArgs<double> e){if(updatingPosition||!TrackPosition.IsEnabled)return; if(!seeking && music.NaturalDuration.HasTimeSpan)music.Position=TimeSpan.FromSeconds(e.NewValue);PositionInfo.Text=FormatPosition(e.NewValue)+" / "+FormatPosition(TrackPosition.Maximum);}
    void PositionDown(object s,System.Windows.Input.MouseButtonEventArgs e){if(!TrackPosition.IsEnabled)return;seeking=true;TrackPosition.CaptureMouse();PositionAt(e.GetPosition(TrackPosition).X);e.Handled=true;}
    void PositionMove(object s,System.Windows.Input.MouseEventArgs e){if(seeking&&TrackPosition.IsMouseCaptured)PositionAt(e.GetPosition(TrackPosition).X);}
    void PositionAt(double x){if(TrackPosition.ActualWidth>0)TrackPosition.Value=Math.Clamp(x/TrackPosition.ActualWidth,0,1)*TrackPosition.Maximum;}
    void PositionUp(object s,System.Windows.Input.MouseButtonEventArgs e){if(!seeking)return;seeking=false;if(music.NaturalDuration.HasTimeSpan)music.Position=TimeSpan.FromSeconds(TrackPosition.Value);TrackPosition.ReleaseMouseCapture();e.Handled=true;}
    void PositionLost(object s,System.Windows.Input.MouseEventArgs e){seeking=false;}
    void VolumeDrag(object s,System.Windows.Input.MouseButtonEventArgs e){if(e.OriginalSource is System.Windows.DependencyObject source){for(var v=source;v is System.Windows.Media.Visual;v=System.Windows.Media.VisualTreeHelper.GetParent(v))if(v is System.Windows.Controls.Primitives.Thumb)return;}e.Handled=true;Volume.CaptureMouse();SetVolumeAt(e.GetPosition(Volume).X);}
    void VolumeMove(object s,System.Windows.Input.MouseEventArgs e){if(Volume.IsMouseCaptured && e.LeftButton==System.Windows.Input.MouseButtonState.Pressed)SetVolumeAt(e.GetPosition(Volume).X);}
    void VolumeRelease(object s,System.Windows.Input.MouseButtonEventArgs e){if(Volume.IsMouseCaptured){Volume.ReleaseMouseCapture();e.Handled=true;}}
    void SetVolumeAt(double x){if(Volume.ActualWidth>0)Volume.Value=Math.Clamp(x/Volume.ActualWidth*100,0,100);}
    System.Threading.CancellationTokenSource? scanCancellation;
    bool scanning;
    static bool SafeMusicRoot(string folder){try{var full=System.IO.Path.TrimEndingDirectorySeparator(System.IO.Path.GetFullPath(folder));var root=System.IO.Path.TrimEndingDirectorySeparator(System.IO.Path.GetPathRoot(full)!);return !string.Equals(full,root,StringComparison.OrdinalIgnoreCase);}catch{return false;}}
    (List<string> Files,List<string> Log,string Summary) ScanMusic(string[] roots,System.Threading.CancellationToken token){
        var files=new HashSet<string>(StringComparer.OrdinalIgnoreCase);var log=new List<string>();var visited=new HashSet<string>(StringComparer.OrdinalIgnoreCase);var queue=new Queue<(string Path,int Depth)>();int entries=0,skipped=0;bool limited=false;
        foreach(var root in roots){if(SafeMusicRoot(root))queue.Enqueue((System.IO.Path.GetFullPath(root),0));else{skipped++;log.Add("Корень исключён: "+root);}}
        var options=new System.IO.EnumerationOptions{IgnoreInaccessible=true,AttributesToSkip=System.IO.FileAttributes.ReparsePoint,RecurseSubdirectories=false};
        while(queue.Count>0){token.ThrowIfCancellationRequested();if(visited.Count>=3000||entries>=100000||files.Count>=10000){limited=true;break;}var (dir,depth)=queue.Dequeue();if(!visited.Add(dir))continue;
            try{if((System.IO.File.GetAttributes(dir)&System.IO.FileAttributes.ReparsePoint)!=0){skipped++;continue;}foreach(var item in System.IO.Directory.EnumerateFileSystemEntries(dir,"*",options)){token.ThrowIfCancellationRequested();if(++entries>100000||files.Count>=10000){limited=true;break;}try{var attr=System.IO.File.GetAttributes(item);if((attr&System.IO.FileAttributes.ReparsePoint)!=0)continue;if((attr&System.IO.FileAttributes.Directory)!=0){if(depth<16)queue.Enqueue((item,depth+1));else limited=true;continue;}if(!AudioFile(item)&&!item.EndsWith(".lnk",StringComparison.OrdinalIgnoreCase))continue;var path=ResolveTrack(item,log);if(path!=null&&AudioFile(path)&&System.IO.File.Exists(path))files.Add(path);}catch(Exception ex) when(ex is not OperationCanceledException){skipped++;if(log.Count<1000)log.Add(item+": "+ex.Message);}}}catch(Exception ex) when(ex is not OperationCanceledException){skipped++;if(log.Count<1000)log.Add(dir+": "+ex.Message);}}
        return (files.OrderBy(x=>x,StringComparer.OrdinalIgnoreCase).ToList(),log,$"Найдено: {files.Count}; папок: {visited.Count}; пропущено: {skipped}"+(limited?". Достигнут предел поиска; список может быть неполным.":"."));
    }
    async void ApplyMusic(bool restore=false){
        scanCancellation?.Cancel();var cts=new System.Threading.CancellationTokenSource();scanCancellation=cts;var token=cts.Token;var resumeTrack=savedTrack;var resumePosition=savedPosition;
        ++metadataGeneration;paused=false;openingTrack=false;pendingPosition=0;PlaybackButton.Content=MusicEnabled.IsChecked==true?"Ⅱ":"▶";CoverArt.Source=null;TrackTitle.Text=TrackArtist.Text=TrackAlbum.Text="";music.Close();musicLog.Clear();RefreshPosition();tracks.Clear();trackIndex=0;TrackInfo.Text="";UpdatePlaylist();scanning=true;
        try{if(BuiltInMusic.IsChecked==true){tracks.Add(System.IO.Path.Combine(AppContext.BaseDirectory,"ambient.wav"));ScanInfo.Text="Встроенная музыка";}else{ScanInfo.Text="Поиск музыки…";var roots=folders.ToArray();var force=forceLibraryRefresh;forceLibraryRefresh=false;var result=await Task.Run(()=>CachedScan(roots,token,force),token);if(token.IsCancellationRequested)return;tracks.AddRange(result.Files);musicLog.AddRange(result.Log);ScanInfo.Text=result.Summary;}
        if(tracks.Count==0){TrackInfo.Text="Нет доступных аудиофайлов — встроенная музыка.";tracks.Add(System.IO.Path.Combine(AppContext.BaseDirectory,"ambient.wav"));}if(restore&&ResumeMusic.IsChecked==true&&resumeTrack!=null){int index=tracks.FindIndex(t=>string.Equals(t,resumeTrack,StringComparison.OrdinalIgnoreCase));if(index>=0){trackIndex=index;pendingPosition=resumePosition;}}UpdatePlaylist();if(MusicEnabled.IsChecked==true)PlayTrack(pendingPosition);
        }catch(OperationCanceledException){}catch(Exception ex){if(!token.IsCancellationRequested){TrackInfo.Text=ex.Message;UpdatePlaylist();}}finally{if(scanCancellation==cts){scanning=false;scanCancellation=null;}cts.Dispose();}
    }
    bool syncingPlaylist;
    void UpdatePlaylist(){syncingPlaylist=true;try{Playlist.ItemsSource=tracks.Select(System.IO.Path.GetFileNameWithoutExtension).ToArray();PlaylistCount.Text=$"Композиций: {tracks.Count}";Playlist.SelectedIndex=MusicEnabled.IsChecked==true&&tracks.Count>0?trackIndex:-1;}finally{syncingPlaylist=false;}}
    void PlaylistSelected(object s,SelectionChangedEventArgs e){if(syncingPlaylist||!preferencesReady||Playlist.SelectedIndex<0||Playlist.SelectedIndex>=tracks.Count)return;trackIndex=Playlist.SelectedIndex;MusicEnabled.IsChecked=true;PlaybackButton.Content="Ⅱ";PlayTrack();SavePreferences();}
    void PlayTrack(double resume=0){paused=false;PlaybackButton.Content="Ⅱ";syncingPlaylist=true;try{Playlist.SelectedIndex=trackIndex;Playlist.ScrollIntoView(Playlist.SelectedItem);}finally{syncingPlaylist=false;}pendingPosition=resume;openingTrack=true;music.Close();RefreshPosition();ReadMetadata(tracks[trackIndex]);music.Open(new Uri(tracks[trackIndex]));music.Volume=Volume.Value/100;music.Play();TrackInfo.Text=$"{trackIndex+1}/{tracks.Count} · {System.IO.Path.GetFileName(tracks[trackIndex])}";}

    void DemoWheel(object s,System.Windows.Input.MouseWheelEventArgs e){if(s==DemoDate){DemoDate.SelectedDate=(DemoDate.SelectedDate??DateTime.Today).AddDays(Math.Sign(e.Delta));}else if(TimeOnly.TryParseExact(DemoTime.Text,"HH:mm",CultureInfo.InvariantCulture,DateTimeStyles.None,out var t)){var date=DemoDate.SelectedDate??DateTime.UtcNow.AddHours(3).Date; var next=date.Date.Add(t.ToTimeSpan()).AddMinutes(Math.Sign(e.Delta)*((System.Windows.Input.Keyboard.Modifiers & System.Windows.Input.ModifierKeys.Shift)!=0?60:10)); DemoDate.SelectedDate=next.Date; DemoTime.Text=next.ToString("HH:mm");}ApplyDemo(s,new RoutedEventArgs());e.Handled=true;}
    async Task RestoreTimer(){try{var output=await SystemCommand.Run("WindowsPowerShell\\v1.0\\powershell.exe","-NoProfile","-NonInteractive","-Command", "$e=Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='User32';Id=1074,1075} -MaxEvents 1 -ErrorAction Stop; if($e.Id -eq 1074 -and $e.TimeCreated -gt (Get-CimInstance Win32_OperatingSystem).LastBootUpTime){$e.Message}");var m=System.Text.RegularExpressions.Regex.Match(output,@"TARGET_TS:(\d+)(?: MODE:([sr]))?");if(m.Success && long.TryParse(m.Groups[1].Value,out long unix)){var t=DateTimeOffset.FromUnixTimeSeconds(unix);if(t>DateTimeOffset.UtcNow){target=t;if(m.Groups[2].Success)Mode.SelectedIndex=m.Groups[2].Value=="r"?1:0;Status.Text="Таймер восстановлен.";}}}catch(Exception ex){Status.Text="Журнал таймера: "+ex.Message;}UpdateClock();}

    static string PreferencesPath => System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"ShutdownTimer2","preferences.json");
    void LoadPreferences(){try{if(System.IO.File.Exists(PreferencesPath)) {using var doc=System.Text.Json.JsonDocument.Parse(System.IO.File.ReadAllText(PreferencesPath));var root=doc.RootElement;if(root.ValueKind==System.Text.Json.JsonValueKind.True||root.ValueKind==System.Text.Json.JsonValueKind.False)MusicEnabled.IsChecked=root.GetBoolean();else {MusicEnabled.IsChecked=root.GetProperty("Music").GetBoolean();Volume.Value=root.GetProperty("Volume").GetDouble();Fps.SelectedIndex=Math.Clamp(root.GetProperty("Fps").GetInt32(),0,2);if(root.TryGetProperty("Zodiac",out var z))ZodiacEnabled.IsChecked=z.GetBoolean();if(root.TryGetProperty("MusicFolders",out var fs)&&fs.ValueKind==System.Text.Json.JsonValueKind.Array){folders.Clear();foreach(var f in fs.EnumerateArray())if(f.GetString() is string path&&!string.IsNullOrWhiteSpace(path))folders.Add(path);}else if(root.TryGetProperty("MusicFolder",out var f)&&f.GetString() is string old&&!string.IsNullOrWhiteSpace(old)){folders.Clear();folders.Add(old);}if(root.TryGetProperty("BuiltInMusic",out var bi))BuiltInMusic.IsChecked=bi.GetBoolean();else if(folders.Count==0){BuiltInMusic.IsChecked=true;folders.Add(DefaultMusicFolder);}if(root.TryGetProperty("ResumeMusic",out var r))ResumeMusic.IsChecked=r.GetBoolean();if(root.TryGetProperty("Track",out var tr))savedTrack=tr.GetString();if(root.TryGetProperty("Position",out var pos))savedPosition=pos.GetDouble();}}using var key=Microsoft.Win32.Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run"); AutoStart.IsChecked=key?.GetValue("ShutdownTimer2")!=null;}catch(Exception ex){Status.Text=ex.Message;}}
    void SavePreferences(){try{System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(PreferencesPath)!);AtomicWrite(PreferencesPath,System.Text.Json.JsonSerializer.Serialize(new {Music=MusicEnabled.IsChecked==true,Volume=Volume.Value,Fps=Fps.SelectedIndex,Zodiac=ZodiacEnabled.IsChecked==true,MusicFolders=folders.ToArray(),MusicFolder=folders.FirstOrDefault()??"",BuiltInMusic=BuiltInMusic.IsChecked==true,ResumeMusic=ResumeMusic.IsChecked==true,Track=ResumeMusic.IsChecked==true&&MusicEnabled.IsChecked==true?(scanning?savedTrack:tracks.Count>0?tracks[trackIndex]:null):null,Position=ResumeMusic.IsChecked==true&&MusicEnabled.IsChecked==true?(scanning?savedPosition:tracks.Count>0?(openingTrack?pendingPosition:music.Position.TotalSeconds):0):0}));}catch(Exception ex){Status.Text=ex.Message;}}
    void AutoStartToggle(object s,RoutedEventArgs e){try{using var key=Microsoft.Win32.Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run");if(AutoStart.IsChecked==true){var exe=Environment.ProcessPath ?? throw new Exception("Не найден путь приложения");if(System.IO.Path.GetFileNameWithoutExtension(exe).Equals("dotnet",StringComparison.OrdinalIgnoreCase))throw new Exception("Автозапуск доступен при запуске EXE.");key.SetValue("ShutdownTimer2", "\""+exe+"\"");}else key.DeleteValue("ShutdownTimer2",false);}catch(Exception ex){AutoStart.IsChecked=false;Status.Text=ex.Message;}}
    public MainWindow()
    {
        InitializeComponent(); folders.Add(DefaultMusicFolder); DemoTime.AddHandler(UIElement.PreviewMouseWheelEvent, new System.Windows.Input.MouseWheelEventHandler(DemoWheel), true); LoadPreferences(); UpdateFolders(); preferencesReady=true; Sky.ZodiacPage=ZodiacEnabled.IsChecked==true; Sky.FramesPerSecond=new[]{15,30,60}[Math.Max(0,Fps.SelectedIndex)]; Sky.SizeChanged += (_,_) => { double h=Math.Max(280,Sky.ActualWidth/2.0); if(Math.Abs(Sky.Height-h)>1)Sky.Height=h; }; ResetDemo(this,new RoutedEventArgs());
        days = new[] {"Пн","Вт","Ср","Чт","Пт","Сб","Вс"}.Select(s => new CheckBox { Content=s, Margin=new Thickness(5) }).ToArray();
        foreach(var d in days) Days.Children.Add(d);
        clock.Tick += async (_,_) => {UpdateClock();RefreshPosition();if(ticks%30==0&&MusicEnabled.IsChecked==true)SavePreferences();if(++ticks%15==0&&!busy&&!refreshing){refreshing=true;try{nextPower=await Task.Run(ScheduleService.NextPower);UpdateClock();}catch(Exception ex){Status.Text=ex.Message;}finally{refreshing=false;}}}; clock.Start();
        music.MediaOpened+=(_,_)=>MediaReady(); music.MediaEnded+=(_,_)=>NextMusic(this,new RoutedEventArgs());music.MediaFailed+=(_,e)=>{openingTrack=false;pendingPosition=0;TrackInfo.Text="Ошибка воспроизведения: "+e.ErrorException.Message;musicLog.Add(TrackInfo.Text);RefreshPosition();}; ApplyMusic(true); InitializeTray(); Closing += (_,e) => {if(!exitRequested){e.Cancel=true;SavePreferences();Hide();return;}closing=true;SavePreferences();}; Closed += (_,_) => {++metadataGeneration;scanCancellation?.Cancel();clock.Stop();music.Close();tray?.Dispose();trayIcon?.Dispose();};
        Loaded += async (_,_) => await Run(async()=>{await LoadAlarms();await RestoreTimer();});
    }
    long Input() { if (!int.TryParse(Hours.Text,out int h)||!int.TryParse(Minutes.Text,out int m)||!int.TryParse(Seconds.Text,out int s)||h<0||m<0||s<0) throw new Exception("Введите неотрицательные целые числа."); return h*3600L+m*60L+s; }
    void SetTime(long n) { Hours.Text=(n/3600).ToString(); Minutes.Text=(n/60%60).ToString(); Seconds.Text=(n%60).ToString(); UpdateClock(); }
    void ZodiacToggle(object s,RoutedEventArgs e){Sky.ZodiacPage=((CheckBox)s).IsChecked==true;Sky.InvalidateVisual();SavePreferences();}
    bool manualEdit;
    void TimeEdited(object s, TextChangedEventArgs e) { }
    void ManualEdit(object s,RoutedEventArgs e){manualEdit=true;UpdateClock();}
    void UpdateClock() {
        if(Background is not System.Windows.Media.SolidColorBrush brush||brush.Color!=Sky.AmbientColor)Background=new System.Windows.Media.SolidColorBrush(Sky.AmbientColor);
        if(target is {} expired && expired<=DateTimeOffset.UtcNow)target=null;
        bool scheduled=nextPower is {} next && next>DateTime.Now;
        bool active=target!=null || (scheduled&&!manualEdit);
        ActiveDisplay.Visibility=active?Visibility.Visible:Visibility.Collapsed;
        Hours.IsEnabled=Minutes.IsEnabled=Seconds.IsEnabled=!active;
        Presets.IsEnabled=StartButton.IsEnabled=Mode.IsEnabled=!active;
        CancelButton.IsEnabled=target!=null;
        ManualButton.Visibility=target==null&&scheduled&&!manualEdit?Visibility.Visible:Visibility.Collapsed;
        TimerInfo.Text=target is {} t?$"Системный таймер · {t.LocalDateTime:dd.MM HH:mm:ss}":active?$"Задача по расписанию · {nextPower:dd.MM HH:mm}":"Ручной таймер";
        if(active){long n=Math.Max(0,(long)Math.Ceiling(target is {} a?(a-DateTimeOffset.UtcNow).TotalSeconds:(nextPower!.Value-DateTime.Now).TotalSeconds));Countdown.Text=$"{n/3600:00}:{n/60%60:00}:{n%60:00}";}
        if(tray!=null)tray.Text=active?"ShutdownTimer · "+Countdown.Text:"ShutdownTimer · нет активного таймера";
    }
    void AddTime(object s,RoutedEventArgs e) { try { SetTime(Input()+long.Parse((string)((Button)s).Tag)); } catch(Exception ex){Status.Text=ex.Message;} }
    void Reset(object s,RoutedEventArgs e)=>SetTime(0);
    async Task Run(Func<Task> action) { if(busy)return; busy=true; Tabs.IsEnabled=false; try{await action();}catch(Exception ex){Status.Text=ex.Message;}finally{Tabs.IsEnabled=true;busy=false;} }
    async void Start(object s,RoutedEventArgs e)=>await Run(async()=>{long n=Input(); if(n<1||n>315360000)throw new Exception("Допустимое время: 1–315360000 секунд."); var planned=DateTimeOffset.UtcNow.AddSeconds(n);var mode=Mode.SelectedIndex==0?"s":"r";await SystemCommand.Run("shutdown.exe","/"+mode,"/t",n.ToString(CultureInfo.InvariantCulture),"/c",$"SmartShutdownTimer TARGET_TS:{planned.ToUnixTimeSeconds()} MODE:{mode}"); target=planned;manualEdit=false; Status.Text="Системный таймер запущен.";UpdateClock();});
    async void Cancel(object s,RoutedEventArgs e)=>await Run(async()=>{await SystemCommand.Run("shutdown.exe","/a");target=null;SetTime(0);Status.Text="Системный таймер отменён. Расписание не изменено.";UpdateClock();});
    async Task LoadAlarms(){Alarms.ItemsSource=await Task.Run(ScheduleService.List);nextPower=await Task.Run(ScheduleService.NextPower);UpdateClock();}
    async void Refresh(object s,RoutedEventArgs e)=>await Run(LoadAlarms);
    void NewAlarm(object s,RoutedEventArgs e){editing=null;EditorTitle.Text="Новая задача";AlarmTime.Text="23:30";AlarmAction.SelectedIndex=0;foreach(var d in days)d.IsChecked=false;Editor.Visibility=Visibility.Visible;}
    void EditAlarm(object s,RoutedEventArgs e){if(Alarms.SelectedItem is not Alarm a){Status.Text="Выберите задачу.";return;}editing=a;EditorTitle.Text="Редактирование задачи";AlarmTime.Text=a.Time;AlarmAction.SelectedIndex=a.Action;for(int i=0;i<7;i++)days[i].IsChecked=(a.Mask&(1<<i))!=0;Editor.Visibility=Visibility.Visible;}
    void CloseEditor(object s,RoutedEventArgs e){editing=null;Editor.Visibility=Visibility.Collapsed;}
    async void SaveAlarm(object s,RoutedEventArgs e)=>await Run(async()=>{if(!TimeOnly.TryParseExact(AlarmTime.Text,"HH:mm",CultureInfo.InvariantCulture,DateTimeStyles.None,out var time))throw new Exception("Время должно быть в формате ЧЧ:ММ.");var old=editing;int mask=0;for(int i=0;i<7;i++)if(days[i].IsChecked==true)mask|=1<<i;var a=new Alarm(old?.Id??Guid.NewGuid().ToString("N"),time.ToString("HH:mm"),AlarmAction.SelectedIndex,mask,old?.Enabled??true);await Task.Run(()=>ScheduleService.Save(a));CloseEditor(s,e);await LoadAlarms();});
    async void ToggleAlarm(object s,RoutedEventArgs e)=>await Run(async()=>{if(Alarms.SelectedItem is Alarm a){await Task.Run(()=>ScheduleService.Enable(a.Id,!a.Enabled));await LoadAlarms();}});
    async void DeleteAlarm(object s,RoutedEventArgs e)=>await Run(async()=>{if(Alarms.SelectedItem is Alarm a&&MessageBox.Show("Удалить задачу?","Расписание",MessageBoxButton.YesNo)==MessageBoxResult.Yes){await Task.Run(()=>ScheduleService.Delete(a.Id));await LoadAlarms();}});
    async void Diagnostics(object s,RoutedEventArgs e)=>await Run(async()=>{DiagnosticText.Text="";foreach(var args in new[]{new[]{"/a"},new[]{"/waketimers"},new[]{"/query","SCHEME_CURRENT","SUB_SLEEP","RTCWAKE"},new[]{"/lastwake"}}){try{DiagnosticText.Text+=await SystemCommand.Run("powercfg.exe",args)+"\n";}catch(Exception ex){DiagnosticText.Text+=ex.Message+"\n";}}});
}
