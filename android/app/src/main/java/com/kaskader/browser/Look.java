package com.kaskader.browser;

import android.content.Context;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.view.View;
import java.io.InputStream;

/** Native drawings use the same sheet, cuts and color palette as Launchpad.cs. */
final class Look {
    static final String[] NAMES = {"Ocean","Blossom","Forest","Glacier","Midnight","Dunes","Graphite","Neon"};
    static final int[] HUES = {0xff54f2cf,0xffff98c2,0xff83ed9c,0xffa0ddff,0xff789dff,0xffffb15b,0xffd1e0f8,0xffff78e4};
    static final int PAPER=0xff0d1625, GLASS=0xda0a1323, INK=0xfff0f8fa;
    final float scale;
    final Bitmap sheet;
    boolean game, light;
    int scene, accent, bg, panel, ink, muted, control;
    Look(Context c) {
        scale=c.getResources().getDisplayMetrics().density;
        Bitmap art=null;
        try (InputStream in=c.getAssets().open("Landscapes.jpg")) {
            art=BitmapFactory.decodeStream(in);
        } catch (java.io.IOException ignored) { }
        sheet=art;
    }
    void apply(boolean gaming, boolean dark, int index) {
        game=gaming; light=!game && !dark;
        scene=Math.max(0,Math.min(index,HUES.length-1)); accent=HUES[scene];
        bg=game?0xff050a14:light?0xffeaf3f7:0xff101b29;
        panel=game?0xff0c1423:light?0xffffffff:0xff233747;
        ink=light?0xff183145:INK;
        muted=light?0xff536879:0xffb7cadc;
        control=light?0xff006860:accent;
    }
    static int alpha(int col,int a) { return (col & 0xffffff) | (a << 24); }
    static void shape(Path p, RectF r, float radius, boolean game) {
        p.reset();
        if (game) {
            float k=Math.min(radius, Math.min(r.height(),r.width())*.35f);
            p.moveTo(r.left+k,r.top); p.lineTo(r.right,r.top);
            p.lineTo(r.right,r.bottom-k); p.lineTo(r.right-k,r.bottom);
            p.lineTo(r.left,r.bottom); p.lineTo(r.left,r.top+k); p.close();
        } else p.addRoundRect(r,radius,radius,Path.Direction.CW);
    }
    Drawable box(int fill, int stroke, int radius, boolean active) {
        final boolean cuts=game;
        final int hue=accent;
        return new Drawable() {
            final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
            final RectF r=new RectF();
            final Path path=new Path();
            boolean hot;
            @Override public boolean isStateful(){return true;}
            @Override protected boolean onStateChange(int[] state){
                boolean next=false;
                for(int id:state) if(id==android.R.attr.state_pressed || id==android.R.attr.state_focused) next=true;
                if (next==hot) return false;
                hot=next; invalidateSelf(); return true;
            }
            @Override public void draw(Canvas canvas) {
                r.set(getBounds());
                float pad=scale*(cuts?2.4f:.85f);
                r.inset(pad,pad);
                if(r.isEmpty())return;
                shape(path,r,scale*(cuts?Math.min(radius,10):radius),cuts);
                if(cuts && stroke!=0){
                    paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(scale*4.5f);
                    paint.setColor(alpha(hue,active?68:28));canvas.drawPath(path,paint);
                }
                paint.setStyle(Paint.Style.FILL);paint.setColor(fill);canvas.drawPath(path,paint);
                if(hot){paint.setColor(alpha(hue,70));canvas.drawPath(path,paint);}
                if(stroke!=0 || hot){
                    paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(scale*(active?1.55f:1));
                    paint.setColor(hot?hue:stroke);canvas.drawPath(path,paint);
                }
            }
            @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
            @Override public void setAlpha(int a){}
            @Override public void setColorFilter(ColorFilter cf){}
        };
    }
    Drawable card(int radius,boolean active) {
        return box(GLASS,active?accent:game?alpha(accent,178):0x56ffffff,radius,active);
    }
    // A single decoded atlas serves both the full wallpaper and all thumbnails.
    View backdrop(Context c,int index,boolean preview) {
        final boolean gaming=game;
        final int hue=HUES[index];
        return new View(c){
            final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
            final Rect src=new Rect();
            final RectF dst=new RectF();
            final Path frame=new Path();
            LinearGradient shade;
            @Override protected void onSizeChanged(int w,int h,int ow,int oh) {
                if(w<1 || h<1)return;
                dst.set(0,0,w,h);
                if(sheet!=null){
                    int sw=sheet.getWidth()/2, sh=sheet.getHeight()/4;
                    float factor=Math.min((sw-6f)/w,(sh-6f)/h);
                    int cw=Math.max(1,Math.round(w*factor)),ch=Math.max(1,Math.round(h*factor));
                    float[] interest={.49f,.43f,.51f,.50f,.81f,.36f,.48f,.67f};
                    int left=(index%2)*sw+3+Math.round((sw-6-cw)*interest[index]);
                    int top=(index/2)*sh+(sh-ch)/2;
                    src.set(left,top,left+cw,top+ch);
                }
                shade=new LinearGradient(0,0,0,h,gaming?0x62040817:0x20040817,
                        gaming?0x98020a15:0x60020a15,Shader.TileMode.CLAMP);
                shape(frame,dst,scale*10,gaming);
            }
            @Override protected void onDraw(Canvas c) {
                if(preview){c.save();c.clipPath(frame);}
                c.drawColor(PAPER);
                paint.setShader(null);paint.setStyle(Paint.Style.FILL);
                if(sheet!=null)c.drawBitmap(sheet,src,dst,paint);
                if(preview){c.restore();return;}
                paint.setShader(shade);c.drawRect(dst,paint);paint.setShader(null);
                if (!gaming) return;
                c.save();c.scale(scale,scale);
                float w=getWidth()/scale,h=getHeight()/scale;
                paint.setColor(hue);paint.setStrokeWidth(1.6f);
                c.drawLine(13,14,Math.min(93,w*.28f),14,paint);c.drawLine(13,14,13,44,paint);
                c.drawLine(w-13,h-14,w-Math.min(93,w*.28f),h-14,paint);c.drawLine(w-13,h-14,w-13,h-44,paint);
                for(int i=0;i<6;i++)c.drawLine(w-74+i*10,22,w-69+i*10,14,paint);
                c.restore();
            }
        };
    }
    static class Icon extends View {
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        final Path line=new Path();
        final String kind;
        int color;
        String count="";
        Icon(Context c,String kind,int tint) {
            super(c);this.kind=kind;color=tint;
            p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND);
            setFocusable(true);
        }
        void strokes(Canvas c,float... pts) {
            line.reset();line.moveTo(pts[0],pts[1]);
            for(int k=2;k<pts.length;k+=2)line.lineTo(pts[k],pts[k+1]);
            c.drawPath(line,p);
        }
        void path(Canvas c,float... pts) {
            line.reset();line.moveTo(pts[0],pts[1]);
            for(int k=2;k<pts.length;k+=2)line.lineTo(pts[k],pts[k+1]);
            line.close();c.drawPath(line,p);
        }
        @Override protected void onDraw(Canvas c) {
            float scale=Math.min(getResources().getDisplayMetrics().density,Math.min(getWidth(),getHeight())/29f);
            c.save();c.translate(getWidth()*.5f-12*scale,getHeight()*.5f-12*scale);c.scale(scale,scale);
            p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.8f);p.setColor(color);
            switch(kind) {
                case "back":strokes(c,15,5,8,12,15,19);break;
                case "next":strokes(c,9,5,16,12,9,19);break;
                case "go":strokes(c,4,12,20,12);strokes(c,14,6,20,12,14,18);break;
                case "reload":c.drawArc(4,4,20,20,-40,305,false,p);strokes(c,20,3,20,9,14,9);break;
                case "add":strokes(c,4,12,20,12);strokes(c,12,4,12,20);break;
                case "close":strokes(c,6,6,18,18);strokes(c,6,18,18,6);break;
                case "menu":p.setStyle(Paint.Style.FILL);for(int i=5;i<21;i+=7)c.drawCircle(12,i,1.8f,p);break;
                case "search":c.drawCircle(10.5f,10.5f,6.7f,p);strokes(c,15,15,20.5f,20.5f);break;
                case "tabs":
                    c.drawRoundRect(2.5f,2.5f,21.5f,21.5f,4,4,p);p.setStyle(Paint.Style.FILL);
                    p.setTextAlign(Paint.Align.CENTER);p.setTextSize(11);p.setTypeface(Typeface.DEFAULT_BOLD);
                    c.drawText(count,12,16,p);break;
                case "star":case "saved":
                    if(kind.equals("saved"))p.setStyle(Paint.Style.FILL);
                    path(c,12,2,15,8.5f,22,9,17,14,18.5f,21,12,17.5f,5.5f,21,7,14,2,9,9,8.5f);break;
                case "history":c.drawCircle(12,12,8.7f,p);strokes(c,12,6,12,12,16,14);break;
                case "download":strokes(c,12,3,12,16);strokes(c,7,11,12,16,17,11);strokes(c,4,17,4,20,20,20,20,17);break;
                case "notes":path(c,4,20,5,15,17,3,21,7,9,19);strokes(c,14,6,18,10);break;
                case "calendar":c.drawRoundRect(3,5,21,21,2,2,p);strokes(c,3,10,21,10);strokes(c,8,3,8,7);strokes(c,16,3,16,7);strokes(c,7,15,10,15);break;
                case "focus":c.drawCircle(12,13.5f,8,p);strokes(c,9,2,15,2);strokes(c,12,2,12,5);strokes(c,12,13.5f,16,9.5f);break;
                case "game":path(c,5,6,19,6,22.5f,18,19,18,16,15,8,15,5,18,1.5f,18);
                    strokes(c,6,10.8f,10,10.8f);strokes(c,8,8.8f,8,12.8f);
                    p.setStyle(Paint.Style.FILL);c.drawCircle(15,11.9f,1.15f,p);c.drawCircle(17.6f,9.4f,1.15f,p);break;
                case "settings":c.drawCircle(12,12,7.3f,p);c.drawCircle(12,12,2.7f,p);p.setStrokeWidth(2.6f);
                    for(int i=0;i<8;i++){strokes(c,12,2.6f,12,4.2f);c.rotate(45,12,12);} break;
                case "exit":strokes(c,3,9,9,9,9,3);strokes(c,15,3,15,9,21,9);
                    strokes(c,3,15,9,15,9,21);strokes(c,15,21,15,15,21,15);break;
                case "home":p.setStyle(Paint.Style.FILL);
                    path(c,4,2,8,2,8,10,16,2,21,2,12,11,21,20,16,20,8,12,8,20,4,20);
                    c.drawRect(4,22,21,23.5f,p);break;
            }
            c.restore();
        }
    }
}
