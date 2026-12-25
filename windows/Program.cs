using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Windows.Forms;
using CefSharp;
using CefSharp.WinForms;

namespace Kaskader;

internal static class Program
{
    [STAThread]
    static void Main()
    {
        Application.SetHighDpiMode(HighDpiMode.SystemAware);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        string profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Kaskader", "Profile");
        Directory.CreateDirectory(profile);
        var settings = new CefSettings { CachePath = Path.Combine(profile, "Chromium") };
        if (!Cef.Initialize(settings, performDependencyCheck: true, browserProcessHandler: null))
        { MessageBox.Show("Motorul CEF nu a pornit. Verifică logul CEF și fișierele din folder.", "Kaskader"); return; }
        using (var window = new BrowserWindow(profile)) Application.Run(window);
        Cef.Shutdown();
    }
}
public sealed record Entry(string Title, string Url);
public sealed class Profile
{
    public List<Entry> Bookmarks { get; set; } = new();
    public List<Entry> History { get; set; } = new();
    public string Note { get; set; } = "";
    public string Engine { get; set; } = "Google";
    public int Theme { get; set; } = 0;
    public string LastClosed { get; set; } = "";
}
internal sealed partial class BrowserWindow : Form
{
    private readonly Color bg = Color.FromArgb(11,18,32), panel = Color.FromArgb(35,55,71), ink = Color.FromArgb(240,248,250), accent = Color.FromArgb(118,225,199);
    private readonly string[] themes = { "Ocean", "Amurg", "Pădure", "Gheață", "Cobalt", "Nisip", "Grafit" };
    private readonly Color[] themeColors = { Color.FromArgb(21,60,70),Color.FromArgb(86,53,83),Color.FromArgb(29,75,53),Color.FromArgb(54,96,128),Color.FromArgb(37,61,137),Color.FromArgb(119,82,56),Color.FromArgb(70,81,97) };
    private readonly string profileFile;
    private readonly Profile data;
    private readonly TabControl tabs = new() { Dock = DockStyle.Fill };
    private readonly TextBox address = new() { Dock = DockStyle.Fill, Font = new Font("Segoe UI",12) };
    private readonly TableLayoutPanel layout = new() { Dock = DockStyle.Fill, ColumnCount=1, RowCount=2 };
    private readonly ContextMenuStrip menu = new();
    private readonly System.Windows.Forms.Timer clock = new() { Interval=1000 };
    private readonly Label statusClock = new() { AutoSize=true };
    private DateTime? focusUntil;
    private bool compact, fullscreen;
    private sealed class Page { public ChromiumWebBrowser? Browser; public bool Home = true; public string Url = "", Title = "Filă nouă"; public Panel? Start; }
    private Page Current => (Page)tabs.SelectedTab!.Tag!;
    public BrowserWindow(string profile)
    {
        profileFile=Path.Combine(profile,"settings.json");
        try { data=JsonSerializer.Deserialize<Profile>(File.ReadAllText(profileFile)) ?? new Profile(); } catch { data=new Profile(); }
        data.Theme=Math.Clamp(data.Theme,0,themes.Length-1);
        Text="Kaskader Browser 2.1"; MinimumSize=new Size(760,520); Size=new Size(1200,800); StartPosition=FormStartPosition.CenterScreen; BackColor=bg; ForeColor=ink;
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,58));layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));Controls.Add(layout);
        var bar=new TableLayoutPanel { Dock=DockStyle.Fill, ColumnCount=9, RowCount=1, Padding=new Padding(6),BackColor=bg };
        foreach(int w in new[]{48,48,48,48,48}) bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,w));
        bar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));for(int i=0;i<3;i++)bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,52));
        bar.Controls.Add(Button("K",()=>Home()),0,0);bar.Controls.Add(Button("‹",()=>Back()),1,0);bar.Controls.Add(Button("›",()=>{if(Current.Browser?.CanGoForward==true)Current.Browser.Forward();}),2,0);bar.Controls.Add(Button("↻",()=>{if(Current.Home)RefreshHome();else Current.Browser?.Reload();}),3,0);bar.Controls.Add(Button("+",()=>NewTab()),4,0);
        address.Margin=new Padding(5,6,5,4);address.BackColor=panel;address.ForeColor=ink;address.BorderStyle=BorderStyle.FixedSingle;address.PlaceholderText="Caută sau introdu adresa";address.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;Submit(address.Text);}};bar.Controls.Add(address,5,0);
        bar.Controls.Add(Button("↵",()=>Submit(address.Text)),6,0);bar.Controls.Add(Button("★",()=>Bookmark()),7,0);var m=Button("⋮",()=>menu.Show(Cursor.Position));bar.Controls.Add(m,8,0);layout.Controls.Add(bar,0,0);layout.Controls.Add(tabs,0,1);
        tabs.SelectedIndexChanged+=(s,e)=>{if(tabs.SelectedTab!=null){address.Text=Current.Home?"":Current.Url;}};
        tabs.MouseDown+=(s,e)=>{if(e.Button==MouseButtons.Middle)for(int i=0;i<tabs.TabCount;i++)if(tabs.GetTabRect(i).Contains(e.Location)){ClosePage(tabs.TabPages[i]);break;}};
        AddMenu("Aplicații Kaskader", Launcher);
        AddMenu("Kaskader ID · Marcaje", () => Open(IdOrigin + "/apps/browser/"));
        AddMenu("Sincronizează marcajele", SyncBookmarks);
        AddMenu("Filă nouă",()=>NewTab());AddMenu("Închide fila",()=>ClosePage(tabs.SelectedTab!));AddMenu("Redeschide ultima filă",()=>Reopen());AddMenu("Marcaje",()=>Entries(data.Bookmarks,"Marcaje"));AddMenu("Istoric",()=>Entries(data.History,"Istoric"));AddMenu("Descărcări",()=>ShowDownloads());AddMenu("Personalizare",()=>Settings());AddMenu("Instrumente",()=>Widgets());AddMenu("Mod compact",()=>Compact());AddMenu("Despre",()=>MessageBox.Show("Kaskader 2.1\nBrowser experimental bazat pe CEF / CefSharp.","Kaskader"));
        clock.Tick+=(s,e)=>{if(!statusClock.IsDisposed)statusClock.Text=DateTime.Now.ToString("HH:mm:ss");};clock.Start();NewTab();
    }
    private Button Button(string label,Action act){var b=new Button{Text=label,Dock=DockStyle.Fill,Margin=new Padding(3),FlatStyle=FlatStyle.Flat,BackColor=panel,ForeColor=ink,Font=new Font("Segoe UI",15),Cursor=Cursors.Hand};b.FlatAppearance.BorderSize=0;b.Click+=(s,e)=>act();return b;}
    private void AddMenu(string title,Action act){menu.Items.Add(title,null,(s,e)=>act());}
    private void Post(Action a){if(!IsDisposed&&IsHandleCreated)try{BeginInvoke(a);}catch(InvalidOperationException){}}
    private void Persist(){try{File.WriteAllText(profileFile,JsonSerializer.Serialize(data));}catch(IOException){}}
    private static bool Https(string u)=>Uri.TryCreate(u,UriKind.Absolute,out var a)&&a.Scheme=="https"&&!string.IsNullOrEmpty(a.Host);
    private void Remember(List<Entry> list,Entry e){if(!Https(e.Url))return;list.RemoveAll(x=>x.Url==e.Url);list.Insert(0,e);if(list.Count>100)list.RemoveRange(100,list.Count-100);Persist();}
    private void NewTab(){if(tabs.TabCount>=20){MessageBox.Show("Maximum 20 de file.");return;}var page=new TabPage("Filă nouă"){Tag=new Page(),BackColor=bg};tabs.TabPages.Add(page);tabs.SelectedTab=page;Home();}
    private void Home(){if(tabs.SelectedTab==null)return;var t=Current;t.Home=true;RefreshHome();address.Clear();}
    private void RefreshHome(){var page=tabs.SelectedTab!;var t=Current;if(t.Browser!=null)t.Browser.Visible=false;if(t.Start!=null){page.Controls.Remove(t.Start);t.Start.Dispose();}t.Start=StartPage();page.Controls.Add(t.Start);t.Start.BringToFront();}
    private Panel StartPage(){
        var p=new Panel{Dock=DockStyle.Fill,BackColor=bg};p.Paint+=(s,e)=>{if(p.ClientSize.Width>0&&p.ClientSize.Height>0){using var brush=new LinearGradientBrush(p.ClientRectangle,bg,themeColors[data.Theme],35);e.Graphics.FillRectangle(brush,p.ClientRectangle);}};p.Resize+=(s,e)=>p.Invalidate();
        var center=new TableLayoutPanel{Dock=DockStyle.Fill,BackColor=Color.Transparent,ColumnCount=3,RowCount=7,Padding=new Padding(20)};center.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,18));center.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,64));center.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,18));
        center.RowStyles.Add(new RowStyle(SizeType.Percent,26));center.RowStyles.Add(new RowStyle(SizeType.Absolute,88));center.RowStyles.Add(new RowStyle(SizeType.Absolute,52));center.RowStyles.Add(new RowStyle(SizeType.Absolute,82));center.RowStyles.Add(new RowStyle(SizeType.Absolute,54));center.RowStyles.Add(new RowStyle(SizeType.Absolute,54));center.RowStyles.Add(new RowStyle(SizeType.Percent,74));
        var logo=new Label{Text="KASKADER",Font=new Font("Segoe UI",38,FontStyle.Bold),ForeColor=accent,TextAlign=ContentAlignment.MiddleCenter,Dock=DockStyle.Fill,BackColor=Color.Transparent};center.Controls.Add(logo,1,1);
        var query=new TextBox{Dock=DockStyle.Fill,Font=new Font("Segoe UI",18),PlaceholderText="Caută pe internet",BackColor=panel,ForeColor=ink,BorderStyle=BorderStyle.FixedSingle,Margin=new Padding(18,4,18,4)};query.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;Submit(query.Text);}};center.Controls.Add(query,1,2);
        var links=new FlowLayoutPanel{Dock=DockStyle.Fill,BackColor=Color.Transparent,AutoScroll=true,Padding=new Padding(10)};var items=data.Bookmarks.Count==0?new List<Entry>{new("Google","https://www.google.com"),new("YouTube","https://www.youtube.com"),new("GitHub","https://github.com")}:data.Bookmarks.Take(6).ToList();foreach(var e in items){var b=Button(e.Title,()=>Open(e.Url));b.Dock=DockStyle.None;b.Size=new Size(114,50);b.Font=new Font("Segoe UI",11);links.Controls.Add(b);}center.Controls.Add(links,1,3);
        var tools=new FlowLayoutPanel{AutoScroll=true,WrapContents=false,Dock=DockStyle.Fill,BackColor=Color.Transparent,Padding=new Padding(10)};foreach(var x in new (string,Action)[]{("Aplicații",Launcher),("Personalizează",Settings),("Notiță",Note),("Calendar",Calendar),("Concentrare",FocusTimer)}){var b=Button(x.Item1,x.Item2);b.Dock=DockStyle.None;b.Size=new Size(100,34);b.Font=new Font("Segoe UI",10);tools.Controls.Add(b);}center.Controls.Add(tools,1,4);
        var localClock=new Label{Text=DateTime.Now.ToString("HH:mm:ss"),Font=new Font("Segoe UI",27),ForeColor=ink,Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleCenter,BackColor=Color.Transparent};var tick=new System.Windows.Forms.Timer{Interval=1000};tick.Tick+=(s,e)=>localClock.Text=DateTime.Now.ToString("HH:mm:ss");tick.Start();p.Disposed+=(s,e)=>tick.Dispose();center.Controls.Add(localClock,1,5);p.Controls.Add(center);return p;
    }
    private void Submit(string x){x=x.Trim();if(x.Length==0)return;string u;if(x.Contains("://"))u=x;else if(!x.Contains(' ')&&x.Contains('.'))u="https://"+x;else u=(data.Engine=="DuckDuckGo"?"https://duckduckgo.com/?q=":data.Engine=="Bing"?"https://www.bing.com/search?q=":"https://www.google.com/search?q=")+Uri.EscapeDataString(x);if(Https(u))Open(u);else MessageBox.Show("Introdu o adresă HTTPS validă.");}
    private void Open(string url){if(!Https(url))return;var page=tabs.SelectedTab!;var t=Current;t.Home=false;t.Url=url;t.Title=url;address.Text=url;if(t.Start!=null)t.Start.Visible=false;
        if(t.Browser==null){var b=new ChromiumWebBrowser(url){Dock=DockStyle.Fill};t.Browser=b;b.AddressChanged+=(s,e)=>Post(()=>{if(page.IsDisposed)return;t.Url=e.Address;if(tabs.SelectedTab==page&&!t.Home)address.Text=e.Address;});b.TitleChanged+=(s,e)=>Post(()=>{if(page.IsDisposed)return;t.Title=e.Title;page.Text=e.Title.Length>26?e.Title[..26]+"…":e.Title;if(!t.Home)Remember(data.History,new Entry(t.Title,t.Url));});page.Controls.Add(b);b.BringToFront();}else{t.Browser.Visible=true;t.Browser.BringToFront();t.Browser.LoadUrl(url);}
    }
    private void Back(){if(!Current.Home&&Current.Browser?.CanGoBack==true)Current.Browser.Back();else Home();}
    private void ClosePage(TabPage page){var t=(Page)page.Tag!;if(!t.Home&&Https(t.Url)){data.LastClosed=t.Url;Persist();}tabs.TabPages.Remove(page);page.Dispose();if(tabs.TabCount==0)NewTab();}
    private void Reopen(){if(!Https(data.LastClosed)||tabs.TabCount>=20)return;string u=data.LastClosed;data.LastClosed="";Persist();NewTab();Open(u);}
    private void Bookmark(){if(Current.Home||!Https(Current.Url))return;Remember(data.Bookmarks,new Entry(Current.Title,Current.Url));MessageBox.Show("Marcaj salvat.","Kaskader");}
    private void Entries(List<Entry> items,string caption){using var f=new Form{Text=caption,Size=new Size(700,440),StartPosition=FormStartPosition.CenterParent,BackColor=bg,ForeColor=ink};var list=new ListBox{Dock=DockStyle.Fill,BackColor=panel,ForeColor=ink,Font=new Font("Segoe UI",12)};foreach(var e in items)list.Items.Add(e.Title+"  —  "+e.Url);list.DoubleClick+=(s,e)=>{if(list.SelectedIndex>=0){string u=items[list.SelectedIndex].Url;f.Close();Open(u);}};var b=Button("Elimină selecția",()=>{if(list.SelectedIndex>=0){int i=list.SelectedIndex;items.RemoveAt(i);list.Items.RemoveAt(i);Persist();}});b.Dock=DockStyle.Bottom;b.Height=44;f.Controls.Add(list);f.Controls.Add(b);f.ShowDialog(this);}
    private void Settings(){using var f=new Form{Text="Personalizare Kaskader",Size=new Size(430,320),StartPosition=FormStartPosition.CenterParent,BackColor=bg,ForeColor=ink};var c=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.TopDown,Padding=new Padding(20),WrapContents=false};var theme=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=350};theme.Items.AddRange(themes);theme.SelectedIndex=data.Theme;var eng=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=350};eng.Items.AddRange(new[]{"Google","DuckDuckGo","Bing"});eng.SelectedItem=data.Engine;c.Controls.Add(new Label{Text="Temă de fundal",AutoSize=true});c.Controls.Add(theme);c.Controls.Add(new Label{Text="Motor de căutare",AutoSize=true});c.Controls.Add(eng);var apply=Button("Salvează",()=>{data.Theme=theme.SelectedIndex;data.Engine=eng.SelectedItem?.ToString()??"Google";Persist();f.Close();if(Current.Home)RefreshHome();});apply.Dock=DockStyle.None;apply.Size=new Size(350,42);c.Controls.Add(apply);var clear=Button("Șterge istoricul",()=>{if(MessageBox.Show("Ștergi istoricul local?","Confirmare",MessageBoxButtons.YesNo)==DialogResult.Yes){data.History.Clear();Persist();}});clear.Dock=DockStyle.None;clear.Size=new Size(350,42);c.Controls.Add(clear);f.Controls.Add(c);f.ShowDialog(this);}
    private void Widgets(){using var f=new Form{Text="Instrumente Kaskader",Size=new Size(340,240),StartPosition=FormStartPosition.CenterParent};var l=new TableLayoutPanel{Dock=DockStyle.Fill,RowCount=3,ColumnCount=1};foreach(var x in new (string,Action)[]{("Notiță",Note),("Calendar",Calendar),("Concentrare",FocusTimer)}){l.RowStyles.Add(new RowStyle(SizeType.Percent,33.33f));l.Controls.Add(Button(x.Item1,x.Item2));}f.Controls.Add(l);f.ShowDialog(this);}
    private void Note(){using var f=new Form{Text="Notiță personală",Size=new Size(500,360),StartPosition=FormStartPosition.CenterParent};var box=new TextBox{Dock=DockStyle.Fill,Multiline=true,Text=data.Note,Font=new Font("Segoe UI",12)};var save=Button("Salvează",()=>{data.Note=box.Text;Persist();f.Close();});save.Dock=DockStyle.Bottom;save.Height=44;f.Controls.Add(box);f.Controls.Add(save);f.ShowDialog(this);}
    private void Calendar(){using var f=new Form{Text="Calendar",Size=new Size(270,235),StartPosition=FormStartPosition.CenterParent};f.Controls.Add(new MonthCalendar{Dock=DockStyle.Fill});f.ShowDialog(this);}
    private void FocusTimer(){using var f=new Form{Text="Concentrare",Size=new Size(360,220),StartPosition=FormStartPosition.CenterParent,BackColor=bg};var label=new Label{Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleCenter,Font=new Font("Segoe UI",36),ForeColor=ink};using var timer=new System.Windows.Forms.Timer{Interval=1000};void Update(){var left=focusUntil.HasValue?focusUntil.Value-DateTime.Now:TimeSpan.FromMinutes(25);label.Text=left.TotalSeconds<=0?"Finalizat":left.ToString(@"mm\:ss");}timer.Tick+=(s,e)=>Update();Update();timer.Start();var start=Button("Pornește 25 min",()=>{focusUntil=DateTime.Now.AddMinutes(25);Update();});start.Dock=DockStyle.Bottom;start.Height=45;f.Controls.Add(label);f.Controls.Add(start);f.ShowDialog(this);}
    private void ShowDownloads(){string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),"Downloads");if(Directory.Exists(folder))System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(folder){UseShellExecute=true});}
    private void Compact(){compact=!compact;layout.RowStyles[0].Height=compact?44:58;}
    protected override bool ProcessCmdKey(ref Message m,Keys key){if(key==(Keys.Control|Keys.T)){NewTab();return true;}if(key==(Keys.Control|Keys.W)){ClosePage(tabs.SelectedTab!);return true;}if(key==(Keys.Control|Keys.Shift|Keys.T)){Reopen();return true;}if(key==(Keys.Control|Keys.Shift|Keys.G)){Compact();return true;}if(key==(Keys.Control|Keys.L)){address.Focus();address.SelectAll();return true;}if(key==Keys.F11){fullscreen=!fullscreen;FormBorderStyle=fullscreen?FormBorderStyle.None:FormBorderStyle.Sizable;WindowState=fullscreen?FormWindowState.Maximized:FormWindowState.Normal;return true;}return base.ProcessCmdKey(ref m,key);}
    protected override void OnFormClosed(FormClosedEventArgs e){clock.Stop();clock.Dispose();Persist();base.OnFormClosed(e);}
}
