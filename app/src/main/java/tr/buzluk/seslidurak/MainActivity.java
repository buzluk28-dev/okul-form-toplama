package tr.buzluk.seslidurak;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.location.*;
import android.os.*;
import android.speech.tts.TextToSpeech;
import android.text.*;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.util.*;

public class MainActivity extends Activity {
    private EditText hatBox;
    private TextView info;
    private Button load, board, exit;
    private SharedPreferences pref;
    private String hat = "";
    private List<Stop> stops;
    private int from = -1, to = -1;
    private Runnable afterPermission;
    private TextToSpeech probe;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        pref = getSharedPreferences("ayar", 0);
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        int p = (int) (16 * getResources().getDisplayMetrics().density);
        v.setPadding(p, p, p, p);

        TextView l = new TextView(this); l.setText("Hat numarası"); l.setTextSize(18); v.addView(l);
        hatBox = new EditText(this); hatBox.setId(View.generateViewId()); hatBox.setSingleLine();
        hatBox.setInputType(InputType.TYPE_CLASS_PHONE); hatBox.setTextSize(22); l.setLabelFor(hatBox.getId());
        hatBox.setText(pref.getString("hat", "487")); v.addView(hatBox);
        load = button(v, "Hattı yükle", x -> loadLine(false));
        info = new TextView(this); info.setTextSize(18); info.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE); v.addView(info);
        board = button(v, "", x -> pickBoard(null));
        button(v, "Biniş durağını yakınımdan seç", x -> withLocation(this::pickNearby));
        exit = button(v, "", x -> pickExit());
        button(v, "Yolculuğu başlat", x -> withLocation(() -> start(false)));
        button(v, "Neredeyim?", x -> {
            if (TripService.running) startService(new Intent(this, TripService.class).setAction(TripService.WHERE));
            else say("Şu anda takip edilen yolculuk yok.");
        });
        button(v, "Takibi durdur", x -> {
            if (TripService.running) startService(new Intent(this, TripService.class).setAction(TripService.STOP));
            else say("Şu anda takip edilen yolculuk yok.");
        });
        button(v, "Kayıtlı yolculuklarım", x -> favorites());
        button(v, "Bu yolculuğu kaydet", x -> saveFavorite());
        button(v, "Deneme yolculuğu", x -> withLocation(() -> start(true)));
        CheckBox all = new CheckBox(this); all.setText("Her durağı söyle"); all.setTextSize(18); all.setMinHeight(3 * p);
        all.setChecked(pref.getBoolean("hepsi", true));
        all.setOnCheckedChangeListener((x, on) -> pref.edit().putBoolean("hepsi", on).apply()); v.addView(all);
        button(v, "Ses motorunu seç", x -> pickEngine());
        button(v, "Hattın duraklarını güncelle", x -> loadLine(true));

        ScrollView s = new ScrollView(this); s.addView(v); s.setFitsSystemWindows(true); setContentView(s);
        hat = pref.getString("hat", "487");
        stops = EgoApi.cached(this, hat);
        from = stops == null ? -1 : pref.getInt("bin", -1); to = stops == null ? -1 : pref.getInt("in", -1);
        if (stops != null && (from >= stops.size() || to >= stops.size())) from = to = -1;
        if (stops == null) info.setText("Önce hattı yükleyin. İnternet yalnızca bu adımda gerekir.");
        else info.setText(hat + " hattı hazır, " + stops.size() + " durak.");
        refresh();
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2);
    }

    private Button button(LinearLayout v, String t, View.OnClickListener c) {
        Button b = new Button(this); b.setText(t); b.setAllCaps(false); b.setTextSize(20); b.setOnClickListener(c); v.addView(b); return b;
    }
    private void say(String s) { info.setText(s); }

    private void refresh() {
        board.setText("Bineceğim durak: " + (from < 0 ? "seçilmedi" : stops.get(from).ad));
        exit.setText("İneceğim durak: " + (to < 0 ? "seçilmedi" : stops.get(to).ad));
        pref.edit().putString("hat", hat).putInt("bin", from).putInt("in", to).apply();
    }

    private void loadLine(boolean force) {
        String want = hatBox.getText().toString().trim();
        if (want.isEmpty()) { say("Hat numarasını yazın."); return; }
        List<Stop> old = force ? null : EgoApi.cached(this, want);
        if (old != null) { use(want, old); return; }
        load.setEnabled(false); say(want + " hattının durakları indiriliyor. Bir iki dakika sürebilir.");
        new Thread(() -> {
            int[] said = {0};
            try {
                List<Stop> r = EgoApi.download(this, want, (d, t) -> {
                    int q = d * 4 / t;
                    if (q > said[0] && q < 4) { said[0] = q; runOnUiThread(() -> say("Yüzde " + q * 25 + " indi.")); }
                });
                runOnUiThread(() -> { load.setEnabled(true); use(want, r); });
            } catch (Exception e) {
                runOnUiThread(() -> { load.setEnabled(true); say("Duraklar indirilemedi. " + e.getMessage()); });
            }
        }).start();
    }

    private void use(String h, List<Stop> r) {
        hat = h; stops = r; from = to = -1;
        int missing = 0; for (Stop s : r) if (!s.hasPos()) missing++;
        say(h + " hattı hazır, " + r.size() + " durak." + (missing > 0 ? " " + missing + " durağın konumu yok." : ""));
        refresh();
    }

    /** Aynı adlı gidiş ve dönüş durakları karışmasın diye bir sonraki durak da okunur. */
    private String label(int i) {
        String s = stops.get(i).sira + ". " + stops.get(i).ad;
        return i + 1 < stops.size() ? s + ", sonraki durak " + stops.get(i + 1).ad : s + ", son durak";
    }

    private interface Pick { void on(int index); }

    private void list(String title, List<Integer> idx, List<String> text, Pick pick) {
        LinearLayout v = new LinearLayout(this); v.setOrientation(LinearLayout.VERTICAL);
        EditText q = new EditText(this); q.setHint("Durak ara"); q.setSingleLine(); v.addView(q);
        ListView lv = new ListView(this); v.addView(lv);
        List<Integer> shown = new ArrayList<>(idx);
        ArrayAdapter<String> ad = new ArrayAdapter<>(this, android.R.layout.simple_list_item_1, new ArrayList<>(text));
        lv.setAdapter(ad);
        AlertDialog d = new AlertDialog.Builder(this).setTitle(title).setView(v).setNegativeButton("Vazgeç", null).create();
        q.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            public void onTextChanged(CharSequence s, int a, int b, int c) {}
            public void afterTextChanged(Editable e) {
                String f = Names.fold(e.toString().trim()); shown.clear(); ad.clear();
                for (int i = 0; i < idx.size(); i++)
                    if (Names.fold(stops.get(idx.get(i)).ad).contains(f)) { shown.add(idx.get(i)); ad.add(text.get(i)); }
            }
        });
        lv.setOnItemClickListener((a, b, pos, id) -> { d.dismiss(); pick.on(shown.get(pos)); });
        d.show();
    }

    private boolean ready() { if (stops == null) say("Önce hattı yükleyin."); return stops != null; }

    private void pickBoard(Location here) {
        if (!ready()) return;
        List<Integer> idx = new ArrayList<>(); List<String> text = new ArrayList<>();
        for (int i = 0; i < stops.size() - 1; i++) if (here == null || stops.get(i).hasPos()) idx.add(i);
        if (here != null) {
            idx.sort(Comparator.comparingDouble(i -> away(here, i)));
            if (idx.size() > 10) idx = new ArrayList<>(idx.subList(0, 10));
        }
        for (int i : idx) text.add((here == null ? "" : TripEngine.meters(away(here, i)) + ", ") + label(i));
        list("Bineceğiniz durak", idx, text, i -> { from = i; if (to <= from) to = -1; refresh(); say("Biniş: " + stops.get(i).ad); });
    }
    private double away(Location l, int i) { return TripEngine.dist(l.getLatitude(), l.getLongitude(), stops.get(i).lat, stops.get(i).lng); }

    private void pickExit() {
        if (!ready()) return;
        if (from < 0) { say("Önce bineceğiniz durağı seçin."); return; }
        List<Integer> idx = new ArrayList<>(); List<String> text = new ArrayList<>();
        for (int i = from + 1; i < stops.size(); i++) { idx.add(i); text.add(label(i)); }
        list("İneceğiniz durak", idx, text, i -> {
            if (!stops.get(i).hasPos()) { say("Bu durağın konumu EGO kayıtlarında yok, uyarı verilemez. Bir önceki durağı seçin."); return; }
            to = i; refresh(); say("İniş: " + stops.get(i).ad + ", arada " + (to - from) + " durak.");
        });
    }

    private void pickNearby() {
        if (!ready()) return;
        LocationManager lm = (LocationManager) getSystemService(LOCATION_SERVICE);
        say("Konumunuz alınıyor.");
        try {
            if (Build.VERSION.SDK_INT >= 31)
                lm.getCurrentLocation(LocationManager.FUSED_PROVIDER, null, getMainExecutor(), l -> { if (l == null) say("Konum alınamadı."); else pickBoard(l); });
            else lm.requestSingleUpdate(LocationManager.GPS_PROVIDER, new LocationListener() {
                @Override public void onLocationChanged(Location l) { pickBoard(l); }
                @Override public void onStatusChanged(String p, int s, Bundle b) {}
                @Override public void onProviderEnabled(String p) {}
                @Override public void onProviderDisabled(String p) { say("Telefonun konum özelliği kapalı."); }
            }, Looper.getMainLooper());
        } catch (SecurityException e) { say("Konum izni verilmemiş."); }
    }

    private void start(boolean sim) {
        if (!ready()) return;
        if (from < 0 || to <= from) { say("Bineceğiniz ve ineceğiniz durağı seçin."); return; }
        startForegroundService(new Intent(this, TripService.class).putExtra("hat", hat).putExtra("bin", from).putExtra("in", to).putExtra("deneme", sim));
    }

    private void withLocation(Runnable r) {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) { r.run(); return; }
        afterPermission = r;
        requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, 1);
    }
    @Override public void onRequestPermissionsResult(int code, String[] p, int[] g) {
        if (code != 1) return;
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) { if (afterPermission != null) afterPermission.run(); }
        else say("Durakları bulabilmem için tam konum izni gerekiyor.");
        afterPermission = null;
    }

    private JSONArray favs() { try { return new JSONArray(pref.getString("favori", "[]")); } catch (JSONException e) { return new JSONArray(); } }

    private void saveFavorite() {
        if (stops == null || from < 0 || to < 0) { say("Önce hattı ve durakları seçin."); return; }
        try {
            JSONArray a = favs();
            a.put(new JSONObject().put("hat", hat).put("bin", stops.get(from).kod).put("in", stops.get(to).kod)
                    .put("ad", hat + ", " + stops.get(from).ad + " durağından " + stops.get(to).ad + " durağına"));
            pref.edit().putString("favori", a.toString()).apply(); say("Yolculuk kaydedildi.");
        } catch (JSONException e) { say("Kaydedilemedi."); }
    }

    private void favorites() {
        JSONArray a = favs();
        if (a.length() == 0) { say("Kayıtlı yolculuk yok."); return; }
        String[] t = new String[a.length()];
        for (int i = 0; i < t.length; i++) t[i] = a.optJSONObject(i).optString("ad");
        new AlertDialog.Builder(this).setTitle("Kayıtlı yolculuklarım").setItems(t, (d, i) ->
            new AlertDialog.Builder(this).setTitle(t[i]).setItems(new String[]{"Başlat", "Sil"}, (e, w) -> {
                if (w == 1) { a.remove(i); pref.edit().putString("favori", a.toString()).apply(); say("Silindi."); return; }
                JSONObject o = a.optJSONObject(i);
                List<Stop> r = EgoApi.cached(this, o.optString("hat"));
                if (r == null) { say("Bu hattı yeniden yükleyin."); return; }
                hatBox.setText(o.optString("hat")); use(o.optString("hat"), r);
                for (int k = 0; k < r.size(); k++) if (r.get(k).kod.equals(o.optString("bin"))) { from = k; break; }
                for (int k = from + 1; from >= 0 && k < r.size(); k++) if (r.get(k).kod.equals(o.optString("in"))) { to = k; break; }
                refresh();
                if (from < 0 || to < 0) { say("Hattın durakları değişmiş, durakları yeniden seçin."); return; }
                withLocation(() -> start(false));
            }).setNegativeButton("Vazgeç", null).show()
        ).setNegativeButton("Kapat", null).show();
    }

    private void pickEngine() {
        if (probe != null) probe.shutdown();
        probe = new TextToSpeech(this, st -> runOnUiThread(() -> {
            if (probe == null) return;
            List<TextToSpeech.EngineInfo> e = probe.getEngines();
            if (e.isEmpty()) { say("Ses motoru bulunamadı."); return; }
            String[] t = new String[e.size()];
            for (int i = 0; i < t.length; i++) t[i] = e.get(i).label;
            new AlertDialog.Builder(this).setTitle("Ses motoru").setItems(t, (d, i) -> {
                pref.edit().putString("motor", e.get(i).name).apply(); say(t[i] + " seçildi. Sonraki yolculukta kullanılır.");
            }).setNegativeButton("Vazgeç", null).show();
        }));
    }
    @Override protected void onDestroy() { if (probe != null) { probe.shutdown(); probe = null; } super.onDestroy(); }
}
