package tr.buzluk.seslidurak;

import android.app.*;
import android.content.Intent;
import android.os.*;
import android.view.View;
import android.widget.*;
import java.util.*;

/** Yolculuk sırasında parmakla süpürerek okunan ekran. Yazılar yerinde yenilenir, okunan satır kaymaz. */
public class TripActivity extends Activity {
    /** Servisin verdiği anlık durum. */
    static final class View1 { boolean active, more, done; String key = "", listTitle = ""; final List<String> top = new ArrayList<>(), rows = new ArrayList<>(); }

    private LinearLayout top, list; private TextView listHead; private Button next, stop, back; private String key = null;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Runnable tick = new Runnable() { @Override public void run() { refresh(); h.postDelayed(this, 1000); } };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); setTitle("Yolculuk ekranı");
        int p = (int) (16 * getResources().getDisplayMetrics().density);
        LinearLayout v = new LinearLayout(this); v.setOrientation(LinearLayout.VERTICAL); v.setPadding(p, p, p, p);
        top = new LinearLayout(this); top.setOrientation(LinearLayout.VERTICAL); v.addView(top);
        button(v, "Durumu söyle", TripService.WHERE, null);
        Button m = new Button(this); m.setText("Burayı işaretle"); m.setAllCaps(false); m.setTextSize(20); v.addView(m);
        m.setOnClickListener(x -> { double[] at = TripService.position(); if (at == null) tell("GPS bağlı değil, işaretlenemedi."); else Marks.ask(this, at[0], at[1], this::tell); });
        next = button(v, "Sonraki adıma geç", TripService.NEXT, "Şu anki adım bitirilip sonrakine geçilsin mi?"); stop = button(v, "Yolculuğu durdur", TripService.STOP, "Yolculuk durdurulsun mu? Durak uyarıları kesilir.");
        back = new Button(this); back.setText("Dönüş yolculuğunu hazırla"); back.setAllCaps(false); back.setTextSize(20); v.addView(back);
        back.setOnClickListener(x -> { startActivity(new Intent(this, MainActivity.class).setAction("donus").addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP)); finish(); });
        setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);
        listHead = new TextView(this); listHead.setTextSize(22); listHead.setPadding(0, p, 0, p / 2); if (Build.VERSION.SDK_INT >= 28) listHead.setAccessibilityHeading(true); v.addView(listHead);
        list = new LinearLayout(this); list.setOrientation(LinearLayout.VERTICAL); v.addView(list);
        ScrollView s = new ScrollView(this); s.addView(v); setContentView(s);
    }
    /** ask: yanlışlıkla dokununca yolculuk bozulmasın diye sorulan soru. */
    private Button button(LinearLayout v, String t, String action, String ask) {
        Button b = new Button(this); b.setText(t); b.setAllCaps(false); b.setTextSize(20); v.addView(b);
        Runnable go = () -> { if (TripService.running) startService(new Intent(this, TripService.class).setAction(action)); };
        b.setOnClickListener(x -> { if (ask == null) go.run(); else new AlertDialog.Builder(this).setTitle(ask).setPositiveButton("Evet", (d, w) -> go.run()).setNegativeButton("Hayır", null).show(); });
        return b;
    }
    private void tell(String t) { if (!TripService.running || !Speaker.tell(t)) Toast.makeText(this, t, Toast.LENGTH_LONG).show(); }
    @Override protected void onStart() { super.onStart(); Front.enter(this); }
    @Override protected void onStop() { Front.leave(); super.onStop(); }
    @Override protected void onResume() { super.onResume(); tick.run(); }
    @Override protected void onPause() { h.removeCallbacks(tick); super.onPause(); }

    private void refresh() {
        View1 s = TripService.snapshot();
        fill(top, s.top, 22); next.setVisibility(s.more ? View.VISIBLE : View.GONE); stop.setVisibility(s.active ? View.VISIBLE : View.GONE); back.setVisibility((!s.active || s.done) && getSharedPreferences("ayar", 0).contains("donus") ? View.VISIBLE : View.GONE);
        if (!s.key.equals(key)) { key = s.key; list.removeAllViews(); }
        set(listHead, s.listTitle); listHead.setVisibility(s.rows.isEmpty() ? View.GONE : View.VISIBLE);
        fill(list, s.rows, 20);
    }
    private void fill(LinearLayout v, List<String> t, int size) {
        int p = (int) (10 * getResources().getDisplayMetrics().density);
        while (v.getChildCount() > t.size()) v.removeViewAt(v.getChildCount() - 1);
        for (int i = 0; i < t.size(); i++) {
            if (i >= v.getChildCount()) { TextView x = new TextView(this); x.setTextSize(size); x.setPadding(0, p, 0, p); v.addView(x); }
            set((TextView) v.getChildAt(i), t.get(i));
        }
    }
    private static void set(TextView v, String t) { if (!t.contentEquals(v.getText())) v.setText(t); }
}
