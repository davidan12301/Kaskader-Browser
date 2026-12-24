using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Linq;
using System.Windows.Forms;

namespace Kaskader;

// The start page is a native control. No site has access to these actions.
internal sealed class Launchpad : Panel
{
    public static readonly string[] Names = { "Ocean", "Blossom", "Forest", "Glacier", "Midnight", "Dunes", "Graphite", "Neon" };
    static readonly string[] Hues = { "#54F2CF", "#FF98C2", "#83ED9C", "#A0DDFF", "#789DFF", "#FFB15B", "#D1E0F8", "#FF78E4" };
    static readonly Lazy<Bitmap> Backdrops = new(() => new Bitmap(Path.Combine(AppContext.BaseDirectory,"Landscapes.jpg")));
    public static Color Hue(int theme) => ColorTranslator.FromHtml(Hues[Math.Clamp(theme,0,Hues.Length-1)]);
    readonly Profile state;
    readonly Action<string> submit;
    readonly Action<string> perform;
    readonly TextBox input = new();
    readonly List<(Rectangle box, Action run)> targets = new();
    readonly System.Windows.Forms.Timer ticker = new() {Interval=15000};
    readonly Color dark=Color.FromArgb(13,22,37);
    int scene => state.Gaming ? state.GameTheme : state.Theme;
    bool game => state.Gaming;
    Color accent => Hue(scene);
    int hover=-1;
    Rectangle search;
    public Launchpad(Profile profile,Action<string> navigate,Action<string> action)
    {
        state=profile; submit=navigate; perform=action;
        DoubleBuffered=true; ResizeRedraw=true; BackColor=dark;
        input.BorderStyle=BorderStyle.None;
        input.Font=new Font("Segoe UI",12);
        input.BackColor=dark; input.ForeColor=Color.White;
        input.PlaceholderText="Search with " + state.Engine + " or enter a web address";
        input.AccessibleName="Search the web";
        input.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;submit(input.Text);}};
        Controls.Add(input);
        ticker.Tick+=(s,e)=>{if(Visible) Invalidate(new Rectangle(0,Height-96,350,96));};
        ticker.Start();
        LayoutSearch();
    }
    protected override void Dispose(bool disposing){ if(disposing) ticker.Dispose();base.Dispose(disposing); }
    protected override void OnResize(EventArgs e) {base.OnResize(e);if(input!=null)LayoutSearch();}
    void LayoutSearch(){
        int w=Math.Max(290, Math.Min(660,Width-155)), cx=(Width+60)/2;
        search=new Rectangle(cx-w/2, Height/2-13,w,54);
        input.SetBounds(search.X+49,search.Y+(54-input.PreferredHeight)/2,search.Width-112,input.PreferredHeight);
    }
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);hover=-1;Invalidate();}
    protected override void OnMouseMove(MouseEventArgs e){
        base.OnMouseMove(e); int i=targets.FindIndex(z=>z.box.Contains(e.Location));
        if(i!=hover){hover=i; Cursor=i>=0?Cursors.Hand:Cursors.Default;Invalidate();}
    }
    protected override void OnMouseClick(MouseEventArgs e){
        base.OnMouseClick(e); if(e.Button!=MouseButtons.Left)return;
        int i=targets.FindIndex(z=>z.box.Contains(e.Location)); if(i>=0)targets[i].run();
    }
    GraphicsPath Outline(Rectangle rect, int radius){
        var path=new GraphicsPath();
        int x=rect.X,y=rect.Y,r=rect.Right,b=rect.Bottom,d=radius*2;
        if(game){
            int k=Math.Min(11,radius);
            path.AddPolygon(new[]{new Point(x+k,y),new Point(r,y),new Point(r,b-k),new Point(r-k,b),new Point(x,b),new Point(x,y+k)});
        } else {
            path.AddArc(x,y,d,d,180,90); path.AddArc(r-d,y,d,d,270,90);
            path.AddArc(r-d,b-d,d,d,0,90);path.AddArc(x,b-d,d,d,90,90);
        }
        path.CloseFigure();return path;
    }
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);
        if(Width<280||Height<200)return;
        Graphics g=e.Graphics;
        g.SmoothingMode=SmoothingMode.AntiAlias;g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
        g.InterpolationMode=InterpolationMode.HighQualityBicubic;
        targets.Clear();
        var img=Backdrops.Value;
        int sw=img.Width/2,sh=img.Height/4;
        var dst=new Rectangle(58,0,Width-58,Height);
        float sc=Math.Min((sw-6f)/dst.Width,(sh-6f)/dst.Height);
        float w=dst.Width*sc,h=dst.Height*sc;
        g.DrawImage(img,dst,(scene%2)*sw+(sw-w)/2,(scene/2)*sh+(sh-h)/2,w,h,GraphicsUnit.Pixel);
        using var veil=new LinearGradientBrush(dst,Color.FromArgb(game?98:26,4,8,23),Color.FromArgb(game?157:80,2,10,21),90f);
        g.FillRectangle(veil,dst);
        Color white=Color.White, grey=Color.FromArgb(213,225,238), rail=game?Color.FromArgb(7,10,21):Color.FromArgb(15,27,43);
        using var accentBrush=new SolidBrush(accent); using var bgBrush=new SolidBrush(rail);
        using var thin=new Pen(Color.FromArgb(game?220:66,accent),1.4f);
        using var stroke=new Pen(accent,2);
        void label(string caption,Rectangle box,float size,Color c,FontStyle style=FontStyle.Regular,string family="Segoe UI"){
            using var font=new Font(family,size,style,GraphicsUnit.Pixel);
            using var brush=new SolidBrush(c);
            using var fmt=new StringFormat{Alignment=StringAlignment.Center,LineAlignment=StringAlignment.Center,Trimming=StringTrimming.EllipsisCharacter,FormatFlags=StringFormatFlags.NoWrap};
            g.DrawString(caption,font,brush,box,fmt);
        }
        void card(Rectangle r,Action click,Color fill,int radius=12,bool active=false){
            bool hot=targets.Count==hover;
            targets.Add((r,click));
            using var shape=Outline(r,radius);
            if(game||hot){
                using var glow=new Pen(Color.FromArgb(active?60:24,accent),active?8:4);
                g.DrawPath(glow,shape);
            }
            using var brush=new SolidBrush(hot?Color.FromArgb(45,64,84):fill);
            using var outline=new Pen(Color.FromArgb(active||hot?255:game?168:70,active||hot||game?accent:white),active?1.8f:1);
            g.FillPath(brush,shape);g.DrawPath(outline,shape);
        }
        g.FillRectangle(bgBrush,0,0,58,Height);
        g.DrawLine(thin,58,0,58,Height);
        if(game){
            var line=stroke;
            g.DrawLines(line,new[]{new Point(82,70),new Point(82,23),new Point(185,23)});
            g.DrawLines(line,new[]{new Point(Width-24,Height-71),new Point(Width-24,Height-23),new Point(Width-127,Height-23)});
            for(int i=0;i<6;i++)g.DrawLine(line,Width-94+i*11,33,Width-88+i*11,23);
        }
        label("K",new Rectangle(0,13,58,43),31,accent,FontStyle.Bold);
        g.FillRectangle(accentBrush,17,53,24,2);
        var items=new[]{("☆","marks"),("◷","history"),("↓","downloads"),("✎","notes"),("◫","calendar"),("◴","focus")};
        int gap=Height<520?41:54;
        for(int i=0;i<items.Length;i++){
            var item=items[i];var rc=new Rectangle(8,76+i*gap,42,38);
            if(rc.Bottom>Height-117)break;
            if(hover==targets.Count){using var over=new SolidBrush(Color.FromArgb(50,accent));g.FillRectangle(over,rc);}
            targets.Add((rc,()=>perform(item.Item2)));
            label(item.Item1,rc,23,grey,FontStyle.Regular,"Segoe UI Symbol");
        }
        var pad=new Rectangle(8,Height-106,42,40);
        card(pad,()=>perform("gaming"),rail,10,game);
        int gy=pad.Y+15;
        using(var pen=new Pen(game?accent:grey,1.7f)){
            g.DrawPolygon(pen,new[]{new Point(19,gy),new Point(39,gy),new Point(43,gy+13),new Point(38,gy+13),new Point(34,gy+9),new Point(24,gy+9),new Point(20,gy+13),new Point(15,gy+13)});
            g.DrawLine(pen,21,gy+5,27,gy+5);g.DrawLine(pen,24,gy+2,24,gy+8);
            g.DrawEllipse(pen,32,gy+5,1,1);g.DrawEllipse(pen,36,gy+3,1,1);
        }
        var setup=new Rectangle(8,Height-57,42,42);
        targets.Add((setup,()=>perform("settings")));label("⚙",setup,23,grey,FontStyle.Regular,"Segoe UI Symbol");
        int mid=(Width+58)/2,cy=search.Y;
        var name=new Rectangle(mid-275,cy-109,550,80);
        var style=game?FontStyle.Bold|FontStyle.Italic:FontStyle.Bold;
        var shadow=name;shadow.Offset(0,3);
        label(game?"KASKADER":"Kaskader",shadow,53,Color.FromArgb(125,7,16,35),style);
        label(game?"KASKADER":"Kaskader",name,53,white,style);
        card(search,()=>input.Focus(),dark,24);
        label(state.Engine.Substring(0,1),new Rectangle(search.X+3,cy,43,54),23,accent,FontStyle.Bold);
        var go=new Rectangle(search.Right-48,cy+7,40,40);
        targets.RemoveAt(targets.Count-1);
        card(go,()=>submit(input.Text),accent,15);
        using(var pen=new Pen(rail,2.4f)){
            g.DrawEllipse(pen,go.X+11,go.Y+10,14,14);g.DrawLine(pen,go.X+23,go.Y+22,go.X+30,go.Y+29);
        }
        targets.Add((search,()=>input.Focus()));
        var links=state.Bookmarks.Count==0 ? new List<Entry>{new("YouTube","https://www.youtube.com"),new("GitHub","https://github.com"),new("Twitch","https://www.twitch.tv"),new("Reddit","https://www.reddit.com"),new("Google","https://www.google.com")} : state.Bookmarks.Take(5).ToList();
        int tw=Math.Min(114,(search.Width-48)/links.Count);
        for(int i=0;i<links.Count;i++){
            var entry=links[i];
            var tile=new Rectangle(mid-(links.Count*(tw+12)-12)/2+i*(tw+12),cy+84,tw,46);
            card(tile,()=>submit(entry.Url),Color.FromArgb(205,10,19,35),13);
            label(entry.Title,new Rectangle(tile.X+5,tile.Y,tw-10,46),14,white,FontStyle.Bold);
        }
        if(Height>=415){
            var time=new Rectangle(93,Height-81,201,54);
            card(time,()=>perform("widgets"),Color.FromArgb(195,9,19,34),14);
            g.FillRectangle(accentBrush,time.X+14,time.Y+14,3,26);
            label(DateTime.Now.ToString("HH:mm"),new Rectangle(time.X+20,time.Y,91,54),26,white,FontStyle.Bold);
            label(DateTime.Now.ToString("ddd, d MMM",System.Globalization.CultureInfo.InvariantCulture),new Rectangle(time.X+106,time.Y,89,54),13,grey);
            var config=new Rectangle(Width-174,Height-78,132,44);
            card(config,()=>perform("settings"),Color.FromArgb(211,9,19,34),15);
            label("Customize",config,15,white);
            var flip=new Rectangle(config.X-137,config.Y,122,44);
            card(flip,()=>perform("gaming"),Color.FromArgb(215,9,19,34),15,game);
            label(game?"Gaming on":"Gaming",flip,15,game?accent:white,FontStyle.Bold);
        }
    }
}
