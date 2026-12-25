package com.kaskader.browser;

import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.text.InputType;
import android.text.TextUtils;
import android.view.*;
import android.view.inputmethod.*;
import android.webkit.*;
import android.widget.*;
import org.json.*;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Locale;

public class MainActivity extends Activity {
    static final int MATCH=-1, WRAP=-2;
    static final class Entry {
        final String title,url;
        Entry(String label,String link){url=link;title=label==null || label.trim().isEmpty()?link:label;}
    }
    static final class Tab {
        WebView web;
        String title="",url="";
        boolean home=true;
    }
    final ArrayList<Tab> tabs=new ArrayList<>();
    final ArrayList<Entry> history=new ArrayList<>(),marks=new ArrayList<>();
    SharedPreferences prefs;
    int selected,standardScene,gamingScene;
    boolean gaming,dark,compact,fullscreen,ro,wide;
    volatile boolean blockAds;
    String lastClosed,engine;
    long focusUntil;
    Look look;
    LinearLayout root;
    FrameLayout content,screen;
    LinearLayout strip;
    HorizontalScrollView stripScroll;
    ProgressBar progress;
    EditText address;
    Look.Icon tabCounter;
    WebChromeClient.CustomViewCallback videoCallback;
    View video;
    int dp(float n){return Math.round(n*look.scale);}
    String tr(String en,String romanian){return ro?romanian:en;}
    String title(Tab tab){return tab.home?tr("New tab","Filă nouă"):tab.title;}
    void toast(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        look=new Look(this);
        prefs=getSharedPreferences("kaskader",MODE_PRIVATE);
        dark=prefs.getBoolean("dark",true);
        standardScene=scene(prefs.getInt("theme",0));
        gamingScene=scene(prefs.getInt("gameTheme",4));
        gaming=prefs.getBoolean("gaming",false);
        compact=prefs.getBoolean("compact",false);
        ro=prefs.getBoolean("ro","ro".equals(Locale.getDefault().getLanguage()));
        blockAds=prefs.getBoolean("blockAds",true);
        focusUntil=prefs.getLong("focusUntil",0L);
        lastClosed=prefs.getString("lastClosed","");
        engine=prefs.getString("engine","Google");
        if(!Arrays.asList(Navigation.ENGINES).contains(engine))engine="Google";
        restore("history",history);restore("marks",marks);
        if(Build.VERSION.SDK_INT>=30)getWindow().setDecorFitsSystemWindows(false);
        WebView.setWebContentsDebuggingEnabled(false);
        newTab(false);
        chrome();
        if (Intent.ACTION_VIEW.equals(getIntent().getAction()) && Navigation.valid(getIntent().getDataString())) {
            open(getIntent().getDataString());
        }
    }
    static int scene(int n){return Math.max(0,Math.min(n,Look.NAMES.length-1));}
    Tab current(){return tabs.get(selected);}
    boolean active(Tab t){return !tabs.isEmpty() && current()==t && content!=null;}
    LinearLayout row(){LinearLayout r=new LinearLayout(this);r.setGravity(Gravity.CENTER_VERTICAL);return r;}
    LinearLayout col(){LinearLayout r=new LinearLayout(this);r.setOrientation(LinearLayout.VERTICAL);return r;}
    LinearLayout.LayoutParams lp(int w,int h){return new LinearLayout.LayoutParams(w,h);}
    LinearLayout.LayoutParams flex(int height){return new LinearLayout.LayoutParams(0,height,1);}
    TextView text(String s,int size,int color){
        TextView v=new TextView(this);v.setText(s);v.setTextColor(color);v.setTextSize(size);return v;
    }
    void action(View v,String desc,Runnable fn){
        v.setContentDescription(desc);v.setFocusable(true);v.setOnClickListener(a->fn.run());
        if(Build.VERSION.SDK_INT>=26)v.setTooltipText(desc);
    }
    Look.Icon icon(String kind,String desc,Runnable fn){
        Look.Icon icon=new Look.Icon(this,kind,look.game?look.accent:look.ink);
        action(icon,desc,fn);return icon;
    }
    AlertDialog.Builder dialog(){
        return new AlertDialog.Builder(this,look.light?android.R.style.Theme_Material_Light_Dialog_Alert:android.R.style.Theme_Material_Dialog_Alert);
    }
    String cancel(){return tr("Cancel","Anulează");}
    String close(){return tr("Close","Închide");}
    String gamingText(){return gaming?tr("Gaming on","Gaming activ"):"Gaming";}
    String customize(){return tr("Customize","Personalizare");}
    String toolsLabel(){return tr("Tools","Instrumente");}
    void addControl(LinearLayout row,View v,boolean stretch,int size) {
        v.setBackground(look.box(look.panel,gaming?Look.alpha(look.accent,150):0,10,false));
        LinearLayout.LayoutParams p=stretch?flex(dp(size)):lp(dp(size),dp(size));
        p.setMargins(dp(2),0,dp(2),0);row.addView(v,p);
    }
    void addNav(LinearLayout bar,boolean spread,int size) {
        addControl(bar,icon("back",tr("Back","Înapoi"),this::browserBack),spread,size);
        addControl(bar,icon("next",tr("Forward","Înainte"),this::forward),spread,size);
        addControl(bar,icon("reload",tr("Reload","Reîncarcă"),this::reload),spread,size);
        addControl(bar,icon("add",tr("New tab","Filă nouă"),()->newTab(true)),spread,size);
    }
    EditText field(boolean top) {
        EditText v=new EditText(this);
        v.setSingleLine(true);v.setTextSize(top?15:16);v.setSelectAllOnFocus(true);
        v.setTextColor(top?look.ink:Color.WHITE);v.setHintTextColor(top?look.muted:0xffb7cadc);
        v.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
        v.setImeOptions(EditorInfo.IME_ACTION_GO|EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        v.setHint(top?tr("Search or enter address","Caută sau scrie adresa"):
            tr("Search with ","Caută cu ")+engine);
        v.setContentDescription(top?tr("Address bar","Bara de adrese"):tr("Search the web","Căutare pe internet"));
        v.setPadding(dp(top?10:1),0,dp(top?8:1),0);
        v.setBackground(top?look.box(look.panel,gaming?Look.alpha(look.accent,124):0,12,false):null);
        v.setOnEditorActionListener((a,id,event)->{
            if(id==EditorInfo.IME_ACTION_GO || id==EditorInfo.IME_ACTION_DONE ||
                (event!=null && event.getAction()==KeyEvent.ACTION_DOWN && event.getKeyCode()==KeyEvent.KEYCODE_ENTER)){
                submit(a.getText().toString()); return true;
            }return false;
        });
        return v;
    }
    void chrome() {
        if(video!=null)return;
        hideKeyboard();
        if(content!=null)content.removeAllViews();
        look.apply(gaming,dark,gaming?gamingScene:standardScene);
        int width=getResources().getConfiguration().screenWidthDp;
        wide=width>=720;
        int size=compact?40:width<380?42:46;
        screen=new FrameLayout(this);screen.setBackgroundColor(look.bg);
        if(Build.VERSION.SDK_INT>=30){
            screen.setOnApplyWindowInsetsListener((v,w)->{
                android.graphics.Insets pad=w.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(pad.left,pad.top,pad.right,pad.bottom); return WindowInsets.CONSUMED;
            });
        }
        root=col();root.setFocusableInTouchMode(true);root.setBackgroundColor(look.bg);
        screen.addView(root,new FrameLayout.LayoutParams(MATCH,MATCH));
        LinearLayout bar=row();bar.setPadding(dp(4),dp(4),dp(4),dp(4));
        Look.Icon home=icon("home",tr("Home","Acasă"),this::home);
        home.color=look.control;addControl(bar,home,false,size);
        if(wide)addNav(bar,false,size);
        address=field(true);
        address.setOnFocusChangeListener((v,focused)->{
            if(!focused&&!tabs.isEmpty())showURL();
        });
        LinearLayout.LayoutParams input=flex(dp(size));input.setMargins(dp(3),0,dp(3),0);
        bar.addView(address,input);
        if(wide) {
            TextView game=text(gamingText(),14,gaming?Look.PAPER:look.ink);
            game.setGravity(Gravity.CENTER);game.setTypeface(Typeface.DEFAULT_BOLD);
            action(game,gamingText(),this::toggleGaming);
            game.setBackground(look.box(gaming?look.accent:look.panel,gaming?look.accent:0,10,gaming));
            bar.addView(game,lp(dp(112),dp(size)));
            addControl(bar,icon("go",tr("Go","Mergi"),()->submit(address.getText().toString())),false,size);
        } else {
            Look.Icon game=icon("game",gamingText(),this::toggleGaming);
            addControl(bar,game,false,size);
            if(gaming){game.color=Look.PAPER;game.setBackground(look.box(look.accent,look.accent,10,true));}
        }
        addControl(bar,icon("star",tr("Add bookmark","Adaugă marcaj"),this::bookmark),false,size);
        root.addView(bar,lp(MATCH,WRAP));
        LinearLayout bottom=wide?bar:row();
        if(!wide){bottom.setPadding(dp(4),dp(4),dp(4),dp(4));addNav(bottom,true,size);}
        tabCounter=icon("tabs",tr("Open tabs","File deschise"),this::tabList);
        addControl(bottom,tabCounter,!wide,size);
        tabCounter.setOnLongClickListener(v->{reopen();return true;});
        addControl(bottom,icon("menu",tr("Menu","Meniu"),this::menu),!wide,size);
        stripScroll=new HorizontalScrollView(this);stripScroll.setHorizontalScrollBarEnabled(false);
        strip=row();stripScroll.addView(strip,new FrameLayout.LayoutParams(WRAP,MATCH));
        root.addView(stripScroll,lp(MATCH,dp(39)));
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setProgressTintList(android.content.res.ColorStateList.valueOf(look.control));
        progress.setMax(100);progress.setVisibility(View.INVISIBLE);
        root.addView(progress,lp(MATCH,dp(2)));
        content=new FrameLayout(this);root.addView(content,new LinearLayout.LayoutParams(MATCH,0,1));
        if(!wide)root.addView(bottom,lp(MATCH,WRAP));
        if(fullscreen){
            bar.setVisibility(View.GONE);bottom.setVisibility(View.GONE);
            Look.Icon exit=icon("exit",tr("Exit full screen","Ieși din ecran complet"),this::toggleFullscreen);
            exit.setBackground(look.box(look.panel,look.control,12,false));
            FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(dp(46),dp(46),Gravity.END|Gravity.TOP);
            p.setMargins(0,dp(8),dp(8),0);screen.addView(exit,p);
        }
        setContentView(screen);root.requestFocus();systemBars(fullscreen);render();
    }
    void systemBars(boolean hide){
        Window win=getWindow();win.setStatusBarColor(look.bg);win.setNavigationBarColor(look.bg);
        if(Build.VERSION.SDK_INT>=30) {
            WindowInsetsController ic=win.getInsetsController();
            if(ic!=null){
                int light=WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                ic.setSystemBarsAppearance(look.light&&!hide?light:0,light);
                if(hide) {
                    ic.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                    ic.hide(WindowInsets.Type.systemBars());
                }else ic.show(WindowInsets.Type.systemBars());
            }
        } else {
            int flags=look.light?View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR:0;
            if(look.light && Build.VERSION.SDK_INT>=26)flags|=View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            if(hide)flags=View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY;
            win.getDecorView().setSystemUiVisibility(flags);
        }
    }
    void refreshTabs(){
        if(strip==null || tabs.isEmpty())return;
        tabCounter.count=String.valueOf(tabs.size());
        tabCounter.setContentDescription(tr("Open tabs","File deschise")+", "+tabs.size());tabCounter.invalidate();
        strip.removeAllViews();
        boolean visible=!compact && !fullscreen && (wide||tabs.size()>1);
        stripScroll.setVisibility(visible?View.VISIBLE:View.GONE);
        if(!visible)return;
        for(int i=0;i<tabs.size();i++) {
            Tab t=tabs.get(i);int index=i;
            LinearLayout tile=col();tile.setBackgroundColor(i==selected?look.panel:look.bg);
            LinearLayout line=row();
            TextView name=text(title(t),14,i==selected?look.ink:look.muted);
            name.setSingleLine();name.setEllipsize(TextUtils.TruncateAt.END);name.setPadding(dp(10),0,0,0);
            action(name,title(t),()->switchTab(index));
            line.addView(name,flex(MATCH));
            Look.Icon x=icon("close",tr("Close tab","Închide fila"),()->closeTab(index));
            line.addView(x,lp(dp(39),MATCH));
            tile.addView(line,lp(MATCH,dp(37)));
            View underline=new View(this);underline.setBackgroundColor(i==selected?look.control:gaming?Look.alpha(look.accent,100):Color.TRANSPARENT);
            tile.addView(underline,lp(MATCH,dp(2)));strip.addView(tile,lp(dp(wide?174:148),MATCH));
            if(i==selected)tile.post(()->tile.requestRectangleOnScreen(new Rect(0,0,tile.getWidth(),tile.getHeight()),true));
        }
    }
    void hideKeyboard(){
        if(root==null)return;
        InputMethodManager manager=(InputMethodManager)getSystemService(INPUT_METHOD_SERVICE);
        if(manager!=null)manager.hideSoftInputFromWindow(root.getWindowToken(),0);
        root.requestFocus();
    }
    void showURL() {
        if(address==null || tabs.isEmpty())return;
        address.setText(current().home?"":current().url);address.setSelection(0);
    }
    void render(){
        if(content==null || tabs.isEmpty())return;
        hideKeyboard(); content.removeAllViews();
        Tab t=current();
        View face=t.home ? new Launchpad(this).build() : web(t);
        if(face.getParent() instanceof ViewGroup)((ViewGroup)face.getParent()).removeView(face);
        content.addView(face,new FrameLayout.LayoutParams(MATCH,MATCH));
        showURL();progress.setVisibility(View.INVISIBLE);refreshTabs();
        for(Tab tab:tabs)if(tab.web!=null){
            if(tab!=t||tab.home)tab.web.onPause();else tab.web.onResume();
        }
    }
    void toggleGaming(){gaming=!gaming;prefs.edit().putBoolean("gaming",gaming).apply();chrome();}
    void toggleCompact(){compact=!compact;prefs.edit().putBoolean("compact",compact).apply();chrome();}
    void toggleFullscreen(){fullscreen=!fullscreen;chrome();}
    void home(){current().home=true;render();}
    void switchTab(int i){if(i>=0&&i<tabs.size()){selected=i;render();}}
    boolean newTab(boolean show) {
        if(tabs.size()>=20){toast(tr("Up to 20 tabs","Maximum 20 de file"));return false;}
        tabs.add(new Tab());selected=tabs.size()-1;if(show)render();return true;
    }
    void closeTab(int i){
        if(i<0||i>=tabs.size())return;
        Tab t=tabs.remove(i);
        if(!t.home && Navigation.valid(t.url)){
            lastClosed=t.url;prefs.edit().putString("lastClosed",lastClosed).apply();
        }
        destroyWeb(t);
        if(tabs.isEmpty())newTab(false);
        else if(i<selected)selected--;else selected=Math.min(selected,tabs.size()-1);
        render();
    }
    void reopen(){
        if(!Navigation.valid(lastClosed)){toast(tr("No closed tab","Nicio filă închisă"));return;}
        if(!newTab(false))return;
        String url=lastClosed;lastClosed="";prefs.edit().remove("lastClosed").apply();open(url);
    }
    void submit(String value){
        String url=Navigation.resolve(value,engine);
        if(url==null){toast(tr("Enter a valid HTTPS address","Introdu o adresă HTTPS validă"));return;}
        open(url);
    }
    void open(String u){
        if(!Navigation.valid(u))return;
        Tab t=current();t.home=false;t.url=u;t.title=u;
        render();t.web.loadUrl(u);
    }
    void browserBack(){
        Tab t=current();
        if(!t.home && t.web!=null&&t.web.canGoBack())t.web.goBack();
        else if(!t.home)home();
    }
    void forward(){
        Tab t=current();
        if(t.home && t.web!=null && Navigation.valid(t.url)){t.home=false;render();}
        else if(!t.home && t.web!=null && t.web.canGoForward())t.web.goForward();
    }
    void reload(){if(current().home)render();else if(current().web!=null)current().web.reload();}

    WebView web(Tab t) {
        if(t.web!=null)return t.web;
        WebView w=new WebView(this);t.web=w;
        WebSettings s=w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setSupportMultipleWindows(false);s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setUseWideViewPort(true);s.setLoadWithOverviewMode(true);
        s.setBuiltInZoomControls(true);s.setDisplayZoomControls(false);
        if(Build.VERSION.SDK_INT>=26)s.setSafeBrowsingEnabled(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(w,false);
        w.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req) {
                return !Navigation.valid(req.getUrl().toString());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest req) {
                String host=req.getUrl().getHost();
                if(blockAds && !req.isForMainFrame() && matchesAdHost(host))
                    return new WebResourceResponse("text/plain","UTF-8",new java.io.ByteArrayInputStream(new byte[0]));
                return super.shouldInterceptRequest(v,req);
            }
            @Override public void onPageStarted(WebView v,String u,Bitmap icon) {
                if(v!=t.web||!Navigation.valid(u))return;
                t.url=u;
                if(active(t)&&!t.home){
                    if(!address.hasFocus())showURL();
                    progress.setProgress(0);progress.setVisibility(View.VISIBLE);
                }
            }
            @Override public void doUpdateVisitedHistory(WebView v,String u,boolean reload){
                if(v!=t.web || !Navigation.valid(u))return;
                t.url=u;if(active(t)&&!t.home&&!address.hasFocus())showURL();
            }
            @Override public void onPageFinished(WebView v,String u){
                if(v!=t.web||!Navigation.valid(u)||!u.equals(v.getUrl()))return;
                t.url=u;t.title=v.getTitle()==null||v.getTitle().isEmpty()?u:v.getTitle();
                if(!t.home)remember(history,new Entry(t.title,u),"history");
                if(active(t)&&!t.home){
                    if(!address.hasFocus())showURL();
                    progress.setVisibility(View.INVISIBLE);
                }
                refreshTabs();
            }
            @Override public boolean onRenderProcessGone(WebView view,RenderProcessGoneDetail info){
                if(view==t.web){
                    t.home=true;destroyWeb(t);
                    if(active(t)){render();toast(tr("Page stopped. Reload from history.","Pagina s-a oprit. Redeschide-o din istoric."));}
                }
                return true;
            }
        });
        w.setWebChromeClient(new WebChromeClient(){
            @Override public void onProgressChanged(WebView v,int pct){
                if(active(t)&&!t.home && v==t.web){
                    progress.setProgress(pct);progress.setVisibility(pct<100?View.VISIBLE:View.INVISIBLE);
                }
            }
            @Override public void onReceivedTitle(WebView v,String title){
                if(t.web==v && title!=null&&!title.isEmpty()){
                    t.title=title;refreshTabs();
                }
            }
            @Override public void onShowCustomView(View view,CustomViewCallback callback){
                if(video!=null||!active(t)||t.home){callback.onCustomViewHidden();return;}
                video=view;videoCallback=callback;root.setVisibility(View.INVISIBLE);
                screen.addView(view,new FrameLayout.LayoutParams(MATCH,MATCH,Gravity.CENTER));systemBars(true);
            }
            @Override public void onHideCustomView(){endVideo();}
        });
        w.setDownloadListener((url,ua,disp,mime,len)->{
            if(active(t)&&!t.home)download(url,ua,disp,mime);
        });
        return w;
    }
    void endVideo(){
        if(video==null)return;
        screen.removeView(video);video=null;root.setVisibility(View.VISIBLE);
        WebChromeClient.CustomViewCallback callback=videoCallback;videoCallback=null;
        if(callback!=null)callback.onCustomViewHidden();
        systemBars(fullscreen);
    }
    void destroyWeb(Tab t){
        WebView v=t.web;if(v==null)return;t.web=null;
        if(v.getParent() instanceof ViewGroup)((ViewGroup)v.getParent()).removeView(v);
        v.stopLoading();v.setWebChromeClient(null);v.setWebViewClient(null);v.setDownloadListener(null);v.destroy();
    }
    boolean matchesAdHost(String host){
        if(host==null)return false;
        host=host.toLowerCase(Locale.ROOT);
        for(String d:new String[]{"doubleclick.net","googlesyndication.com","googleadservices.com","adnxs.com","scorecardresearch.com"})
            if(host.equals(d)||host.endsWith("."+d))return true;
        return false;
    }
    void download(String url,String ua,String disposition,String type){
        if(!Navigation.valid(url)){toast(tr("Only HTTPS downloads are supported","Sunt acceptate doar descărcările HTTPS"));return;}
        String file=URLUtil.guessFileName(url,disposition,type).replace('/','_').replace('\\','_')
                  .replaceAll("[\\p{Cntrl}\\p{Cf}]","_");
        if(file.isEmpty()||file.equals(".")||file.equals(".."))return;
        dialog().setTitle(tr("Download file?","Descarci fișierul?"))
            .setMessage(file+"\n"+Uri.parse(url).getHost()).setNegativeButton(cancel(),null)
            .setPositiveButton(tr("Download","Descarcă"),(d,n)->{
                try{
                    DownloadManager.Request r=new DownloadManager.Request(Uri.parse(url));
                    r.setTitle(file);if(type!=null)r.setMimeType(type);
                    if(ua!=null)r.addRequestHeader("User-Agent",ua);
                    String cookie=CookieManager.getInstance().getCookie(url);
                    if(cookie!=null)r.addRequestHeader("Cookie",cookie);
                    r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                    if(Build.VERSION.SDK_INT>=29)r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS,file);
                    else r.setDestinationInExternalFilesDir(this,Environment.DIRECTORY_DOWNLOADS,file);
                    ((DownloadManager)getSystemService(DOWNLOAD_SERVICE)).enqueue(r);
                    toast(tr("Download started","Descărcare pornită"));
                }catch(Exception e){toast(tr("Could not start download","Descărcarea nu a putut începe"));}
            }).show();
    }
    void downloads(){
        try{startActivity(new Intent(DownloadManager.ACTION_VIEW_DOWNLOADS));}
        catch(ActivityNotFoundException e){toast(tr("Open Files","Deschide aplicația Fișiere"));}
    }
    void remember(ArrayList<Entry> list,Entry item,String key) {
        if(!Navigation.valid(item.url))return;
        for(int i=list.size()-1;i>=0;i--)if(list.get(i).url.equals(item.url))list.remove(i);
        list.add(0,item);if(list.size()>100)list.remove(list.size()-1);
        save(key,list);
    }
    void save(String key,ArrayList<Entry> list) {
        JSONArray data=new JSONArray();
        for(Entry e:list)try{
            data.put(new JSONObject().put("title",e.title).put("url",e.url));
        }catch(JSONException ignored){}
        prefs.edit().putString(key,data.toString()).apply();
    }
    void restore(String key,ArrayList<Entry> list) {
        try{
            JSONArray data=new JSONArray(prefs.getString(key,"[]"));
            for(int i=0;i<Math.min(100,data.length());i++){
                JSONObject o=data.getJSONObject(i);String u=o.getString("url");
                if(Navigation.valid(u))list.add(new Entry(o.optString("title",u),u));
            }
        }catch(JSONException ignored){}
    }
    void bookmark(){
        if(current().home){addShortcut();return;}
        if(!Navigation.valid(current().url))return;
        remember(marks,new Entry(current().title,current().url),"marks");toast(tr("Bookmark saved","Marcaj salvat"));
    }
    void addShortcut(){
        LinearLayout c=col();c.setPadding(dp(20),dp(8),dp(20),0);
        EditText n=new EditText(this);n.setSingleLine();n.setHint(tr("Name","Nume"));c.addView(n);
        EditText link=new EditText(this);link.setHint("https://example.com");link.setSingleLine();
        link.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);c.addView(link);
        AlertDialog a=dialog().setTitle(tr("New shortcut","Scurtătură nouă")).setView(c)
            .setNegativeButton(cancel(),null).setPositiveButton(tr("Add","Adaugă"),null).show();
        a.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(v->{
            String raw=link.getText().toString().trim();
            if(!raw.contains("://"))raw="https://"+raw;
            String url=Navigation.resolve(raw,engine);
            if(!Navigation.valid(url)){link.setError(tr("Invalid URL","Adresă nevalidă"));return;}
            String name=n.getText().toString().trim();
            if(name.isEmpty())name=Uri.parse(url).getHost();
            remember(marks,new Entry(name,url),"marks");a.dismiss();if(current().home)render();
        });
    }
    void entries(boolean saved){
        ArrayList<Entry> data=saved?marks:history;
        String key=saved?"marks":"history",heading=saved?tr("Bookmarks","Marcaje"):tr("History","Istoric");
        ScrollView sc=new ScrollView(this);LinearLayout list=col();list.setPadding(dp(12),dp(8),dp(12),dp(8));sc.addView(list);
        AlertDialog.Builder builder=dialog().setTitle(heading).setView(sc).setNegativeButton(close(),null);
        if(saved)builder.setPositiveButton(tr("Add","Adaugă"),(d,i)->addShortcut());
        else builder.setPositiveButton(tr("Clear","Șterge"),(d,i)->clearHistory());
        AlertDialog d=builder.create();
        if(data.isEmpty())list.addView(text(tr("Nothing here yet.","Lista este goală."),16,look.muted));
        for(Entry e:new ArrayList<>(data)){
            LinearLayout r=row();TextView v=text(e.title+"\n"+e.url,15,look.ink);
            v.setMaxLines(3);v.setEllipsize(TextUtils.TruncateAt.END);v.setPadding(dp(8),dp(12),dp(8),dp(12));
            action(v,e.title,()->{d.dismiss();open(e.url);});r.addView(v,flex(WRAP));
            r.addView(icon("close",tr("Remove","Elimină"),()->{
                data.remove(e);save(key,data);d.dismiss();if(current().home)render();entries(saved);
            }),lp(dp(48),dp(48)));list.addView(r);
        }
        d.show();
    }
    void tabList(){
        ScrollView sc=new ScrollView(this);LinearLayout list=col();sc.addView(list);
        list.setPadding(dp(12),dp(6),dp(12),dp(6));
        AlertDialog d=dialog().setTitle(tr("Open tabs","File deschise")+" · "+tabs.size()+"/20").setView(sc)
                .setPositiveButton(tr("New tab","Filă nouă"),(a,b)->newTab(true))
                .setNeutralButton(tr("Reopen","Redeschide"),(a,b)->reopen())
                .setNegativeButton(close(),null).create();
        for(int i=0;i<tabs.size();i++){
            final int index=i;Tab t=tabs.get(i);
            LinearLayout r=row();TextView label=text(title(t),16,i==selected?look.control:look.ink);
            label.setMaxLines(2);label.setEllipsize(TextUtils.TruncateAt.END);
            label.setPadding(dp(10),dp(16),dp(6),dp(16));
            if(i==selected)label.setTypeface(Typeface.DEFAULT_BOLD);
            r.addView(label,flex(WRAP));action(label,title(t),()->{d.dismiss();switchTab(index);});
            r.addView(icon("close",tr("Close tab","Închide fila"),()->{
                d.dismiss();closeTab(index);if(tabs.size()>1)tabList();
            }),lp(dp(48),dp(48)));list.addView(r);
        }d.show();
    }
    void menu(){
        String[] names={tr("New tab","Filă nouă"),tr("Close tab","Închide fila"),tr("Reopen last tab","Redeschide ultima filă"),
           tr("Bookmarks","Marcaje"),tr("History","Istoric"),tr("Downloads","Descărcări"),customize(),toolsLabel(),gamingText(),
           compact?tr("Standard toolbar","Bară normală"):tr("Compact toolbar","Bară compactă"),
           tr("Full screen","Ecran complet"),tr("About","Despre Kaskader")};
        Runnable[] choices={()->newTab(true),()->closeTab(selected),this::reopen,()->entries(true),()->entries(false),
            this::downloads,this::settings,this::widgets,this::toggleGaming,this::toggleCompact,this::toggleFullscreen,this::about};
        dialog().setTitle("Kaskader 2.2").setItems(names,(d,i)->choices[i].run()).show();
    }
    void about(){
        dialog().setTitle("Kaskader Browser 2.2")
        .setMessage(tr("Android beta · Android System WebView\n\nGaming mode changes the look of the browser. Standard and Gaming each remember their own wallpaper.",
                       "Beta Android · Android System WebView\n\nModul Gaming schimbă aspectul browserului. Standard și Gaming păstrează fiecare propriul fundal."))
        .setPositiveButton("OK",null).show();
    }

    void settings(){
        ScrollView sc=new ScrollView(this);LinearLayout controls=col();
        controls.setPadding(dp(18),dp(6),dp(18),dp(5));sc.addView(controls);
        int[] chosen={gaming?gamingScene:standardScene};
        TextView label=text("",16,look.ink);label.setTypeface(Typeface.DEFAULT_BOLD);controls.addView(label);
        String prefix=gaming?tr("Gaming wallpaper","Fundal Gaming"):tr("Standard wallpaper","Fundal Standard");
        label.setText(prefix+" · "+Look.NAMES[chosen[0]]);
        FrameLayout[] previews=new FrameLayout[8];TextView[] titles=new TextView[8];
        Runnable select=()->{
            label.setText(prefix+" · "+Look.NAMES[chosen[0]]);
            for(int j=0;j<8;j++){
                boolean selected=j==chosen[0];
                previews[j].setBackground(look.box(selected?Look.HUES[j]:0x30999999,0,11,false));
                previews[j].setSelected(selected);
                titles[j].setTextColor(selected?look.control:look.ink);
                titles[j].setTypeface(selected?Typeface.DEFAULT_BOLD:Typeface.DEFAULT);
            }
        };
        int columns=getResources().getConfiguration().screenWidthDp<360?2:4;
        LinearLayout line=null;
        for(int i=0;i<8;i++){
            if(i%columns==0){line=row();controls.addView(line,lp(MATCH,WRAP));}
            int ix=i;LinearLayout cell=col();cell.setPadding(dp(2),dp(9),dp(2),dp(4));
            FrameLayout frame=new FrameLayout(this);previews[i]=frame;
            frame.setPadding(dp(4),dp(4),dp(4),dp(4));
            frame.addView(look.backdrop(this,i,true),new FrameLayout.LayoutParams(MATCH,MATCH));
            cell.addView(frame,lp(MATCH,dp(51)));
            titles[i]=text(Look.NAMES[i],13,look.ink);titles[i].setSingleLine();
            titles[i].setGravity(Gravity.CENTER);cell.addView(titles[i],lp(MATCH,dp(26)));
            action(cell,Look.NAMES[i],()->{chosen[0]=ix;select.run();});
            line.addView(cell,flex(WRAP));
        }
        select.run();
        TextView engineLabel=text(tr("Search engine","Motor de căutare"),15,look.muted);
        engineLabel.setPadding(0,dp(12),0,0);controls.addView(engineLabel);
        Spinner choice=new Spinner(dialog().getContext(),Spinner.MODE_DROPDOWN);
        ArrayAdapter<String> engines=new ArrayAdapter<>(choice.getContext(),android.R.layout.simple_spinner_item,Navigation.ENGINES);
        engines.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        choice.setAdapter(engines);choice.setSelection(Math.max(0,Arrays.asList(Navigation.ENGINES).indexOf(engine)));
        choice.setContentDescription(engineLabel.getText());controls.addView(choice,lp(MATCH,dp(48)));
        Switch night=option(controls,tr("Dark Standard toolbar","Bară Standard întunecată"),dark);
        Switch compactBar=option(controls,tr("Compact toolbar","Bară compactă"),compact);
        Switch ads=option(controls,tr("Basic ad filter","Filtru de reclame de bază"),blockAds);
        Switch romanian=option(controls,"Română",ro);
        TextView historyClear=text(tr("Clear history","Șterge istoricul"),16,look.control);
        TextView sitesClear=text(tr("Clear site data","Șterge datele site-urilor"),16,look.control);
        for(TextView v:new TextView[]{historyClear,sitesClear}){
            v.setGravity(Gravity.CENTER_VERTICAL);controls.addView(v,lp(MATCH,dp(49)));
        }
        historyClear.setOnClickListener(v->clearHistory());sitesClear.setOnClickListener(v->clearData());
        dialog().setTitle(customize()).setView(sc).setNegativeButton(cancel(),null)
          .setPositiveButton(tr("Save","Salvează"),(d,n)->{
              if(gaming)gamingScene=chosen[0];else standardScene=chosen[0];
              boolean refresh=blockAds!=ads.isChecked();
              dark=night.isChecked();compact=compactBar.isChecked();ro=romanian.isChecked();blockAds=ads.isChecked();
              engine=Navigation.ENGINES[choice.getSelectedItemPosition()];
              prefs.edit().putInt("theme",standardScene).putInt("gameTheme",gamingScene)
                .putString("engine",engine).putBoolean("dark",dark).putBoolean("compact",compact)
                .putBoolean("ro",ro).putBoolean("blockAds",blockAds).apply();
              chrome();
              if(refresh&&!current().home)reload();
          }).show();
    }
    Switch option(LinearLayout box,String name,boolean value) {
        Switch s=new Switch(dialog().getContext());s.setText(name);s.setChecked(value);s.setTextSize(15);
        s.setTextColor(look.ink);s.setSwitchPadding(dp(10));s.setMinHeight(dp(49));box.addView(s,lp(MATCH,WRAP));return s;
    }
    void clearHistory(){
        dialog().setTitle(tr("Clear local history?","Ștergi istoricul local?")).setNegativeButton(cancel(),null)
          .setPositiveButton(tr("Clear","Șterge"),(d,i)->{
            history.clear();save("history",history);lastClosed="";prefs.edit().remove("lastClosed").apply();
            for(Tab t:tabs)if(t.web!=null)t.web.clearHistory();
            toast(tr("History cleared","Istoric șters"));
          }).show();
    }
    void clearData(){
        dialog().setTitle(tr("Clear site data?","Ștergi datele site-urilor?"))
          .setMessage(tr("This signs you out of websites. Bookmarks stay on this phone.",
                         "Te vei deconecta de pe site-uri. Marcajele rămân pe telefon."))
          .setNegativeButton(cancel(),null).setPositiveButton(tr("Clear","Șterge"),(d,i)->{
            CookieManager.getInstance().removeAllCookies(ok->CookieManager.getInstance().flush());
            WebStorage.getInstance().deleteAllData();
            for(Tab t:tabs)if(t.web!=null)t.web.clearCache(true);
            toast(tr("Site data cleared","Datele site-urilor au fost șterse"));
          }).show();
    }
    void widgets(){
        Runnable[] items={this::note,this::calendar,this::focus,this::settings};
        dialog().setTitle(toolsLabel()).setItems(new String[]{tr("Note","Notiță"),"Calendar",tr("Focus","Concentrare"),customize()},
              (d,n)->items[n].run()).show();
    }
    void note(){
        EditText entry=new EditText(dialog().getContext());
        entry.setHint(tr("Write a note…","Scrie o notiță…"));entry.setGravity(Gravity.TOP);
        entry.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        entry.setMinLines(4);entry.setMaxLines(10);entry.setText(prefs.getString("note",""));
        LinearLayout box=col();box.setPadding(dp(18),dp(8),dp(18),0);box.addView(entry,lp(MATCH,WRAP));
        dialog().setTitle(tr("Personal note","Notiță personală")).setView(box)
            .setNegativeButton(cancel(),null).setPositiveButton(tr("Save","Salvează"),(d,i)->{
                prefs.edit().putString("note",entry.getText().toString()).apply();toast(tr("Note saved","Notiță salvată"));
            }).show();
    }
    void calendar(){
        java.util.Calendar now=java.util.Calendar.getInstance();
        new DatePickerDialog(this,(v,y,m,day)->toast(String.format(Locale.ROOT,"%02d.%02d.%04d",day,m+1,y)),
                now.get(java.util.Calendar.YEAR),now.get(java.util.Calendar.MONTH),now.get(java.util.Calendar.DAY_OF_MONTH)).show();
    }
    void focus(){
        TextView timer=text("25:00",44,look.ink);timer.setGravity(Gravity.CENTER);timer.setTypeface(Typeface.DEFAULT_BOLD);
        timer.setPadding(0,dp(20),0,dp(20));
        AlertDialog d=dialog().setTitle(tr("Focus","Concentrare")).setView(timer)
          .setPositiveButton(tr("Start 25 min","Pornește 25 min"),(a,b)->{
            focusUntil=System.currentTimeMillis()+25*60*1000L;prefs.edit().putLong("focusUntil",focusUntil).apply();focus();
          }).setNeutralButton(tr("Reset","Resetează"),(a,b)->{
            focusUntil=0;prefs.edit().remove("focusUntil").apply();focus();
          }).setNegativeButton(close(),null).create();
        long remain=focusUntil-System.currentTimeMillis();
        if(focusUntil!=0&&remain<=0)timer.setText(tr("Complete","Finalizat"));
        else if(remain>0){
            CountDownTimer tick=new CountDownTimer(remain,1000){
                @Override public void onTick(long ms){long sec=(ms+999)/1000;timer.setText(String.format(Locale.ROOT,"%02d:%02d",sec/60,sec%60));}
                @Override public void onFinish(){timer.setText(tr("Complete","Finalizat"));}
            };
            tick.start();d.setOnDismissListener(x->tick.cancel());
        }
        d.show();
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e){
        if(e.getAction()==KeyEvent.ACTION_DOWN && e.getRepeatCount()==0 && video==null){
            int code=e.getKeyCode();
            if(code==KeyEvent.KEYCODE_F11){toggleFullscreen();return true;}
            if(code==KeyEvent.KEYCODE_ESCAPE&&fullscreen){toggleFullscreen();return true;}
            if(e.isCtrlPressed()&&!e.isAltPressed()){
                if(e.isShiftPressed()){
                    if(code==KeyEvent.KEYCODE_G){toggleGaming();return true;}
                    if(code==KeyEvent.KEYCODE_M){toggleCompact();return true;}
                    if(code==KeyEvent.KEYCODE_T){reopen();return true;}
                }else switch(code){
                    case KeyEvent.KEYCODE_T:newTab(true);return true;
                    case KeyEvent.KEYCODE_W:closeTab(selected);return true;
                    case KeyEvent.KEYCODE_J:downloads();return true;
                    case KeyEvent.KEYCODE_D:bookmark();return true;
                    case KeyEvent.KEYCODE_R:reload();return true;
                    case KeyEvent.KEYCODE_L:
                        if(fullscreen)toggleFullscreen();address.requestFocus();address.selectAll();return true;
                }
            }
        }
        return super.dispatchKeyEvent(e);
    }
    @Override public void onBackPressed(){
        if(video!=null)endVideo();
        else if(fullscreen)toggleFullscreen();
        else if(!current().home)browserBack();
        else if(tabs.size()>1)closeTab(selected);
        else super.onBackPressed();
    }
    @Override public void onConfigurationChanged(Configuration config){
        super.onConfigurationChanged(config);
        if(video==null)chrome();
    }
    @Override protected void onPause(){
        if(!tabs.isEmpty()&&current().web!=null)current().web.onPause();
        super.onPause();
    }
    @Override protected void onResume(){
        super.onResume();
        if(!tabs.isEmpty()&&!current().home&&current().web!=null)current().web.onResume();
    }
    @Override protected void onDestroy(){
        endVideo();if(content!=null)content.removeAllViews();
        for(Tab t:tabs)destroyWeb(t);tabs.clear();super.onDestroy();
    }
}
