package com.kaskader.browser;

import android.graphics.Color;
import android.graphics.Typeface;
import android.text.TextUtils;
import android.view.*;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import java.util.ArrayList;
import static com.kaskader.browser.MainActivity.*;

final class Launchpad {
    private final MainActivity a;
    private final Look l;
    private final int width,height;
    private final boolean desktop;
    private final int pad;

    Launchpad(MainActivity owner) {
        a=owner;l=a.look;
        width=a.getResources().getConfiguration().screenWidthDp;
        height=a.getResources().getConfiguration().screenHeightDp;
        desktop=width>=660;
        pad=width<370?14:desktop?32:21;
    }
    private int dp(float size){return a.dp(size);}
    private LinearLayout.LayoutParams lp(int w,int h){return new LinearLayout.LayoutParams(w,h);}
    private String tr(String en,String ro){return a.tr(en,ro);}
    private LinearLayout.LayoutParams fill(int h){return new LinearLayout.LayoutParams(0,dp(h),1);}
    private void space(LinearLayout box,float weight){
        box.addView(new Space(a),new LinearLayout.LayoutParams(MATCH,0,weight));
    }
    private Look.Icon symbol(String name,String desc,Runnable run){
        Look.Icon v=a.icon(name,desc,run);v.color=0xffe0ebf8;return v;
    }
    View build() {
        LinearLayout base=a.row();base.setBackgroundColor(l.game?0xff070a15:0xff0f1b2b);
        if(desktop){
            ScrollView side=new ScrollView(a);side.setFillViewport(true);side.setVerticalScrollBarEnabled(false);
            side.addView(tools(true),new FrameLayout.LayoutParams(MATCH,WRAP));
            base.addView(side,lp(dp(58),MATCH));
            View border=new View(a);border.setBackgroundColor(Look.alpha(l.accent,l.game?200:78));
            base.addView(border,lp(dp(1),MATCH));
        }
        FrameLayout frame=new FrameLayout(a);base.addView(frame,new LinearLayout.LayoutParams(0,MATCH,1));
        frame.addView(l.backdrop(a,l.scene,false),new FrameLayout.LayoutParams(MATCH,MATCH));
        ScrollView sc=new ScrollView(a);sc.setFillViewport(true);sc.setVerticalScrollBarEnabled(false);
        frame.addView(sc,new FrameLayout.LayoutParams(MATCH,MATCH));
        LinearLayout column=a.col();column.setGravity(Gravity.CENTER_HORIZONTAL);
        int margin=height<480?20:l.game?32:23;
        column.setPadding(dp(pad),dp(margin),dp(pad),dp(margin));
        sc.addView(column,new FrameLayout.LayoutParams(MATCH,WRAP));
        boolean shortSide=height<520;
        space(column,desktop?1.25f:1.05f);
        TextView brand=a.text(l.game?"KASKADER":"Kaskader",
                desktop?shortSide?36:50:width<360?34:41,Color.WHITE);
        brand.setGravity(Gravity.CENTER);brand.setSingleLine();
        brand.setTypeface(Typeface.create("sans-serif",l.game?Typeface.BOLD_ITALIC:Typeface.BOLD));
        brand.setShadowLayer(dp(5),0,dp(3),0xa7071023);
        brand.setPadding(dp(5),0,dp(5),dp(shortSide?8:21));
        column.addView(brand,lp(MATCH,WRAP));
        int searchWidth=width>=790?dp(660):MATCH;
        column.addView(search(),lp(searchWidth,dp(56)));
        LinearLayout quick=a.col();quick.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams links=lp(searchWidth,WRAP);links.topMargin=dp(shortSide?8:17);
        column.addView(quick,links);shortcuts(quick);
        if(!desktop){
            LinearLayout.LayoutParams dock=lp(width>=480?dp(395):MATCH,dp(55));
            dock.topMargin=dp(shortSide?10:22);column.addView(tools(false),dock);
        }
        space(column,1.0f);
        LinearLayout bottom=desktop?a.row():a.col();
        bottom.setGravity(desktop?Gravity.CENTER_VERTICAL:Gravity.CENTER_HORIZONTAL);
        bottom.setPadding(0,dp(shortSide?10:24),0,0);
        column.addView(bottom,lp(MATCH,WRAP));
        bottom.addView(clock(),lp(dp(198),dp(53)));
        if(desktop)bottom.addView(new Space(a),fill(1));
        LinearLayout actions=a.row();
        LinearLayout.LayoutParams ap=lp(dp(Math.min(width-2*pad,296)),dp(49));
        if(!desktop)ap.topMargin=dp(11);bottom.addView(actions,ap);
        actions.addView(tile(a.gamingText(),a::toggleGaming,l.game),fill(49));
        actions.addView(new Space(a),lp(dp(10),1));
        actions.addView(tile(a.customize(),a::settings,false),fill(49));
        return base;
    }
    private LinearLayout tools(boolean vertical) {
        LinearLayout line=vertical?a.col():a.row();
        line.setGravity(Gravity.CENTER);
        if(vertical){
            line.setPadding(dp(5),dp(11),dp(5),dp(10));
            Look.Icon k=symbol("home",tr("Home","Acasă"),a::home);k.color=l.accent;
            line.addView(k,lp(MATCH,dp(48)));
            line.addView(new Space(a),lp(MATCH,dp(10)));
        }else{
            line.setBackground(l.card(16,false));line.setPadding(dp(4),0,dp(4),0);
        }
        String[] icons={"star","history","download","notes","calendar","focus"};
        String[] labels={tr("Bookmarks","Marcaje"),tr("History","Istoric"),tr("Downloads","Descărcări"),
               tr("Personal note","Notiță personală"),"Calendar",tr("Focus","Concentrare")};
        Runnable[] run={()->a.entries(true),()->a.entries(false),a::downloads,a::note,a::calendar,a::focus};
        for(int i=0;i<icons.length;i++){
            Look.Icon v=symbol(icons[i],labels[i],run[i]);
            v.setBackground(l.box(Color.TRANSPARENT,0,9,false));
            line.addView(v,vertical?lp(MATCH,dp(49)):fill(48));
        }
        if(vertical){
            space(line,1);
            Look.Icon pad=symbol("game",a.gamingText(),a::toggleGaming);
            if(l.game)pad.color=l.accent;
            pad.setBackground(l.card(10,l.game));
            line.addView(pad,lp(MATCH,dp(46)));
            line.addView(symbol("settings",a.customize(),a::settings),lp(MATCH,dp(48)));
        }
        return line;
    }
    private LinearLayout search() {
        LinearLayout bar=a.row();bar.setPadding(dp(5),0,dp(7),0);
        bar.setBackground(l.box(Look.PAPER,l.game?l.accent:0x75ffffff,26,false));
        TextView letter=a.text(a.engine.substring(0,1),21,l.accent);
        letter.setTypeface(Typeface.DEFAULT_BOLD);letter.setGravity(Gravity.CENTER);
        a.action(letter,a.engine+" · "+a.customize(),a::settings);
        bar.addView(letter,lp(dp(38),dp(46)));
        EditText input=a.field(false);bar.addView(input,fill(50));
        Look.Icon go=symbol("search",tr("Search","Caută"),()->{
            if(input.getText().toString().trim().isEmpty()){
                input.requestFocus();
                ((InputMethodManager)a.getSystemService(MainActivity.INPUT_METHOD_SERVICE)).showSoftInput(input,InputMethodManager.SHOW_IMPLICIT);
            }else a.submit(input.getText().toString());
        });
        go.color=Look.PAPER;go.setBackground(l.box(l.accent,0,16,false));
        bar.addView(go,lp(dp(43),dp(43)));return bar;
    }
    private TextView tile(String title,Runnable fn,boolean active){
        TextView tile=a.text(title,14,active?l.accent:Color.WHITE);
        tile.setGravity(Gravity.CENTER);tile.setTypeface(Typeface.DEFAULT_BOLD);
        tile.setSingleLine();tile.setEllipsize(TextUtils.TruncateAt.END);tile.setPadding(dp(6),0,dp(6),0);
        tile.setBackground(l.card(13,active));a.action(tile,title,fn);return tile;
    }
    private void shortcuts(LinearLayout group) {
        ArrayList<Entry> quick=new ArrayList<>();
        if(a.marks.isEmpty()){
            for(String name:new String[]{"YouTube","GitHub","Twitch","Reddit","Google"}){
                String host=name.toLowerCase(java.util.Locale.ROOT);
                quick.add(new Entry(name,"https://"+(host.equals("github")?"":"www.")+host+(host.equals("twitch")?".tv":".com")));
            }
        }else quick.addAll(a.marks.subList(0,Math.min(a.marks.size(),5)));
        int columns=width>=555?5:width<324?2:3;
        for(int i=0;i<quick.size();i+=columns){
            LinearLayout line=a.row();line.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams p=lp(MATCH,dp(49));p.topMargin=dp(i==0?0:7);
            group.addView(line,p);
            int n=Math.min(columns,quick.size()-i);
            int room=width-(desktop?59:0)-2*pad;
            int size=Math.min(116,Math.min(room,660)/columns-8);
            for(int j=0;j<n;j++){
                Entry entry=quick.get(i+j);
                TextView tile=tile(entry.title,()->a.open(entry.url),false);
                tile.setOnLongClickListener(v->{a.entries(true);return true;});
                LinearLayout.LayoutParams t=lp(dp(size),dp(47));t.setMargins(dp(3),0,dp(3),0);line.addView(tile,t);
            }
        }
    }
    private LinearLayout clock(){
        LinearLayout time=a.row();time.setPadding(dp(14),0,dp(10),0);
        time.setBackground(l.card(14,false));a.action(time,a.toolsLabel(),a::widgets);
        View stripe=new View(a);stripe.setBackgroundColor(l.accent);
        time.addView(stripe,lp(dp(3),dp(27)));
        TextClock hour=new TextClock(a);hour.setFormat12Hour("HH:mm");hour.setFormat24Hour("HH:mm");
        hour.setTextColor(Color.WHITE);hour.setTextSize(23);hour.setTypeface(Typeface.DEFAULT_BOLD);
        hour.setSingleLine();hour.setGravity(Gravity.CENTER);time.addView(hour,lp(dp(82),MATCH));
        TextClock date=new TextClock(a);date.setFormat12Hour("EEE, d MMM");date.setFormat24Hour("EEE, d MMM");
        date.setTextLocale(a.ro?new java.util.Locale("ro"):java.util.Locale.ENGLISH);
        date.setTextColor(0xffd5e1ee);date.setTextSize(13);date.setGravity(Gravity.CENTER);
        date.setMaxLines(2);time.addView(date,fill(48));return time;
    }
}
