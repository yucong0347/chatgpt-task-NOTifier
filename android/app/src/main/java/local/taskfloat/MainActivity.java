package local.taskfloat;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.net.Uri;
import android.provider.Settings;
import android.widget.*;

public class MainActivity extends Activity {
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(1); layout.setPadding(30, 45, 30, 30);
        TextView info = new TextView(this);
        info.setText("ChatGPT 任务悬浮窗 v0.3\n电脑和手机接入同一可信 Wi-Fi。\n地址示例：http://192.168.1.10:8765\n只同步状态，不包含对话内容。\n悬浮窗位于左上角，可拖动，双击打开设置。");
        layout.addView(info);
        EditText address = new EditText(this);
        address.setSingleLine(true); address.setHint("电脑服务地址");
        address.setInputType(17);
        EditText token = new EditText(this);
        token.setSingleLine(true); token.setHint("电脑显示的配对密钥");
        token.setInputType(129);
        android.content.SharedPreferences prefs = getSharedPreferences("settings", 0);
        address.setText(prefs.getString("address", "")); token.setText(prefs.getString("token", ""));
        layout.addView(address); layout.addView(token);
        Button permission = new Button(this); permission.setText("1. 允许显示在其他应用上层");
        permission.setOnClickListener(v -> {
            try { startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName()))); }
            catch (Exception e) { Toast.makeText(this, "请在手机应用权限中手动开启悬浮窗", Toast.LENGTH_LONG).show(); }
        });
        layout.addView(permission);
        Button start = new Button(this); start.setText("2. 保存并启动悬浮窗");
        start.setOnClickListener(v -> {
            String url = address.getText().toString().trim().replaceAll("/+$", "");
            String key = token.getText().toString().trim();
            Uri u = Uri.parse(url);
            if (!("http".equals(u.getScheme()) || "https".equals(u.getScheme())) || u.getHost() == null ||
                    (u.getPath() != null && !u.getPath().isEmpty()) || u.getQuery() != null || u.getUserInfo() != null || key.length() < 32) {
                Toast.makeText(this, "请填写根地址及完整配对密钥", Toast.LENGTH_LONG).show(); return;
            }
            if (!Settings.canDrawOverlays(this)) {
                Toast.makeText(this, "请先开启悬浮窗权限", Toast.LENGTH_LONG).show(); return;
            }
            prefs.edit().putString("address", url).putString("token", key).apply();
            if (android.os.Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0)
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 1);
            stopService(new Intent(this, FloatService.class));
            startForegroundService(new Intent(this, FloatService.class));
        });
        layout.addView(start);
        Button stop = new Button(this); stop.setText("停止悬浮窗");
        stop.setOnClickListener(v -> stopService(new Intent(this, FloatService.class)));
        layout.addView(stop);
        TextView limits = new TextView(this);
        limits.setText("HarmonyOS 4.2：可能还需在应用启动管理中允许后台运行。普通第三方悬浮窗显示在状态栏下方，不能写入系统状态栏或实况窗。网络失败立即显示未知。演示模式会明确标注演示。");
        layout.addView(limits); setContentView(layout);
    }
}
