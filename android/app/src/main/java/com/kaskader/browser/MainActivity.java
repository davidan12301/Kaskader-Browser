package com.kaskader.browser;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.*;
import android.webkit.*;
import android.widget.*;
import org.json.*;
import java.util.ArrayList;

public class MainActivity extends Activity {
    private final ArrayList<Tab> tabs = new ArrayList<>();
    private final ArrayList<Entry> history = new ArrayList<>(), marks = new ArrayList<>();
    private android.content.SharedPreferences prefs;
    private int selected, bg, panel, ink, muted, accent;
    private boolean dark;
    private volatile boolean blockAds;
    private int theme;
    private String lastClosed="";
    private long focusUntil;
    private final String[] themes={"Ocean","Amurg","Pădure","Gheață","Cobalt","Nisip","Grafit"};
    private String engine;
    private LinearLayout root;
    private FrameLayout content;
    private EditText address;
    private TextView count;
    private ProgressBar progress;
    private static class Entry {
        String title,url;
        Entry(String t,String u){title=t;url=u;}
    }
    private static class Tab {
        WebView web; String title="Filă nouă",url=""; boolean home=true;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs=getSharedPreferences("kaskader",MODE_PRIVATE);
        dark=prefs.getBoolean("dark",true); theme=prefs.getInt("theme",0); if(theme<0||theme>=themes.length)theme=0; blockAds=prefs.getBoolean("blockAds",true); focusUntil=prefs.getLong("focusUntil",0); lastClosed=prefs.getString("lastClosed","");
        engine=prefs.getString("engine","Google");
        restore("history",history);restore("marks",marks);
        newTab(false); chrome();
    }
    private int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private int color(String s){return Color.parseColor(s);}
    private void colors(){
        bg=color(dark?"#0B1220":"#EDF5F5");panel=color(dark?"#233747":"#FFFFFF");
        ink=color(dark?"#F0F8FA":"#19303A"); muted=color(dark?"#AAC0CB":"#536F79");accent=color(dark?"#76E1C7":"#087F79");
        getWindow().setStatusBarColor(bg);getWindow().setNavigationBarColor(bg);
        int flags=dark?0:View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
        if(!dark&&Build.VERSION.SDK_INT>=26) flags|=View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        getWindow().getDecorView().setSystemUiVisibility(flags);
    }
    private GradientDrawable box(int c,int r){GradientDrawable d=new GradientDrawable();d.setColor(c);d.setCornerRadius(dp(r));return d;}
    private TextView text(String s,int size,int c){TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(c);return v;}
    private LinearLayout col(){LinearLayout l=new LinearLayout(this);l.setOrientation(1);return l;}
    private LinearLayout row(){LinearLayout l=new LinearLayout(this);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    private TextView btn(String s,String desc,Runnable action){TextView v=text(s,22,ink);v.setGravity(Gravity.CENTER);v.setContentDescription(desc);v.setBackground(box(panel,14));v.setOnClickListener(w->action.run());return v;}
    private void fixed(LinearLayout r,TextView v,int width){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(dp(width),dp(48));p.setMargins(dp(3),0,dp(3),0);r.addView(v,p);}
    private TextView nav(LinearLayout r,String s,String desc,Runnable action){TextView v=btn(s,desc,action);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(48),1);p.setMargins(dp(3),0,dp(3),0);r.addView(v,p);return v;}
    private AlertDialog.Builder dialog(){return new AlertDialog.Builder(this,dark?android.R.style.Theme_Material_Dialog_Alert:android.R.style.Theme_Material_Light_Dialog_Alert);}
    private Tab current(){return tabs.get(selected);}
    private boolean active(Tab t){return content!=null&&!tabs.isEmpty()&&current()==t;}
    private void chrome(){
        colors();if(content!=null)content.removeAllViews();root=col();root.setBackgroundColor(bg);
        LinearLayout bar=row();bar.setPadding(dp(8),dp(8),dp(8),dp(8));
        TextView k=btn("K","Acasă",()->homeNow());k.setTextColor(accent);k.setTypeface(Typeface.DEFAULT,Typeface.BOLD);fixed(bar,k,42);
        address=new EditText(this);address.setSingleLine(true);address.setTextSize(15);address.setTextColor(ink);address.setHintTextColor(muted);address.setHint("Caută sau introdu adresa");address.setSelectAllOnFocus(true);address.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);address.setImeOptions(EditorInfo.IME_ACTION_GO);address.setPadding(dp(12),0,dp(12),0);address.setBackground(box(panel,16));
        bar.addView(address,new LinearLayout.LayoutParams(0,dp(48),1));fixed(bar,btn("↵","Navighează",()->submit(address.getText().toString())),42);
        address.setOnEditorActionListener((v,a,e)->{if(a==EditorInfo.IME_ACTION_GO||a==EditorInfo.IME_ACTION_DONE){submit(address.getText().toString());return true;}return false;});root.addView(bar);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(100);progress.setVisibility(View.INVISIBLE);root.addView(progress,new LinearLayout.LayoutParams(-1,dp(3)));
        content=new FrameLayout(this);root.addView(content,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout bottom=row();bottom.setPadding(dp(8),dp(8),dp(8),dp(8));
        nav(bottom,"‹","Înapoi",()->back());nav(bottom,"›","Înainte",()->{if(!current().home&&current().web.canGoForward())current().web.goForward();});nav(bottom,"⌂","Acasă",()->homeNow());nav(bottom,"↻","Reîncarcă",()->{if(current().home)render();else current().web.reload();});count=nav(bottom,"1","File",()->tabList());nav(bottom,"⋮","Meniu",()->menu());root.addView(bottom);setContentView(root);root.setFocusableInTouchMode(true);root.requestFocus();render();
    }
    private void newTab(boolean show){
        if(tabs.size()>=20){toast("Maximum 20 de file");return;}
        Tab t=new Tab();t.web=new WebView(this);WebView w=t.web;WebSettings s=w.getSettings();
        s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);s.setJavaScriptCanOpenWindowsAutomatically(false);s.setUseWideViewPort(true);s.setLoadWithOverviewMode(true);s.setBuiltInZoomControls(true);s.setDisplayZoomControls(false);
        if(Build.VERSION.SDK_INT>=26)s.setSafeBrowsingEnabled(true);CookieManager.getInstance().setAcceptThirdPartyCookies(w,false);
        w.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req){return !https(req.getUrl().toString());}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest req){String h=req.getUrl().getHost();if(blockAds&&!req.isForMainFrame()&&matchesAdHost(h))return new WebResourceResponse("text/plain","UTF-8",new java.io.ByteArrayInputStream(new byte[0]));return super.shouldInterceptRequest(v,req);}
            @Override public void onPageStarted(WebView v,String url,Bitmap icon){t.url=url;if(active(t)&&!t.home){if(!address.hasFocus())address.setText(url);progress.setProgress(0);progress.setVisibility(View.VISIBLE);}}
            @Override public void onPageFinished(WebView v,String url){if(!https(url))return;t.url=url;String name=v.getTitle();t.title=name==null||name.isEmpty()?url:name;if(!t.home)remember(history,new Entry(t.title,url),"history");if(active(t)&&!t.home){if(!address.hasFocus())address.setText(url);progress.setVisibility(View.INVISIBLE);}}
        });
        w.setWebChromeClient(new WebChromeClient(){@Override public void onReceivedTitle(WebView v,String title){if(title!=null&&!title.isEmpty())t.title=title;}@Override public void onProgressChanged(WebView v,int p){if(active(t)&&!t.home){progress.setProgress(p);progress.setVisibility(p<100?View.VISIBLE:View.INVISIBLE);}}});
        w.setDownloadListener((u,ua,cd,m,len)->download(u,ua,cd,m));tabs.add(t);selected=tabs.size()-1;if(show)render();
    }
    private boolean https(String u){Uri a=Uri.parse(u);return "https".equalsIgnoreCase(a.getScheme())&&a.getHost()!=null;}
    private void unkeyboard(){((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(address.getWindowToken(),0);address.clearFocus();root.setFocusableInTouchMode(true);root.requestFocus();}
    private void submit(String x){x=x.trim();if(x.isEmpty())return;String u;if(x.contains("://")){u=x;}else if(!x.contains(" ")&&x.contains(".")){u="https://"+x;}else{String base=engine.equals("DuckDuckGo")?"https://duckduckgo.com/?q=":engine.equals("Bing")?"https://www.bing.com/search?q=":"https://www.google.com/search?q=";u=base+Uri.encode(x);}if(!https(u)){toast("Introdu o adresă HTTPS validă");return;}unkeyboard();open(u);}
    private void open(String u){if(!https(u))return;Tab t=current();t.home=false;t.url=u;t.title=u;render();t.web.loadUrl(u);}
    private void homeNow(){unkeyboard();current().home=true;render();}
    private void render(){if(content==null||tabs.isEmpty())return;content.removeAllViews();Tab t=current();if(t.home){content.addView(home(),new FrameLayout.LayoutParams(-1,-1));address.setText("");progress.setVisibility(View.INVISIBLE);}else{if(t.web.getParent() instanceof ViewGroup)((ViewGroup)t.web.getParent()).removeView(t.web);content.addView(t.web,new FrameLayout.LayoutParams(-1,-1));address.setText(t.url);address.setSelection(0);progress.setVisibility(View.INVISIBLE);}count.setText(String.valueOf(tabs.size()));count.setContentDescription(tabs.size()+" file deschise");}
    private View home(){
        ScrollView sc=new ScrollView(this);sc.setFillViewport(true);
        int[][] palettes={{color("#0B1220"),color("#153B46"),color("#10233C")},{color("#21152E"),color("#563553"),color("#271D38")},{color("#112921"),color("#1D4B35"),color("#132A29")},{color("#172F48"),color("#366080"),color("#10273D")},{color("#141D46"),color("#253D89"),color("#16172F")},{color("#34251E"),color("#775238"),color("#302B28")},{color("#161A22"),color("#465161"),color("#121820")}};int[] palette=dark?palettes[theme]:new int[]{color("#DCEDEB"),color("#F4F9F9"),color("#D9EBF2")};sc.setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR,palette));
        LinearLayout p=col();p.setPadding(dp(24),dp(36),dp(24),dp(28));p.setGravity(Gravity.CENTER_HORIZONTAL);sc.addView(p,new ScrollView.LayoutParams(-1,-2));
        TextView logo=text("K",42,dark?color("#112D34"):Color.WHITE);logo.setGravity(Gravity.CENTER);logo.setTypeface(Typeface.DEFAULT,Typeface.BOLD);logo.setBackground(box(accent,24));p.addView(logo,new LinearLayout.LayoutParams(dp(82),dp(82)));
        TextView name=text("KASKADER",32,ink);name.setTypeface(Typeface.DEFAULT,Typeface.BOLD);name.setLetterSpacing(.12f);name.setGravity(Gravity.CENTER);LinearLayout.LayoutParams np=new LinearLayout.LayoutParams(-1,-2);np.topMargin=dp(14);p.addView(name,np);
        TextView search=text("Caută pe internet",17,muted);search.setGravity(Gravity.CENTER_VERTICAL);search.setPadding(dp(20),0,dp(18),0);search.setBackground(box(panel,18));LinearLayout.LayoutParams sp=new LinearLayout.LayoutParams(-1,dp(58));sp.setMargins(0,dp(27),0,dp(26));p.addView(search,sp);search.setOnClickListener(v->{address.requestFocus();((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).showSoftInput(address,InputMethodManager.SHOW_IMPLICIT);});
        TextView apps = btn("Aplicații Kaskader", "Aplicații Kaskader", this::launcher);
        apps.setTextSize(16);
        apps.setTextColor(accent);
        LinearLayout.LayoutParams launch = new LinearLayout.LayoutParams(-1, dp(48));
        launch.bottomMargin = dp(16);
        p.addView(apps, launch);
        TextView header=text("Acces rapid",18,ink);header.setTypeface(Typeface.DEFAULT,Typeface.BOLD);p.addView(header,new LinearLayout.LayoutParams(-1,-2));
        ArrayList<Entry> quick=new ArrayList<>();if(marks.isEmpty()){quick.add(new Entry("Google","https://www.google.com"));quick.add(new Entry("YouTube","https://www.youtube.com"));quick.add(new Entry("GitHub","https://github.com"));}else quick.addAll(marks.subList(0,Math.min(marks.size(),8)));
        for(int i=0;i<quick.size();i+=2){LinearLayout r=row();LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.topMargin=dp(9);p.addView(r,rp);for(int j=i;j<Math.min(i+2,quick.size());j++){Entry e=quick.get(j);TextView b=text(e.title,15,ink);b.setGravity(Gravity.CENTER);b.setMaxLines(1);b.setBackground(box(panel,14));LinearLayout.LayoutParams bp=new LinearLayout.LayoutParams(0,dp(54),1);bp.setMargins(dp(3),0,dp(3),0);r.addView(b,bp);b.setOnClickListener(v->open(e.url));b.setOnLongClickListener(v->{entries(true);return true;});}if(i+1>=quick.size())r.addView(new View(this),new LinearLayout.LayoutParams(0,1,1));}
        TextView add=text("+ Adaugă scurtătură",16,accent);add.setGravity(Gravity.CENTER);add.setPadding(0,dp(14),0,dp(14));p.addView(add,new LinearLayout.LayoutParams(-1,-2));add.setOnClickListener(v->addShortcut());
        TextClock clock=new TextClock(this);clock.setFormat12Hour("HH:mm");clock.setFormat24Hour("HH:mm");clock.setTextSize(32);clock.setTextColor(ink);clock.setGravity(Gravity.CENTER);LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(-1,-2);cp.topMargin=dp(28);p.addView(clock,cp);clock.setContentDescription("Ceas și instrumente");clock.setOnClickListener(v->widgets());
        LinearLayout tools=row();LinearLayout.LayoutParams tp=new LinearLayout.LayoutParams(-1,dp(54));tp.topMargin=dp(12);p.addView(tools,tp);nav(tools,"◷","Cronometru",()->focus());nav(tools,"▤","Notițe",()->note());nav(tools,"▦","Calendar",()->calendar());nav(tools,"⚙","Personalizează",()->settings());
        return sc;
    }
    private void addShortcut(){LinearLayout c=col();c.setPadding(dp(20),dp(8),dp(20),0);EditText n=new EditText(this);n.setHint("Nume");c.addView(n);EditText u=new EditText(this);u.setHint("https://site.com");u.setSingleLine(true);c.addView(u);dialog().setTitle("Scurtătură nouă").setView(c).setNegativeButton("Anulează",null).setPositiveButton("Adaugă",(d,w)->{String url=u.getText().toString().trim();if(!url.contains("://"))url="https://"+url;if(!https(url)){toast("Adresă nevalidă");return;}String title=n.getText().toString().trim();if(title.isEmpty())title=Uri.parse(url).getHost();remember(marks,new Entry(title,url),"marks");if(current().home)render();}).show();}
    private void tabList(){ScrollView s=new ScrollView(this);LinearLayout l=col();l.setPadding(dp(12),dp(8),dp(12),dp(8));s.addView(l);AlertDialog d=dialog().setTitle("File deschise").setView(s).setPositiveButton("+ Filă nouă",(a,b)->{unkeyboard();newTab(true);}).setNegativeButton("Închide",null).create();for(int i=0;i<tabs.size();i++){final int ix=i;Tab t=tabs.get(i);LinearLayout r=row();TextView n=text((i==selected?"●  ":"")+(t.home?"Filă nouă":t.title),16,ink);n.setMaxLines(2);n.setPadding(dp(8),dp(12),dp(8),dp(12));r.addView(n,new LinearLayout.LayoutParams(0,-2,1));n.setOnClickListener(v->{d.dismiss();unkeyboard();selected=ix;render();});fixed(r,btn("×","Închide fila",()->{d.dismiss();closeTab(ix);tabList();}),42);l.addView(r);}d.show();}
    private void closeTab(int i){Tab t=tabs.remove(i);if(!t.home&&https(t.url)){lastClosed=t.url;prefs.edit().putString("lastClosed",lastClosed).apply();}if(t.web.getParent() instanceof ViewGroup)((ViewGroup)t.web.getParent()).removeView(t.web);t.web.stopLoading();t.web.destroy();if(tabs.isEmpty()){newTab(false);selected=0;}else if(i<selected)selected--;else selected=Math.min(selected,tabs.size()-1);render();}
    private void launcher() {
        String[] names = {"Hub", "Kaskader ID", "Browser", "Chat", "Mail", "Drive", "Shorts", "Market", "Marketplace", "AI"};
        String[] paths = {"/", "/id/", "/apps/browser/", "/apps/chat/", "/apps/mail/",
                          "/apps/drive/", "/apps/shorts/", "/market/", "/apps/market/", "/apps/ai/"};
        ScrollView scroll = new ScrollView(this);
        LinearLayout grid = col();
        grid.setPadding(dp(12), dp(12), dp(12), dp(12));
        scroll.addView(grid);
        grid.addView(text("Server local · " + ID_ORIGIN, 13, muted));
        AlertDialog sheet = dialog().setTitle("Aplicații Kaskader").setView(scroll)
            .setNegativeButton("Închide", null).create();
        for (int i = 0; i < names.length; i += 2) {
            LinearLayout line = row();
            grid.addView(line);
            for (int j = i; j < Math.min(i + 2, names.length); j++) {
                final int index = j;
                TextView tile = btn(names[j], names[j], () -> {
                    if (tabs.size() >= 20) { toast("Maximum 20 de file"); return; }
                    sheet.dismiss();
                    unkeyboard();
                    newTab(false);
                    open(ID_ORIGIN + paths[index]);
                });
                tile.setTextSize(16);
                tile.setMinHeight(dp(58));
                tile.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
                if (j == 0) { tile.setBackground(box(accent, 14)); tile.setTextColor(bg); }
                LinearLayout.LayoutParams cell = new LinearLayout.LayoutParams(0, -2, 1);
                cell.setMargins(dp(4), dp(6), dp(4), dp(2));
                line.addView(tile, cell);
            }
        }
        sheet.show();
    }

    private void menu(){String[] items={"Filă nouă","Adaugă la marcaje","Marcaje","Istoric","Descărcări","Setări","Despre Kaskader","Redeschide ultima filă","Instrumente","Kaskader ID · Marcaje","Sincronizează marcajele","Aplicații Kaskader"};dialog().setTitle("Kaskader").setItems(items,(d,i)->{switch(i){case 0:unkeyboard();newTab(true);break;case 1:if(current().home)addShortcut();else{remember(marks,new Entry(current().title,current().url),"marks");toast("Marcaj salvat");}break;case 2:entries(true);break;case 3:entries(false);break;case 4:downloads();break;case 5:settings();break;case 6:dialog().setTitle("Kaskader 2.1").setMessage("Browser experimental Android, bazat pe Android WebView. Versiune de test.").setPositiveButton("OK",null).show();break;case 7:reopen();break;case 8:widgets();break;case 9:open(ID_ORIGIN+"/apps/browser/");break;case 10:syncBookmarks();break;case 11:launcher();break;}}).show();}
    private void entries(boolean saved){ArrayList<Entry> data=saved?marks:history;String key=saved?"marks":"history",heading=saved?"Marcaje":"Istoric";if(data.isEmpty()){dialog().setTitle(heading).setMessage("Lista este goală.").setPositiveButton("OK",null).show();return;}ScrollView sc=new ScrollView(this);LinearLayout list=col();list.setPadding(dp(12),dp(8),dp(12),dp(8));sc.addView(list);AlertDialog d=dialog().setTitle(heading).setView(sc).setNegativeButton("Închide",null).create();for(Entry e:new ArrayList<>(data)){LinearLayout r=row();TextView v=text(e.title+"\n"+e.url,14,ink);v.setMaxLines(3);v.setPadding(dp(8),dp(10),dp(8),dp(10));r.addView(v,new LinearLayout.LayoutParams(0,-2,1));v.setOnClickListener(a->{d.dismiss();open(e.url);});fixed(r,btn("×","Elimină",()->{data.remove(e);save(key,data);d.dismiss();if(current().home)render();entries(saved);}),42);list.addView(r);}d.show();}
    private void settings(){dialog().setTitle("Setări").setItems(new String[]{dark?"Temă: întunecată":"Temă: luminoasă","Fundal: "+themes[theme],"Motor de căutare: "+engine,"Șterge istoricul","Șterge datele site-urilor",blockAds?"Filtrare reclame: activată":"Filtrare reclame: dezactivată"},(d,i)->{if(i==0){dark=!dark;prefs.edit().putBoolean("dark",dark).apply();chrome();}else if(i==1){dialog().setTitle("Fundal personalizat").setSingleChoiceItems(themes,theme,(a,b)->{theme=b;dark=true;prefs.edit().putInt("theme",b).putBoolean("dark",true).apply();a.dismiss();chrome();}).setNegativeButton("Anulează",null).show();}else if(i==2){String[] names={"Google","DuckDuckGo","Bing"};dialog().setTitle("Motor de căutare").setItems(names,(a,b)->{engine=names[b];prefs.edit().putString("engine",engine).apply();toast(engine);}).show();}else if(i==3)dialog().setTitle("Ștergi istoricul?").setNegativeButton("Anulează",null).setPositiveButton("Șterge",(a,b)->{history.clear();save("history",history);for(Tab t:tabs)t.web.clearHistory();}).show();else if(i==5){blockAds=!blockAds;prefs.edit().putBoolean("blockAds",blockAds).apply();toast(blockAds?"Filtru de bază activat":"Filtru oprit");if(!current().home)current().web.reload();}else dialog().setTitle("Ștergi datele site-urilor?").setMessage("Te vei deconecta de pe site-uri. Marcajele rămân.").setNegativeButton("Anulează",null).setPositiveButton("Șterge",(a,b)->{CookieManager.getInstance().removeAllCookies(ok->CookieManager.getInstance().flush());WebStorage.getInstance().deleteAllData();for(Tab t:tabs)t.web.clearCache(true);toast("Date șterse");}).show();}).show();}
    private void remember(ArrayList<Entry> l,Entry e,String key){if(!https(e.url))return;for(int i=l.size()-1;i>=0;i--)if(l.get(i).url.equals(e.url))l.remove(i);l.add(0,e);if(l.size()>100)l.remove(l.size()-1);save(key,l);}
    private void save(String key,ArrayList<Entry> l){JSONArray a=new JSONArray();for(Entry e:l)try{JSONObject o=new JSONObject();o.put("title",e.title);o.put("url",e.url);a.put(o);}catch(Exception ignored){}prefs.edit().putString(key,a.toString()).apply();}
    private void restore(String key,ArrayList<Entry> l){try{JSONArray a=new JSONArray(prefs.getString(key,"[]"));for(int i=0;i<Math.min(a.length(),100);i++){JSONObject o=a.getJSONObject(i);String u=o.getString("url");if(https(u))l.add(new Entry(o.optString("title",u),u));}}catch(Exception ignored){}}
    private void download(String u,String ua,String cd,String mime){if(!https(u)){toast("Tip de descărcare neacceptat");return;}String name=URLUtil.guessFileName(u,cd,mime).replace('/','_').replace((char)92,'_');dialog().setTitle("Descarci fișierul?").setMessage(name).setNegativeButton("Anulează",null).setPositiveButton("Descarcă",(d,w)->{try{DownloadManager.Request req=new DownloadManager.Request(Uri.parse(u));req.setTitle(name);if(mime!=null)req.setMimeType(mime);if(ua!=null)req.addRequestHeader("User-Agent",ua);String cookie=CookieManager.getInstance().getCookie(u);if(cookie!=null)req.addRequestHeader("Cookie",cookie);req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);if(Build.VERSION.SDK_INT>=29)req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS,name);else req.setDestinationInExternalFilesDir(this,Environment.DIRECTORY_DOWNLOADS,name);((DownloadManager)getSystemService(DOWNLOAD_SERVICE)).enqueue(req);toast("Descărcare pornită");}catch(Exception e){toast("Descărcarea nu a putut începe");}}).show();}
    private void downloads(){try{startActivity(new Intent(DownloadManager.ACTION_VIEW_DOWNLOADS));}catch(ActivityNotFoundException e){toast("Deschide aplicația Fișiere");}}
    private boolean matchesAdHost(String host){if(host==null)return false;host=host.toLowerCase(java.util.Locale.ROOT);String[] domains={"doubleclick.net","googlesyndication.com","googleadservices.com","adnxs.com","scorecardresearch.com"};for(String d:domains)if(host.equals(d)||host.endsWith("."+d))return true;return false;}
    private void reopen(){if(!https(lastClosed)){toast("Nicio filă închisă");return;}if(tabs.size()>=20){toast("Maximum 20 de file");return;}String u=lastClosed;lastClosed="";prefs.edit().remove("lastClosed").apply();newTab(true);open(u);}
    private void widgets(){dialog().setTitle("Instrumente Kaskader").setItems(new String[]{"Cronometru de concentrare","Notiță personală","Calendar","Personalizare"},(d,i)->{switch(i){case 0:focus();break;case 1:note();break;case 2:calendar();break;case 3:settings();break;}}).show();}
    private void note(){EditText entry=new EditText(this);entry.setHint("Scrie o notiță...");entry.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);entry.setMinLines(5);entry.setText(prefs.getString("note",""));LinearLayout c=col();c.setPadding(dp(18),dp(8),dp(18),0);c.addView(entry,new LinearLayout.LayoutParams(-1,-2));dialog().setTitle("Notiță personală").setView(c).setNegativeButton("Anulează",null).setPositiveButton("Salvează",(a,b)->{prefs.edit().putString("note",entry.getText().toString()).apply();toast("Notiță salvată");}).show();}
    private void calendar(){java.util.Calendar c=java.util.Calendar.getInstance();DatePickerDialog d=new DatePickerDialog(this,(v,y,m,day)->{toast(String.format(java.util.Locale.ROOT,"%02d.%02d.%04d",day,m+1,y));},c.get(java.util.Calendar.YEAR),c.get(java.util.Calendar.MONTH),c.get(java.util.Calendar.DAY_OF_MONTH));d.setTitle("Calendar");d.show();}
    private void focus(){LinearLayout c=col();c.setPadding(dp(20),dp(12),dp(20),dp(12));TextView timer=text("25:00",42,ink);timer.setGravity(Gravity.CENTER);c.addView(timer,new LinearLayout.LayoutParams(-1,dp(80)));TextView duration=text("Sesiune de concentrare • 25 min",15,muted);duration.setGravity(Gravity.CENTER);c.addView(duration);AlertDialog d=dialog().setTitle("Concentrare").setView(c).setPositiveButton("Pornește 25 min",(a,b)->{focusUntil=System.currentTimeMillis()+25*60*1000L;prefs.edit().putLong("focusUntil",focusUntil).apply();focus();}).setNeutralButton("Resetează",(a,b)->{focusUntil=0;prefs.edit().remove("focusUntil").apply();focus();}).setNegativeButton("Închide",null).create();long remain=focusUntil-System.currentTimeMillis();if(focusUntil!=0&&remain<=0)timer.setText("Finalizat");else if(remain>0){CountDownTimer tick=new CountDownTimer(remain,1000){public void onTick(long ms){long sec=(ms+999)/1000;timer.setText(String.format(java.util.Locale.ROOT,"%02d:%02d",sec/60,sec%60));}public void onFinish(){timer.setText("Finalizat");}};tick.start();d.setOnDismissListener(x->tick.cancel());}d.show();}
    private void toast(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    private void back(){Tab t=current();if(!t.home&&t.web.canGoBack())t.web.goBack();else if(!t.home)homeNow();else if(tabs.size()>1)closeTab(selected);else super.onBackPressed();}
    @Override public void onBackPressed(){back();}
    @Override protected void onDestroy(){if(content!=null)content.removeAllViews();for(Tab t:tabs)t.web.destroy();tabs.clear();super.onDestroy();}

    private static final String ID_ORIGIN = "https://localhost:8443";
    private boolean syncing;

    private void syncBookmarks() {
        if (syncing) return;
        EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        dialog().setTitle("Kaskader ID").setView(input)
            .setMessage("Introdu codul din Kaskader ID · Marcaje. Toate adresele locale, inclusiv parametrii lor, vor fi trimise la "
                + ID_ORIGIN + ". Marcajele contului rămân pe dispozitiv după deconectare.")
            .setNegativeButton("Anulează", null)
            .setPositiveButton("Combină marcajele", (d, w) -> {
                String code = input.getText().toString().trim();
                if (!code.matches("[A-Za-z0-9_-]{32}")) { toast("Cod invalid"); return; }
                ArrayList<Entry> original = new ArrayList<>(marks);
                JSONArray urls = new JSONArray();
                for (Entry entry : original) urls.put(entry.url);
                syncing = true;
                new Thread(() -> transfer(code, original, urls)).start();
            }).show();
    }

    private void transfer(String code, ArrayList<Entry> original, JSONArray urls) {
        javax.net.ssl.HttpsURLConnection connection = null;
        try {
            connection = (javax.net.ssl.HttpsURLConnection)
                new java.net.URL(ID_ORIGIN + "/sync/merge/").openConnection();
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(10000);
            connection.setReadTimeout(15000);
            connection.setDoOutput(true);
            connection.setRequestMethod("POST");
            connection.setRequestProperty("Content-Type", "application/json");
            connection.setRequestProperty("Authorization", "Bearer " + code);
            try (java.io.OutputStream out = connection.getOutputStream()) {
                out.write(urls.toString().getBytes("UTF-8"));
            }
            int status = connection.getResponseCode();
            if (status != 200) {
                syncError(status == 409 ? "Limita de 100 de marcaje ar fi depășită." : "Verifică adresele și generează un cod nou.");
                return;
            }
            java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
            try (java.io.InputStream in = connection.getInputStream()) {
                byte[] buffer = new byte[4096];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (bytes.size() + n > 1048576) throw new java.io.IOException();
                    bytes.write(buffer, 0, n);
                }
            }
            JSONArray result = new JSONArray(bytes.toString("UTF-8"));
            java.util.LinkedHashSet<String> additions = new java.util.LinkedHashSet<>();
            if (result.length() > 100) throw new java.io.IOException();
            for (int i = 0; i < result.length(); i++) {
                String url = result.getString(i);
                if (!https(url)) throw new java.io.IOException();
                additions.add(url);
            }
            for (Entry entry : original)
                if (!additions.remove(entry.url)) throw new java.io.IOException();
            runOnUiThread(() -> {
                syncing = false;
                if (isDestroyed() || isFinishing()) return;
                if (!marks.equals(original)) { toast("Lista s-a schimbat. Reia sincronizarea."); return; }
                for (String url : additions) marks.add(new Entry(url, url));
                save("marks", marks);
                if (current().home) render();
                toast("Marcaje sincronizate");
            });
        } catch (Exception e) {
            syncError("Transfer incomplet. Verifică serverul HTTPS și generează un cod nou.");
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    private void syncError(String message) {
        runOnUiThread(() -> {
            syncing = false;
            if (!isDestroyed() && !isFinishing()) toast(message);
        });
    }
}
