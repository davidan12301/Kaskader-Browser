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
    static void Main(string[] args)
    {
        Application.SetHighDpiMode(HighDpiMode.SystemAware);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        if (args.Length == 1 && args[0] == "--render-demo") {
            RenderGallery();
            return;
        }
        string profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Kaskader", "Profile");
        Directory.CreateDirectory(profile);
        var settings = new CefSettings { RootCachePath = profile, CachePath = Path.Combine(profile, "Chromium") };
        if (!Cef.Initialize(settings, performDependencyCheck: true, browserProcessHandler: null))
        { MessageBox.Show("CEF did not start. Check the log and the installation files.", "Kaskader"); return; }
        using (var window = new BrowserWindow(profile)) Application.Run(window);
        Cef.Shutdown();
    }
    // A clean demo profile is used for the gallery. No user profile or web page is opened.
    static void RenderGallery() {
        string output=Path.Combine(AppContext.BaseDirectory,"Gallery");
        Directory.CreateDirectory(output);
        using var host=new Form { ClientSize=new Size(1320,740),ShowInTaskbar=false };
        host.CreateControl();
        for (int index=0;index<Launchpad.Names.Length;index++) foreach(bool game in new[]{false,true}) {
            var profile=new Profile{Theme=index,GameTheme=index,Gaming=game};
            using var page=new Launchpad(profile, _=>{}, _=>{}) {Size=host.ClientSize};
            host.Controls.Add(page);
            page.CreateControl(); page.PerformLayout();
            using var image=new Bitmap(page.Width,page.Height);
            page.DrawToBitmap(image,page.ClientRectangle);
            string name=(game?"gaming-":"standard-")+index+".png";
            image.Save(Path.Combine(output,name),System.Drawing.Imaging.ImageFormat.Png);
            host.Controls.Remove(page);
        }
    }
}
public sealed record Entry(string Title, string Url);
public sealed class Profile
{
    public List<Entry> Bookmarks { get; set; } = new();
    public List<Entry> History { get; set; } = new();
    public string Note { get; set; } = "";
    public string Engine { get; set; } = "Google";
    public bool Gaming { get; set; }
    public int GameTheme { get; set; } = 4;
    public int Theme { get; set; } = 0;
    public string LastClosed { get; set; } = "";
}
internal sealed class BrowserWindow : Form
{
    private readonly Color bg = Color.FromArgb(16,27,41), panel = Color.FromArgb(35,55,71), ink = Color.FromArgb(240,248,250), accent = Color.FromArgb(114,223,211);
    private readonly string[] themes=Launchpad.Names;
    private readonly TableLayoutPanel bar=new() { Dock=DockStyle.Fill, ColumnCount=10, RowCount=1, Padding=new Padding(6) };
    private Button gamingButton=null!;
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
    private sealed class Page { public ChromiumWebBrowser? Browser; public bool Home = true; public string Url = "", Title = "New tab"; public Panel? Start; }
    private Page Current => (Page)tabs.SelectedTab!.Tag!;
    public BrowserWindow(string profile)
    {
        profileFile=Path.Combine(profile,"settings.json");
        try { data=JsonSerializer.Deserialize<Profile>(File.ReadAllText(profileFile)) ?? new Profile(); } catch { data=new Profile(); }
        data.Theme=Math.Clamp(data.Theme,0,themes.Length-1);
        Text="Kaskader Browser 2.2"; MinimumSize=new Size(820,570); Size=new Size(1200,800); StartPosition=FormStartPosition.CenterScreen; BackColor=bg; ForeColor=ink;
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,58));layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));Controls.Add(layout);
        bar.BackColor=bg;
        Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        data.GameTheme=Math.Clamp(data.GameTheme,0,themes.Length-1);
        tabs.Font=new Font("Segoe UI",10);
        tabs.DrawMode=TabDrawMode.OwnerDrawFixed;
        tabs.SizeMode=TabSizeMode.Fixed;
        tabs.ItemSize=new Size(164,30);
        tabs.DrawItem+=(s,e)=>{
            if(e.Index<0||e.Index>=tabs.TabCount)return;
            bool selected=e.Index==tabs.SelectedIndex;
            var color=Launchpad.Hue(data.Gaming?data.GameTheme:data.Theme);
            using var brush=new SolidBrush(selected?panel:bg);
            e.Graphics.FillRectangle(brush,e.Bounds);
            if(data.Gaming||selected){
                using var pen=new Pen(selected?color:Color.FromArgb(100,color),2);
                e.Graphics.DrawLine(pen,e.Bounds.Left,e.Bounds.Bottom-2,e.Bounds.Right,e.Bounds.Bottom-2);
            }
            var rc=e.Bounds;rc.Inflate(-6,0);
            TextRenderer.DrawText(e.Graphics,tabs.TabPages[e.Index].Text,tabs.Font,rc,selected?ink:Color.LightGray,TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix);
        };
        tabs.MouseDoubleClick+=(s,e)=>{if(e.Button==MouseButtons.Left)for(int i=0;i<tabs.TabCount;i++)if(tabs.GetTabRect(i).Contains(e.Location)){ClosePage(tabs.TabPages[i]);break;}};

        foreach(int w in new[]{48,48,48,48,48}) bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,w));
        bar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,100));for(int i=0;i<3;i++)bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,52));
        bar.Controls.Add(Button("K",()=>Home()),0,0);bar.Controls.Add(Button("‹",()=>Back()),1,0);bar.Controls.Add(Button("›",()=>{if(Current.Browser?.CanGoForward==true)Current.Browser.Forward();}),2,0);bar.Controls.Add(Button("↻",()=>{if(Current.Home)RefreshHome();else Current.Browser?.Reload();}),3,0);bar.Controls.Add(Button("+",()=>NewTab()),4,0);
        address.Margin=new Padding(5,6,5,4);address.BackColor=panel;address.ForeColor=ink;address.BorderStyle=BorderStyle.FixedSingle;address.PlaceholderText="Search or enter an address";address.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;Submit(address.Text);}};bar.Controls.Add(address,5,0);
        gamingButton=Button("Gaming",ToggleGaming);gamingButton.Font=new Font("Segoe UI",10,FontStyle.Bold);
        bar.Controls.Add(gamingButton,6,0);
        bar.Controls.Add(Button("↵",()=>Submit(address.Text)),7,0);bar.Controls.Add(Button("★",()=>Bookmark()),8,0);var m=Button("⋮",()=>menu.Show(Cursor.Position));bar.Controls.Add(m,9,0);layout.Controls.Add(bar,0,0);layout.Controls.Add(tabs,0,1);
        tabs.SelectedIndexChanged+=(s,e)=>{if(tabs.SelectedTab?.Tag is Page){address.Text=Current.Home?"":Current.Url;if(Current.Home && Current.Start is Launchpad lp){lp.Invalidate();}}};
        tabs.MouseDown+=(s,e)=>{if(e.Button==MouseButtons.Middle)for(int i=0;i<tabs.TabCount;i++)if(tabs.GetTabRect(i).Contains(e.Location)){ClosePage(tabs.TabPages[i]);break;}};
        AddMenu("New tab",()=>NewTab());AddMenu("Close tab",()=>ClosePage(tabs.SelectedTab!));AddMenu("Reopen last tab",()=>Reopen());AddMenu("Bookmarks",()=>Entries(data.Bookmarks,"Bookmarks"));AddMenu("History",()=>Entries(data.History,"History"));AddMenu("Downloads",()=>ShowDownloads());AddMenu("Customize",()=>Settings());AddMenu("Tools",()=>Widgets());AddMenu("Gaming   Ctrl+Shift+G",ToggleGaming);AddMenu("Compact toolbar   Ctrl+Shift+M",Compact);AddMenu("About",()=>MessageBox.Show("Kaskader 2.2\nExperimental browser based on CEF and CefSharp.","Kaskader"));
        clock.Tick+=(s,e)=>{if(!statusClock.IsDisposed)statusClock.Text=DateTime.Now.ToString("HH:mm:ss");};clock.Start();ApplyColors();NewTab();
    }
    private Button Button(string label,Action act){var b=new Button{Text=label,Dock=DockStyle.Fill,Margin=new Padding(3),FlatStyle=FlatStyle.Flat,BackColor=panel,ForeColor=ink,Font=new Font("Segoe UI",15),Cursor=Cursors.Hand};b.FlatAppearance.BorderSize=0;b.Click+=(s,e)=>act();return b;}
    private void AddMenu(string title,Action act){menu.Items.Add(title,null,(s,e)=>act());}
    private void Post(Action a){if(!IsDisposed&&IsHandleCreated)try{BeginInvoke(a);}catch(InvalidOperationException){}}
    private void Persist(){try{File.WriteAllText(profileFile,JsonSerializer.Serialize(data));}catch(IOException){}}
    private static bool Https(string u)=>Uri.TryCreate(u,UriKind.Absolute,out var a)&&a.Scheme=="https"&&!string.IsNullOrEmpty(a.Host);
    private void Remember(List<Entry> list,Entry e){if(!Https(e.Url))return;list.RemoveAll(x=>x.Url==e.Url);list.Insert(0,e);if(list.Count>100)list.RemoveRange(100,list.Count-100);Persist();}
    private void NewTab(){if(tabs.TabCount>=20){MessageBox.Show("You can open up to 20 tabs.");return;}var page=new TabPage("New tab"){Tag=new Page(),BackColor=bg};tabs.TabPages.Add(page);tabs.SelectedTab=page;Home();}
    private void Home(){if(tabs.SelectedTab==null)return;var t=Current;t.Home=true;RefreshHome();address.Clear();}
    private void RefreshHome(){var page=tabs.SelectedTab!;var t=Current;page.Text="New tab";if(t.Browser!=null)t.Browser.Visible=false;if(t.Start!=null){page.Controls.Remove(t.Start);t.Start.Dispose();}t.Start=StartPage();page.Controls.Add(t.Start);t.Start.BringToFront();}
    private void ApplyColors(){
        var hue=Launchpad.Hue(data.Gaming?data.GameTheme:data.Theme);
        bar.BackColor=data.Gaming?Color.FromArgb(5,10,20):bg;
        foreach(Control child in bar.Controls)if(child is Button button){
            button.ForeColor=data.Gaming?hue:ink;
            button.BackColor=data.Gaming?Color.FromArgb(12,20,35):panel;
            button.FlatAppearance.BorderColor=hue;
            button.FlatAppearance.BorderSize=data.Gaming?1:0;
        }
        gamingButton.Text=data.Gaming?"Gaming on":"Gaming";
        gamingButton.BackColor=data.Gaming?hue:panel;
        gamingButton.ForeColor=data.Gaming?bg:ink;
        address.BackColor=data.Gaming?Color.FromArgb(13,22,37):panel;
        tabs.Invalidate();
    }
    private void ToggleGaming(){
        data.Gaming=!data.Gaming;
        ApplyColors();Persist();
        if(Current.Home)RefreshHome();
    }
    private Panel StartPage(){
        return new Launchpad(data,Submit,task=>{
            switch(task){
                case "gaming":ToggleGaming();break;
                case "marks":Entries(data.Bookmarks,"Bookmarks");break;
                case "history":Entries(data.History,"History");break;
                case "downloads":ShowDownloads();break;
                case "settings":Settings();break;
                case "widgets":Widgets();break;
                case "notes":Note();break;
                case "calendar":Calendar();break;
                case "focus":FocusTimer();break;
            }
        }) {Dock=DockStyle.Fill};
    }
    private void Submit(string x){x=x.Trim();if(x.Length==0)return;string u;if(x.Contains("://"))u=x;else if(!x.Contains(' ')&&x.Contains('.'))u="https://"+x;else u=(data.Engine=="DuckDuckGo"?"https://duckduckgo.com/?q=":data.Engine=="Bing"?"https://www.bing.com/search?q=":"https://www.google.com/search?q=")+Uri.EscapeDataString(x);if(Https(u))Open(u);else MessageBox.Show("Enter a valid HTTPS address.");}
    private void Open(string url){if(!Https(url))return;var page=tabs.SelectedTab!;var t=Current;t.Home=false;t.Url=url;t.Title=url;address.Text=url;if(t.Start!=null)t.Start.Visible=false;
        if(t.Browser==null){var b=new ChromiumWebBrowser(url){Dock=DockStyle.Fill};t.Browser=b;b.AddressChanged+=(s,e)=>Post(()=>{if(page.IsDisposed)return;t.Url=e.Address;if(tabs.SelectedTab==page&&!t.Home)address.Text=e.Address;});b.TitleChanged+=(s,e)=>Post(()=>{if(page.IsDisposed)return;t.Title=e.Title;if(t.Home)return;page.Text=e.Title.Length>26?e.Title[..26]+"…":e.Title;if(!t.Home)Remember(data.History,new Entry(t.Title,t.Url));});page.Controls.Add(b);b.BringToFront();}else{t.Browser.Visible=true;t.Browser.BringToFront();t.Browser.LoadUrl(url);}
    }
    private void Back(){if(!Current.Home&&Current.Browser?.CanGoBack==true)Current.Browser.Back();else Home();}
    private void ClosePage(TabPage page){var t=(Page)page.Tag!;if(!t.Home&&Https(t.Url)){data.LastClosed=t.Url;Persist();}tabs.TabPages.Remove(page);page.Dispose();if(tabs.TabCount==0)NewTab();}
    private void Reopen(){if(!Https(data.LastClosed)||tabs.TabCount>=20)return;string u=data.LastClosed;data.LastClosed="";Persist();NewTab();Open(u);}
    private void Bookmark(){if(Current.Home||!Https(Current.Url))return;Remember(data.Bookmarks,new Entry(Current.Title,Current.Url));MessageBox.Show("Bookmark saved.","Kaskader");}
    private void Entries(List<Entry> items,string caption){using var f=new Form{Text=caption,Size=new Size(700,440),StartPosition=FormStartPosition.CenterParent,BackColor=bg,ForeColor=ink};var list=new ListBox{Dock=DockStyle.Fill,BackColor=panel,ForeColor=ink,Font=new Font("Segoe UI",12)};foreach(var e in items)list.Items.Add(e.Title+"  —  "+e.Url);list.DoubleClick+=(s,e)=>{if(list.SelectedIndex>=0){string u=items[list.SelectedIndex].Url;f.Close();Open(u);}};var b=Button("Remove selected",()=>{if(list.SelectedIndex>=0){int i=list.SelectedIndex;items.RemoveAt(i);list.Items.RemoveAt(i);Persist();}});b.Dock=DockStyle.Bottom;b.Height=44;f.Controls.Add(list);f.Controls.Add(b);f.ShowDialog(this);}
    private void Settings(){using var f=new Form{Text="Customize Kaskader",Size=new Size(430,320),StartPosition=FormStartPosition.CenterParent,BackColor=bg,ForeColor=ink};var c=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.TopDown,Padding=new Padding(20),WrapContents=false};var theme=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=350};theme.Items.AddRange(themes);theme.SelectedIndex=data.Gaming?data.GameTheme:data.Theme;var eng=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=350};eng.Items.AddRange(new[]{"Google","DuckDuckGo","Bing"});eng.SelectedItem=data.Engine;c.Controls.Add(new Label{Text=data.Gaming?"Gaming wallpaper":"Standard wallpaper",AutoSize=true});c.Controls.Add(theme);c.Controls.Add(new Label{Text="Search engine",AutoSize=true});c.Controls.Add(eng);var apply=Button("Save",()=>{if(data.Gaming)data.GameTheme=theme.SelectedIndex;else data.Theme=theme.SelectedIndex;ApplyColors();data.Engine=eng.SelectedItem?.ToString()??"Google";Persist();f.Close();if(Current.Home)RefreshHome();});apply.Dock=DockStyle.None;apply.Size=new Size(350,42);c.Controls.Add(apply);var clear=Button("Clear history",()=>{if(MessageBox.Show("Clear local history?","Confirm",MessageBoxButtons.YesNo)==DialogResult.Yes){data.History.Clear();Persist();}});clear.Dock=DockStyle.None;clear.Size=new Size(350,42);c.Controls.Add(clear);f.Controls.Add(c);f.ShowDialog(this);}
    private void Widgets(){using var f=new Form{Text="Tools Kaskader",Size=new Size(340,240),StartPosition=FormStartPosition.CenterParent};var l=new TableLayoutPanel{Dock=DockStyle.Fill,RowCount=3,ColumnCount=1};foreach(var x in new (string,Action)[]{("Note",Note),("Calendar",Calendar),("Focus",FocusTimer)}){l.RowStyles.Add(new RowStyle(SizeType.Percent,33.33f));l.Controls.Add(Button(x.Item1,x.Item2));}f.Controls.Add(l);f.ShowDialog(this);}
    private void Note(){using var f=new Form{Text="Personal note",Size=new Size(500,360),StartPosition=FormStartPosition.CenterParent};var box=new TextBox{Dock=DockStyle.Fill,Multiline=true,Text=data.Note,Font=new Font("Segoe UI",12)};var save=Button("Save",()=>{data.Note=box.Text;Persist();f.Close();});save.Dock=DockStyle.Bottom;save.Height=44;f.Controls.Add(box);f.Controls.Add(save);f.ShowDialog(this);}
    private void Calendar(){using var f=new Form{Text="Calendar",Size=new Size(270,235),StartPosition=FormStartPosition.CenterParent};f.Controls.Add(new MonthCalendar{Dock=DockStyle.Fill});f.ShowDialog(this);}
    private void FocusTimer(){using var f=new Form{Text="Focus",Size=new Size(360,220),StartPosition=FormStartPosition.CenterParent,BackColor=bg};var label=new Label{Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleCenter,Font=new Font("Segoe UI",36),ForeColor=ink};using var timer=new System.Windows.Forms.Timer{Interval=1000};void Update(){var left=focusUntil.HasValue?focusUntil.Value-DateTime.Now:TimeSpan.FromMinutes(25);label.Text=left.TotalSeconds<=0?"Complete":left.ToString(@"mm\:ss");}timer.Tick+=(s,e)=>Update();Update();timer.Start();var start=Button("Start 25 min",()=>{focusUntil=DateTime.Now.AddMinutes(25);Update();});start.Dock=DockStyle.Bottom;start.Height=45;f.Controls.Add(label);f.Controls.Add(start);f.ShowDialog(this);}
    private void ShowDownloads(){string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),"Downloads");if(Directory.Exists(folder))System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(folder){UseShellExecute=true});}
    private void Compact(){compact=!compact;layout.RowStyles[0].Height=compact?44:58;}
    protected override bool ProcessCmdKey(ref Message m,Keys key){if(key==(Keys.Control|Keys.T)){NewTab();return true;}if(key==(Keys.Control|Keys.W)){ClosePage(tabs.SelectedTab!);return true;}if(key==(Keys.Control|Keys.Shift|Keys.T)){Reopen();return true;}if(key==(Keys.Control|Keys.Shift|Keys.G)){ToggleGaming();return true;}if(key==(Keys.Control|Keys.Shift|Keys.M)){Compact();return true;}if(key==(Keys.Control|Keys.J)){ShowDownloads();return true;}if(key==(Keys.Control|Keys.L)){address.Focus();address.SelectAll();return true;}if(key==Keys.F11){fullscreen=!fullscreen;FormBorderStyle=fullscreen?FormBorderStyle.None:FormBorderStyle.Sizable;WindowState=fullscreen?FormWindowState.Maximized:FormWindowState.Normal;return true;}return base.ProcessCmdKey(ref m,key);}
    protected override void OnFormClosed(FormClosedEventArgs e){clock.Stop();clock.Dispose();Persist();base.OnFormClosed(e);}
}

