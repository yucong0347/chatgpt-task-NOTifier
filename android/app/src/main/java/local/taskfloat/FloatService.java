package local.taskfloat;

import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.TextView;
import org.json.JSONObject;
import java.io.*;
import java.net.*;
import java.util.concurrent.*;

public class FloatService extends Service {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private ScheduledExecutorService worker;
    private WindowManager wm;
    private TextView bubble;
    private volatile boolean alive;
    private volatile HttpURLConnection connection;
    private long lastSuccess;
    private String lastState = "unknown";
    private WindowManager.LayoutParams position;
    @Override public IBinder onBind(Intent i) { return null; }
    @Override public void onCreate() {
        super.onCreate();
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("monitor", "任务状态监测", NotificationManager.IMPORTANCE_LOW));
        nm.createNotificationChannel(new NotificationChannel("events", "任务等待与结束", NotificationManager.IMPORTANCE_DEFAULT));
        Intent settings = new Intent(this, MainActivity.class);
        PendingIntent open = PendingIntent.getActivity(this, 0, settings, PendingIntent.FLAG_IMMUTABLE);
        Intent stop = new Intent(this, FloatService.class).setAction("STOP");
        PendingIntent stopAction = PendingIntent.getService(this, 1, stop, PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(this, "monitor").setSmallIcon(android.R.drawable.ic_popup_sync)
                .setContentTitle("ChatGPT 状态同步中").setContentText("点击设置；可在此停止")
                .setContentIntent(open).setOngoing(true).addAction(android.R.drawable.ic_menu_close_clear_cancel, "停止", stopAction).build();
        startForeground(3, n);
        if (!Settings.canDrawOverlays(this)) { stopSelf(); return; }
        wm = getSystemService(WindowManager.class);
        bubble = new TextView(this); bubble.setText("ChatGPT\n状态未知 · 正在连接");
        bubble.setTextColor(Color.WHITE); bubble.setBackgroundColor(0xe625303d);
        bubble.setTextSize(13); bubble.setPadding(18, 12, 18, 12);
        bubble.setMaxWidth((int)(260 * getResources().getDisplayMetrics().density));
        position = new WindowManager.LayoutParams(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        position.gravity = Gravity.TOP | Gravity.LEFT; position.x = 8; position.y = 12;
        GestureDetector gestures = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
            @Override public boolean onDown(android.view.MotionEvent e) { return true; }
            @Override public boolean onDoubleTap(android.view.MotionEvent e) {
                startActivity(new Intent(FloatService.this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true;
            }
        });
        bubble.setOnTouchListener(new View.OnTouchListener() {
            float sx, sy; int px, py;
            @Override public boolean onTouch(View view, android.view.MotionEvent e) {
                gestures.onTouchEvent(e);
                if (e.getAction() == 0) { sx=e.getRawX(); sy=e.getRawY(); px=position.x; py=position.y; }
                if (e.getAction() == 2) {
                    position.x=Math.max(0, Math.min(getResources().getDisplayMetrics().widthPixels-bubble.getWidth(), px+(int)(e.getRawX()-sx)));
                    position.y=Math.max(0, Math.min(getResources().getDisplayMetrics().heightPixels-bubble.getHeight()-80, py+(int)(e.getRawY()-sy)));
                    wm.updateViewLayout(bubble, position);
                }
                return true;
            }
        });
        try { wm.addView(bubble, position); } catch (Exception e) { bubble=null; stopSelf(); return; }
        alive=true; lastSuccess=SystemClock.elapsedRealtime();
        ui.postDelayed(watchdog, 1000);
        worker=Executors.newSingleThreadScheduledExecutor();
        worker.scheduleWithFixedDelay(this::poll, 0, 2, TimeUnit.SECONDS);
    }
    private final Runnable watchdog = new Runnable() {
        public void run() {
            if (!alive) return;
            if (SystemClock.elapsedRealtime()-lastSuccess > 10000) show("unknown", "状态未知", "连接已过期");
            ui.postDelayed(this, 1000);
        }
    };
    private void poll() {
        HttpURLConnection c=null;
        try {
            android.content.SharedPreferences p=getSharedPreferences("settings",0);
            c=(HttpURLConnection)new URL(p.getString("address","")+"/v1/status").openConnection();
            connection=c; c.setConnectTimeout(3500); c.setReadTimeout(3500); c.setInstanceFollowRedirects(false);
            c.setRequestProperty("Authorization", "Bearer "+p.getString("token",""));
            int code=c.getResponseCode();
            if(code!=200) throw new IOException("HTTP "+code);
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try(InputStream in=c.getInputStream()) {
                byte[] buf=new byte[1024]; int count;
                while((count=in.read(buf))!=-1) { out.write(buf,0,count); if(out.size()>16384) throw new IOException("响应过大"); }
            }
            JSONObject j=new JSONObject(out.toString("UTF-8"));
            String state=j.getString("state"), label=j.getString("label"), reason=j.getString("reason");
            if(!"0.3".equals(j.getString("version")) || !j.isNull("progress")) throw new IOException("协议错误");
            ui.post(() -> { if(alive) {lastSuccess=SystemClock.elapsedRealtime(); show(state,label,reason);} });
        } catch(Exception e) {
            final String reason=e instanceof IOException ? e.getMessage() : "配对或协议错误";
            ui.post(() -> {if(alive) show("unknown","状态未知",reason);});
        } finally {if(c!=null)c.disconnect(); connection=null;}
    }
    private void show(String state,String label,String reason) {
        if(bubble==null)return;
        bubble.setText("ChatGPT · "+label+"\n"+reason);
        bubble.setBackgroundColor("unknown".equals(state)?0xe6535360:0xe625303d);
        if(!state.equals(lastState) && (state.equals("waiting") || state.equals("completed") || state.equals("ended"))) {
            Notification n=new Notification.Builder(this,"events").setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle(label).setContentText(reason).setAutoCancel(true).build();
            getSystemService(NotificationManager.class).notify(4,n);
        }
        // A temporary disconnect must not repeat the last task notification.
        if (!"unknown".equals(state)) lastState=state;
    }
    @Override public int onStartCommand(Intent i,int flags,int id) {
        if(i!=null && "STOP".equals(i.getAction())) stopSelf();
        return START_NOT_STICKY;
    }
    @Override public void onDestroy() {
        alive=false; ui.removeCallbacksAndMessages(null);
        if(connection!=null)connection.disconnect();
        if(worker!=null)worker.shutdownNow();
        if(wm!=null && bubble!=null)wm.removeView(bubble);
        stopForeground(true); super.onDestroy();
    }
}
