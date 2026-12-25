package tr.buzluk.seslidurak;

import android.app.Activity;
import android.content.Intent;
import android.os.*;
import android.view.View;
import android.widget.*;
import java.util.*;

/** Yolculuk sırasında parmakla süpürerek okunan ekran. Yazılar yerinde yenilenir, okunan satır kaymaz. */
public class TripActivity extends Activity {
    /** Servisin verdiği anlık durum. */
    static final class View1 { String key = "", listTitle = ""; final List<String> top = new ArrayList<>(), rows = new ArrayList<>(); }

    private LinearLayout top, list; private TextView listHead; private String key = null;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Runnable tick = new Runnable() { @Override public void run() { refresh(); h.postDelayed(this, 1000); } };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); setTitle("Yolculuk ekranı");
        int p = (int) (16 * getResources().getDisplayMetrics().density);
        LinearLayout v = new LinearLayout(this); v.setOrientation(LinearLayout.VERTICAL); v.setPadding(p, p, p, p);
        top = new LinearLayout(this); top.setOrientation(LinearLayout.VERTICAL); v.addView(top);
        button(v, "Sesli söyle", TripService.WHERE); button(v, "Sonraki adıma geç", TripService.NEXT); button(v, "Yolculuğu durdur", TripService.STOP);
        listHead = new TextView(this); listHead.setTextSize(22); listHead.setPadding(0, p, 0, p / 2); if (Build.VERSION.SDK_INT >= 28) listHead.setAccessibilityHeading(true); v.addView(listHead);
        list = new LinearLayout(this); list.setOrientation(LinearLayout.VERTICAL); v.addView(list);
        ScrollView s = new ScrollView(this); s.addView(v); setContentView(s);
    }
    private void button(LinearLayout v, String t, String action) {
        Button b = new Button(this); b.setText(t); b.setAllCaps(false); b.setTextSize(20); v.addView(b);
        b.setOnClickListener(x -> { if (TripService.running) startService(new Intent(this, TripService.class).setAction(action)); });
    }
    @Override protected void onResume() { super.onResume(); tick.run(); }
    @Override protected void onPause() { h.removeCallbacks(tick); super.onPause(); }

    private void refresh() {
        View1 s = TripService.snapshot();
        fill(top, s.top, 22);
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
