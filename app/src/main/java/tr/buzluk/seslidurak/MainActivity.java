package tr.buzluk.seslidurak;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.*;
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
    private Button load, board, exit, transfer, rec;
    private JSONArray legs = new JSONArray();   // aktarmalı yolculukta önceki otobüsler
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
        v.setFocusableInTouchMode(true);   // açılışta yazı kutusu klavyeyi açmasın

        info = new TextView(this); info.setTextSize(18); info.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE); v.addView(info);
        button(v, "Yolculuk ekranı", x -> { if (TripService.running) startActivity(new Intent(this, TripActivity.class)); else say("Şu anda çalışan bir yolculuk yok."); });
        head(v, "Bir yere git");
        button(v, "Nereye gideceksiniz?", x -> askWhere());
        button(v, "Kayıtlı yerlerim", x -> myPlaces());
        button(v, "Google Haritalar'dan yer aktar", x -> importPlaces());
        rec = button(v, "", x -> recordPath()); recordLabel();
        button(v, "Kayıtlı yollarım", x -> myPaths());
        button(v, "Bulunduğum yeri kaydet", x -> withLocation(() -> locate(this::savePlace)));
        button(v, "Yürüyüşü Google Haritalar'da aç", x -> openMaps(false));
        button(v, "Buradan yeniden hesapla", x -> replan());
        button(v, "Sonraki adıma geç", x -> { if (TripService.running) startService(new Intent(this, TripService.class).setAction(TripService.NEXT)); else say("Çalışan yönlendirme yok."); });
        head(v, "Yolculuk");
        button(v, "Yolculuğu başlat", x -> withLocation(() -> start(false)));
        button(v, "Neredeyim?", x -> control(TripService.WHERE));
        button(v, "Durdur", x -> control(TripService.STOP));
        button(v, "Kayıtlı yolculuklarım", x -> favorites());
        button(v, "Arabada dene", x -> withLocation(() -> start(false, true)));
        button(v, "Son yolculuğun kaydı", x -> record());
        head(v, "Otobüs bekleme");
        button(v, "Otobüsüm nerede?", x -> whereBus(false));
        button(v, "Duraktan geçen bütün hatlar", x -> whereBus(true));
        button(v, "Otobüs yaklaşınca haber ver", x -> waitBus());
        button(v, "Biniş durağına yönlendir", x -> withLocation(this::walk));
        head(v, "Hat ve durak seçimi");
        TextView l = new TextView(this); l.setText("Hat numarasını yazın"); l.setTextSize(18); v.addView(l);
        hatBox = new EditText(this); hatBox.setId(View.generateViewId()); hatBox.setSingleLine();
        hatBox.setInputType(InputType.TYPE_CLASS_PHONE); hatBox.setTextSize(22); l.setLabelFor(hatBox.getId());
        hatBox.setText(pref.getString("hat", "487")); v.addView(hatBox);
        load = button(v, "Yazdığım hattı yükle", x -> loadLine(false));
        button(v, "Hattı listeden seç", x -> pickLine(false));
        button(v, "Hattın hareket saatleri", x -> timetable());
        board = button(v, "", x -> pickBoard(null));
        button(v, "Biniş durağını yakınımdan seç", x -> withLocation(() -> here(this::pickBoard)));
        exit = button(v, "", x -> pickExit());
        transfer = button(v, "", x -> addTransfer());
        button(v, "Bu yolculuğu kaydet", x -> saveFavorite());
        head(v, "Ayarlar ve diğer");
        button(v, "Deneme yolculuğu", x -> withLocation(() -> start(true)));
        button(v, "İndim mesajı hazırla", x -> share(TripService.lastArrival.isEmpty() ? "Otobüsten indim." : TripService.lastArrival));
        button(v, "Bulunduğum durağın konumunu düzelt", x -> withLocation(() -> here(this::fixStop)));
        button(v, "Konum düzeltmelerini sil", x -> { pref.edit().remove("duzelt").apply(); stops = EgoApi.cached(this, hat); say("Düzeltmeler silindi, EGO konumlarına dönüldü."); });
        CheckBox all = new CheckBox(this); all.setText("Her durağı söyle"); all.setTextSize(18); all.setMinHeight(3 * p);
        all.setChecked(pref.getBoolean("hepsi", true));
        all.setOnCheckedChangeListener((x, on) -> pref.edit().putBoolean("hepsi", on).apply()); v.addView(all);
        CheckBox gm = new CheckBox(this); gm.setText("Toplu taşımada yürüyüşü Google Haritalar anlatsın"); gm.setTextSize(18); gm.setMinHeight(3 * p);
        gm.setChecked(pref.getBoolean("google", true)); gm.setOnCheckedChangeListener((x, on) -> pref.edit().putBoolean("google", on).apply()); v.addView(gm);
        CheckBox rp = new CheckBox(this); rp.setText("İneceğim durağa yaklaşırken 10 saniyede bir söyle"); rp.setTextSize(18); rp.setMinHeight(3 * p);
        rp.setChecked(pref.getBoolean("tekrar", true)); rp.setOnCheckedChangeListener((x, on) -> pref.edit().putBoolean("tekrar", on).apply()); v.addView(rp);
        CheckBox st = new CheckBox(this); st.setText("Yürürken önünden geçtiğim sokakları da söyle"); st.setTextSize(18); st.setMinHeight(3 * p);
        st.setChecked(pref.getBoolean("sokak", false)); st.setOnCheckedChangeListener((x, on) -> pref.edit().putBoolean("sokak", on).apply()); v.addView(st);
        button(v, "Ses motorunu seç", x -> pickEngine());
        button(v, "Hattın duraklarını güncelle", x -> loadLine(true));
        button(v, "Nasıl kullanılır?", x -> help());
        button(v, "Veri kaynakları", x -> sources());

        ScrollView s = new ScrollView(this); s.addView(v); s.setFitsSystemWindows(true); setContentView(s);
        hat = pref.getString("hat", "487");
        stops = EgoApi.cached(this, hat);
        from = stops == null ? -1 : pref.getInt("bin", -1); to = stops == null ? -1 : pref.getInt("in", -1);
        if (stops != null && (from >= stops.size() || to >= stops.size())) from = to = -1;
        if (stops == null) info.setText("Önce hattı yükleyin. İnternet yalnızca bu adımda gerekir.");
        else info.setText(hat + " hattı hazır, " + stops.size() + " durak.");
        refresh();
        // Kayıtlı hattın bugünkü tarifesi eksikse sessizce tamamlanır; EGO kapalıyken işe yarar.
        if (stops != null) { String h = hat; new Thread(() -> { try { EgoApi.refreshTimes(this, h); } catch (Exception ignored) { } }).start(); }
        handle(getIntent());
        if (getIntent().getAction() != null && Intent.ACTION_MAIN.equals(getIntent().getAction()) && Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2);
    }

    private Button button(LinearLayout v, String t, View.OnClickListener c) {
        Button b = new Button(this); b.setText(t); b.setAllCaps(false); b.setTextSize(20); b.setOnClickListener(c); v.addView(b); return b;
    }
    private void head(LinearLayout v, String t) {
        TextView h = new TextView(this); h.setText(t); h.setTextSize(22); h.setPadding(0, 40, 0, 8);
        if (Build.VERSION.SDK_INT >= 28) h.setAccessibilityHeading(true);
        v.addView(h);
    }
    private void say(String s) { info.setText(s); }
    /** Servis başlayınca yolculuk ekranı açılır; Google Haritalar açılacaksa onun altında kalır. */
    private void openTrip() { startActivity(new Intent(this, TripActivity.class)); }

    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); setIntent(i); handle(i); }

    /** Ana ekran kısayolu ya da "indim" bildirimi ile açıldıysa. */
    private void handle(Intent i) {
        if (i == null || i.getAction() == null) return;
        if (Intent.ACTION_SEND.equals(i.getAction())) {
            if ((i.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;
            android.net.Uri f = i.getParcelableExtra(Intent.EXTRA_STREAM); String t = i.getStringExtra(Intent.EXTRA_TEXT); i.setAction(null);
            if (f != null && "content".equals(f.getScheme())) readFile(f); else if (t != null) received(t); else say("Paylaşılan şey okunamadı."); return;
        }
        if ("indim".equals(i.getAction())) share(i.getStringExtra("mesaj"));
        else if ("baslat".equals(i.getAction())) {
            JSONArray a = favs();
            for (int k = 0; k < a.length(); k++) if (a.optJSONObject(k).optString("id").equals(i.getStringExtra("id"))) { i.setAction(null); run(a.optJSONObject(k)); return; }
            say("Bu yolculuk silinmiş.");
        }
    }

    private void control(String action) {
        boolean any = false;
        if (TripService.running) { any = true; startService(new Intent(this, TripService.class).setAction(action)); }
        if (WalkService.running) { any = true; startService(new Intent(this, WalkService.class).setAction(action)); }
        if (WaitService.running) { any = true; startService(new Intent(this, WaitService.class).setAction(action)); }
        if (!any) say("Şu anda çalışan bir takip yok.");
    }

    private String boardLine() { return TripService.running && TripService.board != null ? TripService.boardHat : hat; }

    private Stop boardStop() {
        if (TripService.running && TripService.board != null) return TripService.board;
        if (stops == null || from < 0) { say("Önce hattı yükleyip bineceğiniz durağı seçin."); return null; }
        return stops.get(from);
    }

    private static List<EgoApi.Bus> visible(List<EgoApi.Bus> r) {
        List<EgoApi.Bus> v = new ArrayList<>();
        for (EgoApi.Bus x : r) if (x.coming()) v.add(x);
        for (EgoApi.Bus x : r) if (!x.live()) v.add(x);
        return v;
    }

    private void whereBus(boolean all) {
        Stop b = boardStop(); if (b == null) return;
        String line = all ? null : boardLine(); say("EGO'ya soruluyor.");
        new Thread(() -> {
            try {
                List<EgoApi.Bus> r = visible(EgoApi.buses(line, b.kod));
                runOnUiThread(() -> { if (!isFinishing()) busList(b, line, r); });
            } catch (Exception e) {
                String t = EgoApi.schedule(this, line, b.kod), m = EgoApi.why(this) + (t.isEmpty() ? " Bu durak için telefonda kayıtlı saat de yok." : " " + t);
                runOnUiThread(() -> {
                    if (isFinishing()) return;
                    say("");
                    new AlertDialog.Builder(this).setTitle("Canlı bilgi alınamadı").setMessage(m).setPositiveButton("Yeniden dene", (d, w) -> whereBus(all)).setNegativeButton("Kapat", null).show();
                });
            }
        }).start();
    }

    /** Liste açık kaldıkça 10 saniyede bir yenilenir. Satırların yeri değişmez ki ekran okuyucu odağı kaybolmasın. */
    private void busList(Stop b, String line, List<EgoApi.Bus> rows) {
        if (rows.isEmpty()) { say("Bu durağa gelen otobüs görünmüyor."); return; }
        say("");
        ArrayAdapter<EgoApi.Bus> ad = new ArrayAdapter<EgoApi.Bus>(this, android.R.layout.simple_list_item_1, rows) {
            @Override public View getView(int i, View v, ViewGroup g) {
                TextView t = (TextView) super.getView(i, v, g); String s = getItem(i).text();
                if (!s.contentEquals(t.getText())) t.setText(s);
                return t;
            }
        };
        AlertDialog d = new AlertDialog.Builder(this).setTitle(b.ad + " durağı. Takip etmek için bir otobüse dokunun")
                .setAdapter(ad, (x, i) -> follow(b, rows.get(i), rows)).setNegativeButton("Kapat", null).create();
        Handler h = new Handler(Looper.getMainLooper());
        Runnable again = new Runnable() {
            @Override public void run() {
                new Thread(() -> {
                    List<EgoApi.Bus> r = null;
                    try { r = EgoApi.buses(line, b.kod); } catch (Exception ignored) { }
                    List<EgoApi.Bus> q = r;
                    h.post(() -> {
                        if (!d.isShowing()) return;
                        if (q != null) {
                            Map<String, EgoApi.Bus> m = new LinkedHashMap<>();
                            for (EgoApi.Bus x : q) if (!m.containsKey(x.key())) m.put(x.key(), x);
                            for (int i = 0; i < rows.size(); i++) { EgoApi.Bus x = m.remove(rows.get(i).key()); if (x != null) rows.set(i, x); }
                            for (EgoApi.Bus x : m.values()) if (x.coming()) rows.add(x);
                        }
                        ad.notifyDataSetChanged();
                        h.postDelayed(this, 10000);
                    });
                }).start();
            }
        };
        d.setOnDismissListener(x -> h.removeCallbacksAndMessages(null));
        d.show(); h.postDelayed(again, 10000);
    }

    /** Listede dokunulan otobüsü izler. Henüz kalkmamış sefer seçildiyse yoldakiler atlanır. */
    private void follow(Stop b, EgoApi.Bus x, List<EgoApi.Bus> all) {
        if (!x.live() && !x.departs()) { say(x.text() + ". Takip edilecek sefer yok."); return; }
        Intent i = new Intent(this, WaitService.class).putExtra("hat", x.hat).putExtra("kod", b.kod).putExtra("ad", b.ad);
        if (x.live()) i.putExtra("arac", x.arac);
        else {
            ArrayList<String> skip = new ArrayList<>();
            for (EgoApi.Bus o : all) if (o.coming() && o.hat.equals(x.hat)) skip.add(o.arac);
            i.putStringArrayListExtra("haric", skip);
        }
        startForegroundService(i);
        say(x.hat + " takip ediliyor. Kalan süreyi duymak için Neredeyim düğmesine basın.");
    }

    private void waitBus() {
        Stop b = boardStop(); if (b == null) return;
        startForegroundService(new Intent(this, WaitService.class).putExtra("hat", boardLine()).putExtra("kod", b.kod).putExtra("ad", b.ad));
    }

    private void walk() {
        Stop b = boardStop(); if (b == null) return;
        if (!b.hasPos()) { say("Bu durağın konumu yok."); return; }
        if (TripService.running) { startForegroundService(new Intent(this, WalkService.class).putExtra("lat", b.lat).putExtra("lng", b.lng).putExtra("ad", b.ad)); return; }
        Planner.Place p = new Planner.Place(); p.ad = b.ad + " durağı"; p.lat = b.lat; p.lng = b.lng; p.kod = b.kod; walkTo(p);
    }

    /** transit: Google'ın toplu taşıma önerileri; değilse şu anki yürüyüşün ya da son hedefin yaya tarifi. */
    private void openMaps(boolean transit) {
        double[] t = transit ? null : TripService.walkTo;
        if (t == null) try { JSONObject o = new JSONObject(pref.getString("hedef", "")); t = new double[]{o.getDouble("lat"), o.getDouble("lng")}; } catch (JSONException e) { say("Önce bir hedef seçin."); return; }
        try {
            startActivity(transit ? new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://www.google.com/maps/dir/?api=1&travelmode=transit&destination=" + t[0] + "," + t[1])).setPackage(Notes.MAPS) : Notes.mapsWalk(t[0], t[1]));
        } catch (ActivityNotFoundException e) { say("Google Haritalar telefonda bulunamadı."); }
    }

    // --- Bir yere git ---
    private android.speech.SpeechRecognizer hear;
    private void endListen() { if (hear != null) { hear.destroy(); hear = null; } }
    /** Konuşma, Google'ın penceresi açılmadan alınır; ekran okuyucunun okuyacağı bir şey çıkmaz. */
    private void listen(AlertDialog[] d) {
        if (!android.speech.SpeechRecognizer.isRecognitionAvailable(this)) { say("Telefonda sesle yazma bulunamadı. Klavyedeki mikrofonu kullanın."); return; }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { afterMic = () -> listen(d); requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 3); return; }
        endListen(); hush(); hear = android.speech.SpeechRecognizer.createSpeechRecognizer(this);
        hear.setRecognitionListener(new android.speech.RecognitionListener() {
            @Override public void onReadyForSpeech(Bundle b) { hush(); android.os.Vibrator v = (android.os.Vibrator) getSystemService(VIBRATOR_SERVICE); if (v != null) v.vibrate(android.os.VibrationEffect.createOneShot(60, android.os.VibrationEffect.DEFAULT_AMPLITUDE)); }
            @Override public void onResults(Bundle b) {
                ArrayList<String> r = b.getStringArrayList(android.speech.SpeechRecognizer.RESULTS_RECOGNITION); endListen(); if (isFinishing() || d[0] == null || !d[0].isShowing()) return;
                if (r == null || r.isEmpty() || r.get(0).trim().isEmpty()) { say("Anlaşılamadı. Yeniden deneyin."); return; }
                d[0].dismiss(); find(r.get(0).trim());
            }
            @Override public void onError(int e) {
                endListen(); if (isFinishing() || d[0] == null || !d[0].isShowing()) return;
                say(e == android.speech.SpeechRecognizer.ERROR_NETWORK || e == android.speech.SpeechRecognizer.ERROR_NETWORK_TIMEOUT ? "İnternet olmadığı için ses yazıya çevrilemedi." : e == android.speech.SpeechRecognizer.ERROR_NO_MATCH || e == android.speech.SpeechRecognizer.ERROR_SPEECH_TIMEOUT ? "Anlaşılamadı. Yeniden deneyin." : "Sesle yazma çalışmadı. Yeniden deneyin.");
            }
            @Override public void onBeginningOfSpeech() {} @Override public void onRmsChanged(float f) {} @Override public void onBufferReceived(byte[] b) {} @Override public void onEndOfSpeech() {} @Override public void onPartialResults(Bundle b) {} @Override public void onEvent(int t, Bundle b) {}
        });
        hear.startListening(new Intent(android.speech.RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE_MODEL, android.speech.RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE, "tr-TR").putExtra(android.speech.RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName()));
    }
    private Runnable afterMic;
    /** Ekran okuyucunun o anki sözünü keser. */
    private void hush() { android.view.accessibility.AccessibilityManager a = (android.view.accessibility.AccessibilityManager) getSystemService(ACCESSIBILITY_SERVICE); if (a != null && a.isEnabled()) try { a.interrupt(); } catch (IllegalStateException ignored) { } }

    private EditText whereBox;

    private void askWhere() {
        LinearLayout v = new LinearLayout(this); v.setOrientation(LinearLayout.VERTICAL);
        whereBox = new EditText(this); whereBox.setHint("Yer adı ya da adres"); whereBox.setSingleLine(); v.addView(whereBox);
        AlertDialog[] d = new AlertDialog[1];
        button(v, "Sesle söyle", x -> { if (hear != null) hear.stopListening(); else listen(d); });
        JSONArray mine = places();
        if (mine.length() > 8) button(v, "Kayıtlı yerlerim, " + mine.length() + " yer", x -> { d[0].dismiss(); myPlaces(); });
        else for (int i = 0; i < mine.length(); i++) { Planner.Place p = place(mine.optJSONObject(i)); button(v, "Kayıtlı yer: " + p.ad, x -> { d[0].dismiss(); chooseMode(p); }); }
        JSONArray old; try { old = new JSONArray(pref.getString("yerler", "[]")); } catch (JSONException e) { old = new JSONArray(); }
        for (int i = 0; i < Math.min(4, old.length()); i++) { Planner.Place p = place(old.optJSONObject(i)); if (indexOf(mine, p.ad) < 0) button(v, "Son aranan: " + p.ad, x -> { d[0].dismiss(); chooseMode(p); }); }
        ScrollView s = new ScrollView(this); s.addView(v);
        d[0] = new AlertDialog.Builder(this).setTitle("Nereye gideceksiniz?").setView(s).setPositiveButton("Ara", (x, w) -> find(whereBox.getText().toString().trim())).setNegativeButton("Vazgeç", null).create();
        d[0].setOnDismissListener(x -> endListen()); d[0].show();
    }
    @Override protected void onActivityResult(int code, int res, Intent i) {
        super.onActivityResult(code, res, i);
        if (code == 8) { if (res == RESULT_OK && i != null && i.getData() != null) readFile(i.getData()); return; }
    }

    private static Planner.Place place(JSONObject o) { Planner.Place p = new Planner.Place(); p.ad = o.optString("ad"); p.adres = o.optString("adres"); p.kod = o.optString("kod"); p.lat = o.optDouble("lat"); p.lng = o.optDouble("lng"); p.yak = o.optBoolean("yak"); return p; }

    // --- Hareket saatleri ---
    private void timetable() {
        if (!ready()) return;
        String h = hat; int day = EgoApi.day();
        if (stops.get(0).saat[day] != null) { timetableStops(day); return; }
        say("Bugünkü saatler alınıyor.");
        new Thread(() -> {
            Exception err = null; try { EgoApi.refreshTimes(this, h); } catch (Exception e) { err = e; }
            List<Stop> r = EgoApi.cached(this, h); boolean ok = r != null && r.get(0).saat[day] != null; String m = err == null ? "EGO bu hat için bugünkü saatleri vermedi." : EgoApi.why(this);
            runOnUiThread(() -> {
                if (isFinishing() || !h.equals(hat)) return;
                if (ok && r.size() == stops.size()) for (int i = 0; i < r.size(); i++) System.arraycopy(r.get(i).saat, 0, stops.get(i).saat, 0, 3);
                if (ok) { say(""); timetableStops(day); return; }
                for (int g = 0; g < 3; g++) if (stops.get(0).saat[g] != null) { say("Bugünün saatleri alınamadı. " + m + " Telefonda kayıtlı " + DAYS[g] + " saatleri gösteriliyor."); timetableStops(g); return; }
                say("Hareket saatleri alınamadı. " + m);
            });
        }).start();
    }
    private static final String[] DAYS = {"hafta içi", "cumartesi", "pazar"};

    /** Hangi durağın saatleri? */
    private void timetableStops(int day) {
        List<String> t = new ArrayList<>(); List<Runnable> go = new ArrayList<>(); int back = EgoApi.returnStart(stops, day);
        t.add("İlk duraktan kalkış: " + stops.get(0).ad); go.add(() -> times(0, day));
        if (back > 0) { t.add("Dönüşte ilk durak: " + stops.get(back).ad); go.add(() -> times(back, day)); }
        if (from > 0) { int f = from; t.add("Bineceğim duraktan geçiş: " + stops.get(f).ad); go.add(() -> times(f, day)); }
        t.add("Başka bir durak seç"); go.add(() -> { List<Integer> idx = new ArrayList<>(); List<String> n = new ArrayList<>(); for (int i = 0; i < stops.size(); i++) { idx.add(i); n.add(label(i)); } list("Hangi durağın saatleri?", idx, n, i -> times(i, day)); });
        for (int g = 0; g < 3; g++) if (g != day && stops.get(0).saat[g] != null) { int k = g; t.add("Kayıtlı " + DAYS[g] + " saatlerine geç"); go.add(() -> timetableStops(k)); }
        new AlertDialog.Builder(this).setTitle(hat + " hareket saatleri, " + DAYS[day]).setItems(t.toArray(new String[0]), (d, i) -> go.get(i).run()).setNegativeButton("Kapat", null).show();
    }

    /** Önce sıradaki seferler, sonra bugün geçmiş olanlar. */
    private void times(int i, int day) {
        List<Integer> m = EgoApi.minutes(stops.get(i).saat[day]); boolean today = day == EgoApi.day(); int now = EgoApi.nowMinute();
        List<String> next = new ArrayList<>(), past = new ArrayList<>(); StringBuilder plain = new StringBuilder();
        for (int v : m) {
            String c = String.format(Locale.US, "%02d:%02d", v / 60 % 24, v % 60); plain.append(plain.length() > 0 ? ", " : "").append(c); int left = v - now;
            if (!today) next.add(c); else if (left < 0) past.add(c + ", geçti");
            else next.add(c + (next.isEmpty() ? ", sıradaki sefer" : "") + (left == 0 ? ", şimdi" : left < 60 ? ", " + left + " dakika sonra" : next.isEmpty() ? ", " + left / 60 + " saat " + left % 60 + " dakika sonra" : ""));
        }
        if (m.isEmpty()) { say("Bu durak için saat bilgisi yok."); return; }
        if (today && next.isEmpty()) next.add("Bugün başka sefer yok");
        next.addAll(past); String name = hat + ", " + stops.get(i).ad + ", " + DAYS[day] + (EgoApi.bothWays(stops, i, day) ? ", gidiş ve dönüş saatleri birlikte" : "");
        new AlertDialog.Builder(this).setTitle(name + ", " + m.size() + " sefer").setItems(next.toArray(new String[0]), null)
                .setNeutralButton("Gönder", (d, w) -> share(name + " saatleri: " + plain)).setPositiveButton("Geri", (d, w) -> timetableStops(day)).setNegativeButton("Kapat", null).show();
    }

    // --- Kayıtlı yerler: yalnızca telefonda durur ---
    private JSONArray places() { try { return new JSONArray(pref.getString("yerlerim", "[]")); } catch (JSONException e) { return new JSONArray(); } }
    private static int indexOf(JSONArray a, String ad) { for (int i = 0; i < a.length(); i++) if (Names.fold(a.optJSONObject(i).optString("ad")).equals(Names.fold(ad))) return i; return -1; }
    private void storePlaces(JSONArray a) { pref.edit().putString("yerlerim", a.toString()).apply(); }

    private void savePlace(Location l) {
        int acc = l.hasAccuracy() ? Math.round(l.getAccuracy()) : -1;
        String m = acc < 0 ? "Konum alındı." : "Konum alındı, sapma payı " + acc + " metre." + (acc > 40 ? " Bu fazla. Dışarı çıkıp ya da pencereye yaklaşıp yeniden denemeniz iyi olur." : "");
        say(m); EditText q = new EditText(this); q.setHint("Bu yerin adı, örneğin Ev"); q.setSingleLine();
        new AlertDialog.Builder(this).setTitle("Bulunduğum yeri kaydet").setMessage(m).setView(q).setPositiveButton("Kaydet", (d, w) -> {
            String ad = q.getText().toString().trim();
            if (ad.isEmpty()) { say("Ad yazılmadığı için kaydedilmedi."); return; }
            try {
                JSONObject o = new JSONObject().put("ad", ad).put("adres", "").put("lat", l.getLatitude()).put("lng", l.getLongitude()); JSONArray a = places(); int i = indexOf(a, ad);
                if (i < 0) { storePlaces(a.put(o)); say(ad + " kaydedildi."); return; }
                new AlertDialog.Builder(this).setTitle(ad + " adıyla bir yer zaten kayıtlı").setPositiveButton("Yeni konumla değiştir", (e, z) -> { try { a.put(i, o); storePlaces(a); say(ad + " yeni konumla değiştirildi."); } catch (JSONException x) { say("Kaydedilemedi."); } })
                        .setNegativeButton("Eskisi kalsın", (e, z) -> say("Eski kayıt duruyor.")).show();
            } catch (JSONException e) { say("Kaydedilemedi."); }
        }).setNeutralButton("Konumu yeniden al", (d, w) -> locate(this::savePlace)).setNegativeButton("Vazgeç", null).show();
    }

    // --- Google Haritalar'dan yer alma ---
    private void importPlaces() {
        new AlertDialog.Builder(this).setTitle("Google Haritalar'dan yer aktar").setItems(new String[]{"Tek yer aktarma, nasıl yapılır", "Bütün yerleri aktarma, nasıl yapılır", "İndirdiğim dosyayı seç"}, (d, i) -> {
            if (i == 0) new AlertDialog.Builder(this).setTitle("Tek yer aktarma").setMessage("1. Google Haritalar'da yeri açın.\n2. Paylaş düğmesine basın.\n3. Çıkan listeden EGO Sesli Durak uygulamasını seçin. Listede yoksa Diğer ya da Daha fazla düğmesine basın.\n4. Açılan pencerede Kaydet deyin.")
                    .setPositiveButton("Google Haritalar'ı aç", (e, w) -> { Intent m = getPackageManager().getLaunchIntentForPackage("com.google.android.apps.maps"); if (m == null) say("Google Haritalar telefonda bulunamadı."); else startActivity(m); }).setNegativeButton("Kapat", null).show();
            else if (i == 1) new AlertDialog.Builder(this).setTitle("Bütün yerleri aktarma").setMessage("Google bütün kayıtlı yerleri ancak dosya olarak verir.\n\n1. Google'ın indirme sayfasını açın, Haritalar'da kullandığınız hesapla girin.\n2. Tüm seçimleri kaldırın.\n3. Şu üçünü işaretleyin: Kaydedilenler, Haritalar (yerleriniz), Haritalar.\n4. Sonraki adıma geçin, dışa aktarmayı oluşturun.\n5. Google e-posta gönderince dosyayı telefona indirin.\n6. Buraya dönüp İndirdiğim dosyayı seç deyin. Zip dosyasını açmanız gerekmez.")
                    .setPositiveButton("İndirme sayfasını aç", (e, w) -> { try { startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://takeout.google.com/"))); } catch (ActivityNotFoundException x) { say("İnternet tarayıcısı bulunamadı."); } }).setNegativeButton("Kapat", null).show();
            else try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 8); } catch (ActivityNotFoundException e) { say("Dosya seçici açılamadı."); }
        }).setNegativeButton("Vazgeç", null).show();
    }

    private void readFile(android.net.Uri u) {
        say("Dosya okunuyor.");
        new Thread(() -> {
            List<PlaceImport.Item> r = null; String err = "Dosya okunamadı.";
            try (java.io.InputStream in = getContentResolver().openInputStream(u)) { if (in != null) r = PlaceImport.read(in, "dosya"); } catch (java.io.IOException | RuntimeException e) { if (e.getMessage() != null && e.getMessage().startsWith("Dosya çok")) err = e.getMessage(); }
            List<PlaceImport.Item> q = r; String m = err;
            runOnUiThread(() -> {
                if (isFinishing()) return; if (q == null) { say(m); return; }
                if (q.isEmpty()) { say("Bu dosyada kayıtlı yer bulunamadı. Google'dan indirdiğiniz zip dosyasını seçtiğinizden emin olun."); return; }
                choosePlaces(q);
            });
        }).start();
    }
    private void choosePlaces(List<PlaceImport.Item> all) {
        java.text.Collator tr = java.text.Collator.getInstance(new Locale("tr", "TR")); all.sort((x, y) -> tr.compare(x.ad, y.ad));
        JSONArray have = places(); List<PlaceImport.Item> n = new ArrayList<>(); for (PlaceImport.Item x : all) { int k = indexOf(have, x.ad); if (k < 0 || x.known() && TripEngine.dist(place(have.optJSONObject(k)).lat, place(have.optJSONObject(k)).lng, x.lat, x.lng) > 100) n.add(x); }
        if (n.isEmpty()) { say("Dosyadaki " + all.size() + " yer zaten kayıtlı."); return; }
        String head = n.size() + " yeni yer bulundu" + (n.size() < all.size() ? ", " + (all.size() - n.size()) + " yer zaten kayıtlı" : ""); say(head + ".");
        new AlertDialog.Builder(this).setTitle(head).setItems(new String[]{"Hepsini aktar", "Aktarılacakları seç"}, (d, i) -> {
            if (i == 0) { resolve(n); return; }
            boolean[] on = new boolean[n.size()]; String[] t = new String[n.size()]; for (int k = 0; k < t.length; k++) t[k] = n.get(k).ad + (n.get(k).adres.isEmpty() ? "" : ", " + n.get(k).adres);
            new AlertDialog.Builder(this).setTitle("Aktarılacak yerleri işaretleyin").setMultiChoiceItems(t, on, (e, k, c) -> on[k] = c).setPositiveButton("Aktar", (e, w) -> {
                List<PlaceImport.Item> s = new ArrayList<>(); for (int k = 0; k < on.length; k++) if (on[k]) s.add(n.get(k)); if (s.isEmpty()) say("Hiç yer işaretlenmedi."); else resolve(s);
            }).setNegativeButton("Vazgeç", null).show();
        }).setNegativeButton("Vazgeç", null).show();
    }
    /** Google listelerinde konum yoktur; bunlar adlarından aranır. */
    private void resolve(List<PlaceImport.Item> l) {
        int need = 0; for (PlaceImport.Item x : l) if (!x.known()) need++;
        say(need == 0 ? "Yerler kaydediliyor." : need + " yerin konumu adından aranıyor. Uygulamayı kapatmayın.");
        new Thread(() -> {
            int k = 0;
            for (PlaceImport.Item x : l) { if (isFinishing()) return; if (x.known()) continue; Planner.geocode(this, x); if (++k % 20 == 0) { int c = k; runOnUiThread(() -> say(c + " yere bakıldı.")); } }
            runOnUiThread(() -> {
                JSONArray a = places(); int ok = 0, rough = 0; StringBuilder rl = new StringBuilder(), no = new StringBuilder();
                for (PlaceImport.Item x : l) {
                    if (!x.known()) { no.append("\n").append(x.ad); continue; }
                    try { put(a, x, x.ad); ok++; if (x.rough) { rough++; rl.append("\n").append(x.ad).append(x.adres.isEmpty() ? "" : ", " + x.adres); } } catch (JSONException e) { no.append("\n").append(x.ad); }
                }
                storePlaces(a); String s = ok + " yer kaydedildi." + (rough > 0 ? " " + rough + " tanesinin konumu yaklaşık." : "") + (no.length() > 0 ? " " + (l.size() - ok) + " yer bulunamadı." : ""); say(s); if (isFinishing()) return;
                new AlertDialog.Builder(this).setTitle("Aktarma bitti").setMessage(s + (rough > 0 ? "\n\nKonumu adından bulunanlar. Yanlış yer olabilir, gitmeden önce adresini kontrol edin:" + rl : "") + (no.length() > 0 ? "\n\nBulunamayanlar. Bunları Haritalar'da açıp tek tek paylaşabilirsiniz:" + no : "")).setPositiveButton("Tamam", null).show();
            });
        }).start();
    }
    /** Aynı adda başka bir yer varsa adın sonuna sayı eklenir. */
    private static void put(JSONArray a, PlaceImport.Item x, String ad) throws JSONException {
        String n = ad; for (int k = 2; indexOf(a, n) >= 0; k++) n = ad + " " + k;
        a.put(new JSONObject().put("ad", n).put("adres", x.adres).put("lat", x.lat).put("lng", x.lng).put("yak", x.rough));
    }

    /** Google Haritalar'da Paylaş denince gelen yer. */
    private void received(String text) {
        String u = PlaceImport.url(text); PlaceImport.Item n = PlaceImport.shared(text);
        if (u.isEmpty() && n.ad.isEmpty()) { say("Paylaşılan metinde yer bulunamadı."); return; }
        if (!u.isEmpty() && !PlaceImport.google(u)) { say("Bu bağlantı Google Haritalar bağlantısı değil."); return; }
        say("Paylaşılan yer okunuyor.");
        new Thread(() -> {
            boolean list = false, net = false;
            if (!u.isEmpty()) try { String full = Planner.expand(u); list = PlaceImport.isList(full); if (!list) PlaceImport.link(full, n); } catch (java.io.IOException e) { net = true; }
            boolean l = list, off = net, ok = !l && Planner.geocode(this, n);
            runOnUiThread(() -> {
                if (isFinishing()) return;
                if (l) { say("Bir liste paylaştınız. Listeleri dosyayla aktarabilirsiniz: Google Haritalar'dan yer aktar düğmesine basın."); return; }
                if (!ok) { say(off ? "Google bağlantısı açılamadı. İnternetinizi kontrol edip yeniden paylaşın." : (n.ad.isEmpty() ? "Yerin" : n.ad + " için") + " konum bulunamadı."); return; }
                String m = (n.adres.isEmpty() ? "" : n.adres + ". ") + (n.rough ? "Konumu adından bulundu, yaklaşık olabilir." : "Konumu Google Haritalar'dan alındı."); say((n.ad.isEmpty() ? "Yer bulundu. " : n.ad + ". ") + m);
                EditText q = new EditText(this); q.setHint("Yerin adı"); q.setSingleLine(); q.setText(n.ad); q.setSelectAllOnFocus(true);
                new AlertDialog.Builder(this).setTitle("Paylaşılan yer").setMessage(m).setView(q).setPositiveButton("Kaydet", (d, w) -> {
                    String ad = q.getText().toString().trim(); if (ad.isEmpty()) ad = "Adsız yer"; JSONArray a = places(); int k = indexOf(a, ad);
                    try {
                        if (k >= 0 && TripEngine.dist(place(a.getJSONObject(k)).lat, place(a.getJSONObject(k)).lng, n.lat, n.lng) < 30) { say(ad + " zaten kayıtlı."); return; }
                        put(a, n, ad); storePlaces(a); say(a.getJSONObject(a.length() - 1).getString("ad") + " kaydedildi. Kayıtlı yerlerim bölümünde bulabilirsiniz.");
                    } catch (JSONException e) { say("Kaydedilemedi."); }
                }).setNeutralButton("Şimdi git", (d, w) -> { Planner.Place p = new Planner.Place(); String ad = q.getText().toString().trim(); p.ad = ad.isEmpty() ? "Paylaşılan yer" : ad; p.adres = n.adres; p.lat = n.lat; p.lng = n.lng; p.yak = n.rough; chooseMode(p); }).setNegativeButton("Vazgeç", null).show();
            });
        }).start();
    }

    private void myPlaces() { myPlaces(""); }
    private void myPlaces(String ara) {
        JSONArray a = places(); String ff = Names.fold(ara);
        if (a.length() == 0) { say("Kayıtlı yer yok. Bulunduğum yeri kaydet ya da Google Haritalar'dan yer aktar düğmesiyle ekleyebilirsiniz."); return; }
        List<Integer> ix = new ArrayList<>(); for (int i = 0; i < a.length(); i++) if (Names.fold(a.optJSONObject(i).optString("ad")).contains(ff)) ix.add(i);
        if (ix.isEmpty()) { say(ara + " adında kayıtlı yer yok."); return; }
        java.text.Collator tr = java.text.Collator.getInstance(new Locale("tr", "TR")); ix.sort((x, y) -> tr.compare(a.optJSONObject(x).optString("ad"), a.optJSONObject(y).optString("ad")));
        String[] t = new String[ix.size()]; for (int i = 0; i < t.length; i++) { JSONObject o = a.optJSONObject(ix.get(i)); t[i] = o.optString("ad") + (o.optBoolean("yak") ? ", konumu yaklaşık" : ""); }
        AlertDialog.Builder b = new AlertDialog.Builder(this).setTitle(ara.isEmpty() ? "Kayıtlı yerlerim, " + t.length + " yer"   : ara + " için " + t.length + " yer").setItems(t, (d, z0) -> { int i = ix.get(z0);
            Planner.Place p = place(a.optJSONObject(i));
            new AlertDialog.Builder(this).setTitle(p.ad).setItems(new String[]{"Buraya git", "Google Haritalar'da yürü", "Konumunu birine gönder", "Adını değiştir", "Sil"}, (e, w) -> {
                if (w == 0) chooseMode(p);
                else if (w == 1) { try { startActivity(Notes.mapsWalk(p.lat, p.lng)); } catch (ActivityNotFoundException x) { say("Google Haritalar telefonda bulunamadı."); } }
                else if (w == 2) share(p.ad + ": https://www.google.com/maps/search/?api=1&query=" + p.lat + "," + p.lng);
                else if (w == 3) {
                    EditText q = new EditText(this); q.setSingleLine(); q.setText(p.ad); q.setSelectAllOnFocus(true);
                    new AlertDialog.Builder(this).setTitle("Yeni ad").setView(q).setPositiveButton("Kaydet", (f, z) -> {
                        String n = q.getText().toString().trim(); int k = indexOf(a, n);
                        if (n.isEmpty() || k >= 0 && k != i) { say(n.isEmpty() ? "Ad boş olamaz." : n + " adı başka bir yerde kullanılıyor."); return; }
                        try { a.getJSONObject(i).put("ad", n); storePlaces(a); say("Yeni adı " + n + "."); } catch (JSONException x) { say("Değiştirilemedi."); }
                    }).setNegativeButton("Vazgeç", null).show();
                } else new AlertDialog.Builder(this).setTitle(p.ad + " silinsin mi?").setPositiveButton("Sil", (f, z) -> { a.remove(i); storePlaces(a); say(p.ad + " silindi."); }).setNegativeButton("Vazgeç", null).show();
            }).setNegativeButton("Vazgeç", null).show();
        }).setNegativeButton("Kapat", null);
        if (a.length() > 8) b.setNeutralButton("Ada göre bul", (d, w) -> { EditText q = new EditText(this); q.setHint("Yerin adı"); q.setSingleLine(); new AlertDialog.Builder(this).setTitle("Ada göre bul").setView(q).setPositiveButton("Bul", (e, z) -> myPlaces(q.getText().toString().trim())).setNegativeButton("Vazgeç", null).show(); });
        b.show();
    }

    /** Bütün EGO hatları; telefona yüklenmiş olanlar en üstte. Numara ya da semt yazarak daraltılır. */
    private void pickLine(boolean fresh) {
        say("Hat listesi açılıyor.");
        new Thread(() -> {
            try {
                List<String[]> all = EgoApi.lines(this, fresh), top = new ArrayList<>(), rest = new ArrayList<>();
                for (String[] x : all) if (EgoApi.has(this, x[0])) top.add(new String[]{x[0], x[1] + ", telefonda yüklü"}); else rest.add(x);
                top.addAll(rest); runOnUiThread(() -> { if (!isFinishing()) lineList(top); });
            } catch (Exception e) { String m = EgoApi.why(this); runOnUiThread(() -> say("Hat listesi alınamadı. " + m)); }
        }).start();
    }
    private void lineList(List<String[]> all) {
        LinearLayout v = new LinearLayout(this); v.setOrientation(LinearLayout.VERTICAL);
        EditText q = new EditText(this); q.setHint("Numara ya da semt yazarak arayın"); q.setSingleLine(); v.addView(q);
        TextView count = new TextView(this); count.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE); count.setText(all.size() + " hat"); v.addView(count);
        ListView lv = new ListView(this); v.addView(lv); List<String[]> shown = new ArrayList<>(all); List<String> t = new ArrayList<>(); for (String[] x : all) t.add(x[1]);
        ArrayAdapter<String> ad = new ArrayAdapter<>(this, android.R.layout.simple_list_item_1, t); lv.setAdapter(ad);
        AlertDialog d = new AlertDialog.Builder(this).setTitle("Hat seçin").setView(v).setNeutralButton("Listeyi yenile", (x, w) -> pickLine(true)).setNegativeButton("Vazgeç", null).create();
        q.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            public void onTextChanged(CharSequence s, int a, int b, int c) {}
            public void afterTextChanged(Editable e) {
                String f = Names.fold(e.toString().trim()); boolean num = f.matches("\\d.*"); String[] w = f.split("[\\s,-]+"); shown.clear(); List<String> n = new ArrayList<>();
                for (String[] x : all) {
                    boolean ok; if (num) ok = x[0].startsWith(f); else { String z = Names.fold(x[1]); ok = true; for (String k : w) if (!z.contains(k)) ok = false; }
                    if (ok) { shown.add(x); n.add(x[1]); }
                }
                ad.clear(); ad.addAll(n); count.setText(n.isEmpty() ? "Hat bulunamadı" : n.size() + " hat");
            }
        });
        lv.setOnItemClickListener((a, b, pos, id) -> { String k = shown.get(pos)[0]; d.dismiss(); hatBox.setText(k); loadLine(false); });
        d.show(); say("");
    }

    /** Önce yalnızca asıl yerler; duraklar, kapılar ve benzer adlılar son satırın arkasındadır. */
    private void results(List<Planner.Place> r, boolean all) {
        List<Planner.Place> l = new ArrayList<>(); for (Planner.Place p : r) if (p.main != all) l.add(p); if (l.isEmpty()) l.addAll(r);
        List<String> t = new ArrayList<>(); for (Planner.Place p : l) t.add(p.label); int rest = r.size() - l.size(); if (!all && rest > 0) t.add("Diğer sonuçları göster, " + rest + " tane");
        say(all ? l.size() + " başka sonuç." : l.size() == 1 ? "Bulundu: " + l.get(0).label + "." : l.size() + " yer bulundu.");
        AlertDialog.Builder b = new AlertDialog.Builder(this).setTitle(all ? "Diğer sonuçlar" : l.size() == 1 ? "Bulunan yer" : "Hangisi?").setItems(t.toArray(new String[0]), (d, i) -> { if (i < l.size()) chooseMode(l.get(i)); else results(r, true); }).setNegativeButton("Vazgeç", null);
        if (all) b.setNeutralButton("Geri", (d, w) -> results(r, false)); b.show();
    }

    private void find(String q) {
        if (q.length() < 2) { say("Bir yer adı ya da adres yazın."); return; }
        say(q + " aranıyor.");
        new Thread(() -> {
            try {
                List<Planner.Place> r = Planner.search(this, q);
                runOnUiThread(() -> {
                    if (isFinishing()) return;
                    if (r.isEmpty()) { say(q + " bulunamadı. Mahalle ve sokak adını yazarak ya da yakındaki bilinen bir yeri yazarak deneyin."); return; }
                    results(r, false);
                });
            } catch (Exception e) { runOnUiThread(() -> say("Arama yapılamadı. İnternet bağlantınızı denetleyin.")); }
        }).start();
    }

    private void replan() {
        String s = pref.getString("hedef", null);
        if (s == null) { say("Henüz bir hedef seçmediniz."); return; }
        try { Planner.Place p = place(new JSONObject(s)); chooseMode(p); } catch (JSONException e) { say("Hedef okunamadı."); }
    }

    private void chooseMode(Planner.Place p) {
        new AlertDialog.Builder(this).setTitle(p.ad + "." + (p.yak ? " Konumu yaklaşık." : "") + " Nasıl gideceksiniz?").setItems(new String[]{"Toplu taşımayla", "Yürüyerek"}, (d, i) -> withLocation(() -> { remember(p); if (i == 0) goTo(p); else walkTo(p); })).setNegativeButton("Vazgeç", null).show();
    }

    /** Yaya modu: kendi yolları ve haritadaki yollar, uzunluğu ve dönüş sayısıyla. */
    private void walkTo(Planner.Place p) {
        locate(l -> {
            say(p.ad + " için yürüyüş yolu aranıyor."); double la = l.getLatitude(), ln = l.getLongitude();
            new Thread(() -> {
                List<Planner.Route> r = new ArrayList<>(); try { r.addAll(Planner.walks(this, la, ln, p)); } catch (Exception ignored) { }
                runOnUiThread(() -> {
                    if (isFinishing()) return;
                    List<String> t = new ArrayList<>(); for (Planner.Route x : r) t.add(x.summary());
                    t.add("Google Haritalar'da yürü"); t.add("Yalnızca yönünü ve uzaklığını söyle");
                    say(r.isEmpty() ? "Sokak yolu bulunamadı." : r.size() + " yürüyüş yolu bulundu." + (l.hasAccuracy() && l.getAccuracy() > 30 ? " Konumunuz " + Math.round(l.getAccuracy()) + " metre şaşabilir, dışarı çıkınca yeniden arayın." : ""));
                    new AlertDialog.Builder(this).setTitle(p.ad + " için yürüyüş").setItems(t.toArray(new String[0]), (d, i) -> {
                        if (i < r.size()) { walkDetail(r.get(i), p, la, ln); return; }
                        if (i == r.size()) { try { startActivity(Notes.mapsWalk(p.lat, p.lng)); } catch (ActivityNotFoundException e) { say("Google Haritalar telefonda bulunamadı."); } return; }
                        startForegroundService(new Intent(this, WalkService.class).putExtra("lat", p.lat).putExtra("lng", p.lng).putExtra("ad", p.ad.replace(" durağı", "")));
                    }).setNegativeButton("Vazgeç", null).show();
                });
            }).start();
        });
    }
    private void walkDetail(Planner.Route r, Planner.Place p, double la, double ln) {
        new AlertDialog.Builder(this).setTitle("Yürüyüş yolu").setMessage(r.summary()).setPositiveButton("Yürüyüşü başlat", (d, w) -> launch(r, p, false, la, ln, false))
                .setNeutralButton("Evde dene", (d, w) -> launch(r, p, true, la, ln, false)).setNegativeButton("Vazgeç", null).show();
    }

    // --- Kendi yolunu kaydetme ---
    private void recordLabel() { rec.setText(RecordService.running ? "Yol kaydını bitir" : "Yürüdüğüm yolu kaydet"); }
    @Override protected void onResume() { super.onResume(); if (rec != null) recordLabel(); }

    private void recordPath() {
        if (!RecordService.running) {
            new AlertDialog.Builder(this).setTitle("Yürüdüğüm yolu kaydet").setMessage("Kapının önüne, açık havaya çıkın ve Başlat düğmesine basın. Hazır denince her zamanki yolunuzdan yürüyün. Hedefe varınca uygulamayı açıp Yol kaydını bitir düğmesine basın. İlk kaydı yanınızda biri varken yapmanız iyi olur.")
                    .setPositiveButton("Başlat", (d, w) -> withLocation(() -> { startForegroundService(new Intent(this, RecordService.class)); rec.setText("Yol kaydını bitir"); say("Yol kaydı açıldı."); })).setNegativeButton("Vazgeç", null).show();
            return;
        }
        List<double[]> raw; synchronized (RecordService.raw) { raw = new ArrayList<>(RecordService.raw); }
        stopService(new Intent(this, RecordService.class)); rec.setText("Yürüdüğüm yolu kaydet");
        List<double[]> p = Track.clean(raw); double m = Track.length(p);
        if (p.size() < 2 || m < 20) { say("Yol kaydedilemedi. Yeterli konum alınamadı ya da yol çok kısa."); return; }
        EditText q = new EditText(this); q.setHint("Yolun adı, örneğin Evden durağa"); q.setSingleLine(); String t = WalkGuide.m(m); say("Yol kaydı bitti, " + t + ".");
        new AlertDialog.Builder(this).setTitle("Yol kaydı bitti, " + t).setView(q).setCancelable(false).setPositiveButton("Devam", (d, w) -> {
            String ad = q.getText().toString().trim(); if (ad.isEmpty()) ad = "Yolum " + (Planner.myPaths(this).length() + 1); String name = ad; double[] e = p.get(p.size() - 1); say("Yakındaki duraklara bakılıyor.");
            new Thread(() -> {
                List<Planner.Place> near = new ArrayList<>(); try { near.addAll(EgoApi.nearStops(e[0], e[1], 60)); } catch (Exception ignored) { }
                runOnUiThread(() -> {
                    if (isFinishing()) return; if (near.isEmpty()) { askSide(name, p, null); return; }
                    String[] s = new String[near.size() + 1]; for (int i = 0; i < near.size(); i++) s[i] = near.get(i).ad + ", " + near.get(i).adres; s[near.size()] = "Durağa çıkmıyor";
                    new AlertDialog.Builder(this).setTitle("Bu yol hangi durağa çıkıyor?").setItems(s, (x, i) -> askSide(name, p, i < near.size() ? near.get(i) : null)).setCancelable(false).show();
                });
            }).start();
        }).setNegativeButton("Kaydetme", (d, w) -> say("Yol kaydedilmedi.")).show();
    }
    private void askSide(String ad, List<double[]> p, Planner.Place stop) {
        String[] v = {"sol", "sağ", "karşı", ""};
        new AlertDialog.Builder(this).setTitle((stop == null ? "Hedef" : stop.ad + " durağı") + " yürürken hangi tarafınızda kalıyor?").setItems(new String[]{"Sol tarafımda", "Sağ tarafımda", "Tam karşımda", "Bilmiyorum"}, (d, i) -> {
            try {
                JSONArray a = Planner.myPaths(this); JSONObject o = new JSONObject().put("ad", ad).put("yan", v[i]).put("pts", Planner.json(p)); if (stop != null) o.put("kod", stop.kod).put("durak", stop.ad);
                pref.edit().putString("yollarim", a.put(o).toString()).apply(); say(ad + " yolu kaydedildi, " + WalkGuide.m(Track.length(p)) + ".");
            } catch (JSONException e) { say("Yol kaydedilemedi."); }
        }).setCancelable(false).show();
    }
    private void myPaths() {
        JSONArray a = Planner.myPaths(this); if (a.length() == 0) { say("Kayıtlı yol yok. Yürüdüğüm yolu kaydet düğmesiyle ekleyebilirsiniz."); return; }
        String[] t = new String[a.length()]; for (int i = 0; i < t.length; i++) t[i] = a.optJSONObject(i).optString("ad") + ", " + WalkGuide.m(Track.length(Planner.pts(a.optJSONObject(i))));
        new AlertDialog.Builder(this).setTitle("Kayıtlı yollarım").setItems(t, (d, i) -> new AlertDialog.Builder(this).setTitle(t[i]).setItems(new String[]{"Bu yoldan git", "Ters yönde git", "Sil"}, (e, w) -> {
            if (w == 2) { new AlertDialog.Builder(this).setTitle(t[i] + " silinsin mi?").setPositiveButton("Sil", (f, z) -> { a.remove(i); pref.edit().putString("yollarim", a.toString()).apply(); say("Yol silindi."); }).setNegativeButton("Vazgeç", null).show(); return; }
            try { Planner.Route r = Planner.path(a.getJSONObject(i), w == 1); Leg g = r.legs.get(0); Planner.Place p = new Planner.Place(); p.ad = g.to; p.lat = g.lat; p.lng = g.lng; withLocation(() -> walkDetail(r, p, 0, 0)); } catch (JSONException x) { say("Yol okunamadı."); }
        }).setNegativeButton("Vazgeç", null).show()).setNegativeButton("Kapat", null).show();
    }

    private void remember(Planner.Place p) {
        try {
            JSONObject o = new JSONObject().put("kod", p.kod).put("yak", p.yak).put("ad", p.ad).put("adres", p.adres).put("lat", p.lat).put("lng", p.lng); JSONArray old = new JSONArray(pref.getString("yerler", "[]")), n = new JSONArray().put(o);
            for (int i = 0; i < old.length() && n.length() < 8; i++) if (!old.getJSONObject(i).optString("ad").equals(p.ad)) n.put(old.getJSONObject(i));
            pref.edit().putString("hedef", o.toString()).putString("yerler", n.toString()).apply();
        } catch (JSONException ignored) { }
    }

    private void goTo(Planner.Place p) {
        locate(l -> {
            say(p.ad + " için yol aranıyor.");
            new Thread(() -> {
                try {
                    List<Planner.Route> r = new ArrayList<>(); double la = l.getLatitude(), ln = l.getLongitude();
                    r.addAll(Planner.plan(this, la, ln, p));
                    runOnUiThread(() -> {
                        if (isFinishing()) return;
                        if (r.isEmpty()) {
                            say("Buradan " + p.ad + " için toplu taşıma yolu bulunamadı.");
                            return;
                        }
                        String[] t = new String[r.size()]; for (int i = 0; i < t.length; i++) t[i] = r.get(i).summary();
                        say(r.size() + " yol bulundu." + (Planner.noTimes ? " EGO yanıt vermediği için otobüslü yollar eksik olabilir. Google önerileri düğmesini deneyin." : ""));
                        new AlertDialog.Builder(this).setTitle(p.ad + " için yollar").setItems(t, (d, i) -> { Planner.Route x = r.get(i); if (x.legs.size() == 1 && x.legs.get(0).type == Leg.WALK) walkTo(p); else detail(x, p, la, ln); }).setNeutralButton("Google önerileri", (d, i) -> openMaps(true)).setNegativeButton("Vazgeç", null).show();
                    });
                } catch (Planner.NoTimes e) {
                    runOnUiThread(() -> { if (isFinishing()) return; say("");
                        new AlertDialog.Builder(this).setTitle("Otobüs saatleri alınamadı").setMessage(EgoApi.why(this) + " Bu yüzden otobüslü yol gösteremiyorum. Google Haritalar'ın toplu taşıma önerilerini açabilirsiniz.")
                                .setPositiveButton("Google önerileri", (d, w) -> openMaps(true)).setNegativeButton("Kapat", null).show(); });
                } catch (Exception e) { runOnUiThread(() -> say("Yol tarifi alınamadı. Yol tarifi sunucusuna ulaşılamıyor, biraz sonra yeniden deneyin.")); }
            }).start();
        });
    }

    /** Yürüyüşler gerçek yaya yoluyla hesaplandıktan sonra gösterilir ki okunan metreler yoldakiyle aynı olsun. */
    private void detail(Planner.Route r, Planner.Place p, double la, double ln) {
        say("Yürüyüş yolu hesaplanıyor.");
        new Thread(() -> {
            Planner.Route n = r;
            try { int t = r.transfers; n = Planner.route(Planner.detailWalks(this, r.raw, la, ln), p.ad); n.transfers = t; } catch (JSONException ignored) { }
            Planner.Route q = n;
            runOnUiThread(() -> {
                if (isFinishing()) return;
                say("Yolun ayrıntısı açıldı.");
                new AlertDialog.Builder(this).setTitle("Yolun ayrıntısı").setMessage(q.detail()).setPositiveButton("Yönlendirmeyi başlat", (d, w) -> launch(q, p, false, la, ln, true))
                        .setNeutralButton("Evde dene", (d, w) -> launch(q, p, true, la, ln, true)).setNegativeButton("Vazgeç", null).show();
            });
        }).start();
    }

    private void launch(Planner.Route r, Planner.Place p, boolean sim, double la, double ln, boolean mayGoogle) {
        say("Yürüyüş yolu hazırlanıyor.");
        boolean maps = mayGoogle && !sim && pref.getBoolean("google", true) && Notes.hasMaps(this);
        new Thread(() -> {
            try { Planner.save(this, Planner.detailWalks(this, r.raw, la, ln), p); } catch (Exception e) { runOnUiThread(() -> say("Yönlendirme başlatılamadı.")); return; }
            runOnUiThread(() -> {
                if (isFinishing()) return;
                stopService(new Intent(this, WaitService.class)); stopService(new Intent(this, WalkService.class));
                startForegroundService(new Intent(this, TripService.class).putExtra("plan", true).putExtra("deneme", sim).putExtra("google", maps)); say(p.ad + " için yönlendirme başladı."); openTrip();
                Leg f = null; for (Leg x : r.legs) if (!x.trivial()) { f = x; break; }
                if (maps && f != null && f.type == Leg.WALK && !f.own) { double a = f.lat, b = f.lng; new Handler(Looper.getMainLooper()).postDelayed(() -> { try { startActivity(Notes.mapsWalk(a, b)); } catch (ActivityNotFoundException e) { say("Google Haritalar açılamadı."); } }, 1200); }
            });
        }).start();
    }

    private void record() {
        String t;
        try (Scanner c = new Scanner(openFileInput("kayit.txt"), "UTF-8").useDelimiter("\\A")) { t = c.hasNext() ? c.next() : ""; } catch (java.io.IOException e) { t = ""; }
        if (t.isEmpty()) { say("Henüz kayıt yok. Kayıt, yolculuk bitince ya da Durdur düğmesine basınca oluşur."); return; }
        String u = t;
        new AlertDialog.Builder(this).setTitle("Son yolculuğun kaydı").setMessage(t).setPositiveButton("Gönder", (d, w) -> share(u)).setNegativeButton("Kapat", null).show();
    }

    private void sources() {
        new AlertDialog.Builder(this).setTitle("Veri kaynakları").setMessage("Canlı otobüs ve durak bilgisi: EGO Genel Müdürlüğü.\n\nToplu taşıma yolları: Transitous, transitous.org. Yaya yolu: Valhalla, FOSSGIS sunucusu. İsterseniz yürüyüşü Google Haritalar anlatır.\n\nHarita ve adres verisi: OpenStreetMap katkıcıları, openstreetmap.org/copyright. Adres araması: Photon ve telefonunuzun adres servisi.\n\n"
                + "Yol ararken bulunduğunuz konum Transitous ve FOSSGIS sunucularına, yazdığınız yer adı adres servislerine gönderilir. Google Haritalar'dan aktarılan yerler telefonda kalır; konumu olmayanların adı adres servislerinde aranır. Uygulama bunları başka yere göndermez.")
                .setPositiveButton("Kapat", null).setNeutralButton("Transitous kaynak sayfası", (d, w) -> startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://transitous.org/sources/")))).show();
    }

    private void share(String text) {
        startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), "Kime haber verilsin?"));
    }

    private void addTransfer() {
        if (legs.length() > 0) { legs = new JSONArray(); refresh(); say("Aktarma kaldırıldı."); return; }
        if (stops == null || from < 0 || to < 0) { say("Önce ilk otobüsün hattını, biniş ve iniş durağını seçin."); return; }
        legs.put(legNow()); String first = stops.get(to).ad;
        from = to = -1; refresh();
        say("İlk otobüs tamam, " + first + " durağında ineceksiniz. Şimdi ikinci hattın numarasını yazıp yükleyin, sonra duraklarını seçin.");
        hatBox.setText(""); hatBox.requestFocus();
    }

    private JSONObject legNow() {
        try { return new JSONObject().put("hat", hat).put("bin", stops.get(from).kod).put("in", stops.get(to).kod).put("bi", from).put("ii", to)
                .put("ad", hat + ", " + stops.get(from).ad + " durağından " + stops.get(to).ad + " durağına"); }
        catch (JSONException e) { throw new IllegalStateException(e); }
    }

    private void fixStop(Location l) {
        if (!ready()) return;
        if (!l.hasAccuracy() || l.getAccuracy() > 25) { say("Konum yeterince kesin değil. Açık havada biraz bekleyip yeniden deneyin."); return; }
        List<Integer> idx = new ArrayList<>(); List<String> t = new ArrayList<>();
        for (int i = 0; i < stops.size(); i++) if (stops.get(i).hasPos() && away(l, i) < 500) idx.add(i);
        idx.sort(Comparator.comparingDouble(i -> away(l, i)));
        if (idx.isEmpty()) { say("500 metre içinde bu hattın durağı yok."); return; }
        for (int i : idx) t.add(label(i) + ", " + Math.round(away(l, i)) + " metre");
        list("Hangi duraktasınız?", idx, t, i -> new AlertDialog.Builder(this).setTitle(stops.get(i).ad)
            .setMessage("Durağın konumu " + Math.round(away(l, i)) + " metre kaydırılacak. Şu anda tam durakta mısınız?")
            .setPositiveButton("Evet, düzelt", (d, w) -> {
                Stop s = stops.get(i);
                try { EgoApi.fix(this, s.kod, l.getLatitude(), l.getLongitude()); } catch (Exception e) { say("Kaydedilemedi."); return; }
                for (Stop x : stops) if (x.kod.equals(s.kod)) { x.lat = l.getLatitude(); x.lng = l.getLongitude(); }
                if (TripService.running) startService(new Intent(this, TripService.class).setAction(TripService.RELOAD).putExtra("kod", s.kod).putExtra("lat", l.getLatitude()).putExtra("lng", l.getLongitude()));
                say(s.ad + " durağının konumu düzeltildi.");
            }).setNegativeButton("Vazgeç", null).show());
    }

    private void help() {
        new AlertDialog.Builder(this).setTitle("Nasıl kullanılır?").setMessage(
            "Bir yere gitmek için: Nereye gideceksiniz düğmesine basın, yeri yazın ya da söyleyin, sonucu ve yolu seçin. Durağa yürüyüşü, otobüsü, metroyu ve sonraki yürüyüşü sırayla anlatır. Yanlış yere gidilirse Buradan yeniden hesapla düğmesini kullanın.\n\nBildiğiniz bir hat için:\n\n1. Hat numarasını yazıp Yazdığım hattı yükle düğmesine basın ya da Hattı listeden seç düğmesiyle seçin.\n\n2. Bineceğiniz ve ineceğiniz durağı seçin.\n\n"
            + "3. Durağa giderken Biniş durağına yönlendir düğmesini kullanın. Saat 12 tam karşınız, saat 3 sağınız, saat 9 solunuzdur. Yön kuş uçuşudur, trafiği bilmez.\n\n"
            + "4. Durağa gelince Yolculuğu başlat düğmesine basın. Otobüsün gelişini, sonra durakları ve ineceğiniz yeri söyler. Ekranı kapatabilirsiniz.\n\n"
            + "5. Yolculukta kulaklığın oynat düğmesine basınca nerede olduğunuzu söyler. O sırada müzik çalıyorsa düğme müziğe gidebilir.\n\n"
            + "Otobüsüm nerede listesinde bir otobüse dokunursanız o otobüs takip edilir. Henüz kalkmamış seferi seçerseniz yoldaki otobüsler atlanır.\n\n"
            + "Hattın hareket saatleri düğmesi, seçili hattın bugünkü seferlerini gösterir. Sıradaki sefer en üsttedir.\n\n"
            + "Bildiğiniz bir yolu Yürüdüğüm yolu kaydet düğmesiyle bir kez yürüyerek öğretin. Program o yolu sonra kendiliğinden kullanır, dönüşte tersinden de anlatır.\n\n"
            + "Google Haritalar'da kayıtlı yerlerinizi almak için Google Haritalar'dan yer aktar düğmesine basın. Tek bir yer için Haritalar'da Paylaş deyip EGO Sesli Durak uygulamasını seçmeniz yeter.\n\n"
            + "Sık gittiğiniz yerleri Bulunduğum yeri kaydet düğmesiyle kaydedin. Sonra Nereye gideceksiniz ekranında adıyla çıkar.\n\n"
            + "6. Aktarma için ilk otobüsün duraklarını seçin, Aktarma ekle düğmesine basın, sonra ikinci hattı seçin.\n\n"
            + "7. Yolculuğu kaydedince ana ekrana kısayol koyabilirsiniz.\n\n"
            + "Bilgiler EGO'dan alınır ve yanlış olabilir. İneceğiniz durağı şoföre de söyleyin.").setPositiveButton("Kapat", null).show();
    }

    private void refresh() {
        board.setText("Bineceğim durak: " + (from < 0 ? "seçilmedi" : stops.get(from).ad));
        exit.setText("İneceğim durak: " + (to < 0 ? "seçilmedi" : stops.get(to).ad));
        transfer.setText(legs.length() == 0 ? "Aktarma ekle" : "Aktarmayı kaldır. İlk otobüs: " + legs.optJSONObject(0).optString("ad"));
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
                runOnUiThread(() -> { load.setEnabled(true); say("Duraklar indirilemedi. " + (e.getMessage() != null && e.getMessage().startsWith("Bu numarayla") ? e.getMessage() : EgoApi.why(this))); });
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

    private interface Got { void at(Location l); }

    private void here(Got g) {
        if (!ready()) return;
        locate(g);
    }

    private void locate(Got g) {
        LocationManager lm = (LocationManager) getSystemService(LOCATION_SERVICE);
        say("Konumunuz alınıyor.");
        try {
            if (Build.VERSION.SDK_INT >= 31)
                lm.getCurrentLocation(LocationManager.FUSED_PROVIDER, new LocationRequest.Builder(1000).setQuality(LocationRequest.QUALITY_HIGH_ACCURACY).build(), null, getMainExecutor(),
                        l -> { if (l == null) say("Konum alınamadı."); else g.at(l); });
            else lm.requestSingleUpdate(LocationManager.GPS_PROVIDER, new LocationListener() {
                @Override public void onLocationChanged(Location l) { g.at(l); }
                @Override public void onStatusChanged(String p, int s, Bundle b) {}
                @Override public void onProviderEnabled(String p) {}
                @Override public void onProviderDisabled(String p) { say("Telefonun konum özelliği kapalı."); }
            }, Looper.getMainLooper());
        } catch (SecurityException | IllegalArgumentException e) { say("Konum alınamadı. Konum iznini denetleyin."); }
    }

    private void start(boolean sim) { start(sim, false); }

    private void start(boolean sim, boolean car) {
        if (!ready()) return;
        if (from < 0 || to <= from) { say("Bineceğiniz ve ineceğiniz durağı seçin."); return; }
        try {
            JSONArray a = new JSONArray();
            for (int i = 0; i <= legs.length(); i++) {
                JSONObject o = i < legs.length() ? legs.getJSONObject(i) : legNow();
                a.put(new JSONObject().put("hat", o.getString("hat")).put("bin", o.getInt("bi")).put("in", o.getInt("ii")));
            }
            stopService(new Intent(this, WaitService.class)); stopService(new Intent(this, WalkService.class));
            startForegroundService(new Intent(this, TripService.class).putExtra("yol", a.toString()).putExtra("deneme", sim).putExtra("araba", car)); openTrip();
        } catch (JSONException e) { say("Yolculuk başlatılamadı."); }
    }

    private void withLocation(Runnable r) {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) { r.run(); return; }
        afterPermission = r;
        requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, 1);
    }
    @Override public void onRequestPermissionsResult(int code, String[] p, int[] g) {
        if (code == 3) { Runnable m = afterMic; afterMic = null; if (g.length > 0 && g[0] == PackageManager.PERMISSION_GRANTED) { if (m != null) m.run(); } else say("Sesle söylemek için mikrofon izni gerekiyor."); return; }
        if (code != 1) return;
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) { if (afterPermission != null) afterPermission.run(); }
        else say("Durakları bulabilmem için tam konum izni gerekiyor.");
        afterPermission = null;
    }

    private JSONArray favs() { try { return new JSONArray(pref.getString("favori", "[]")); } catch (JSONException e) { return new JSONArray(); } }

    private void saveFavorite() {
        if (stops == null || from < 0 || to < 0) { say("Önce hattı ve durakları seçin."); return; }
        EditText q = new EditText(this); q.setHint("Yolculuğun adı, örneğin İşe git"); q.setSingleLine();
        new AlertDialog.Builder(this).setTitle("Yolculuğu kaydet").setView(q).setPositiveButton("Kaydet", (d, w) -> {
            try {
                JSONArray l = new JSONArray(legs.toString()).put(legNow()); String ad = q.getText().toString().trim();
                if (ad.isEmpty()) ad = l.getJSONObject(l.length() - 1).getString("ad");
                JSONObject o = new JSONObject().put("id", "y" + System.currentTimeMillis()).put("ad", ad).put("yol", l);
                pref.edit().putString("favori", favs().put(o).toString()).apply(); say(ad + " kaydedildi.");
                new AlertDialog.Builder(this).setTitle("Ana ekrana kısayol konsun mu?").setMessage("Kısayola dokununca yolculuk hemen başlar.")
                        .setPositiveButton("Kısayol koy", (a, b) -> shortcut(o)).setNegativeButton("Hayır", null).show();
            } catch (JSONException e) { say("Kaydedilemedi."); }
        }).setNegativeButton("Vazgeç", null).show();
    }

    private void shortcut(JSONObject o) {
        ShortcutManager m = getSystemService(ShortcutManager.class);
        if (m == null || !m.isRequestPinShortcutSupported()) { say("Ana ekranınız kısayol eklemeyi desteklemiyor."); return; }
        m.requestPinShortcut(new ShortcutInfo.Builder(this, o.optString("id")).setShortLabel(o.optString("ad"))
                .setIcon(android.graphics.drawable.Icon.createWithResource(this, R.drawable.ic_app))
                .setIntent(new Intent(this, MainActivity.class).setAction("baslat").putExtra("id", o.optString("id"))).build(), null);
    }

    private void favorites() {
        JSONArray a = favs();
        if (a.length() == 0) { say("Kayıtlı yolculuk yok."); return; }
        String[] t = new String[a.length()];
        for (int i = 0; i < t.length; i++) t[i] = a.optJSONObject(i).optString("ad");
        new AlertDialog.Builder(this).setTitle("Kayıtlı yolculuklarım").setItems(t, (d, i) ->
            new AlertDialog.Builder(this).setTitle(t[i]).setItems(new String[]{"Başlat", "Ana ekrana kısayol koy", "Sil"}, (e, w) -> {
                if (w == 0) run(a.optJSONObject(i));
                else if (w == 1) shortcut(a.optJSONObject(i));
                else { a.remove(i); pref.edit().putString("favori", a.toString()).apply(); say("Silindi."); }
            }).setNegativeButton("Vazgeç", null).show()
        ).setNegativeButton("Kapat", null).show();
    }

    /** Kayıtlı yolculuğu seçer ve başlatır. Duraklar numarasından bulunur, çünkü sıra güncellemeyle değişebilir. */
    private void run(JSONObject fav) {
        JSONArray l = fav.optJSONArray("yol"), out = new JSONArray();
        for (int n = 0; l != null && n < l.length(); n++) {
            JSONObject o = l.optJSONObject(n); String line = o.optString("hat");
            List<Stop> r = EgoApi.cached(this, line);
            if (r == null) { hatBox.setText(line); say(line + " hattını yeniden yükleyin."); return; }
            int a = -1, b = -1, want = o.optInt("bi", -1), end = o.optInt("ii", -1);
            if (want >= 0 && end > want && end < r.size() && r.get(want).kod.equals(o.optString("bin")) && r.get(end).kod.equals(o.optString("in"))) { a = want; b = end; }
            else {
                for (int k = 0; k < r.size() && a < 0; k++) if (r.get(k).kod.equals(o.optString("bin"))) a = k;
                for (int k = a + 1; a >= 0 && k < r.size() && b < 0; k++) if (r.get(k).kod.equals(o.optString("in"))) b = k;
            }
            if (a < 0 || b < 0) { say(line + " hattının durakları değişmiş, yeniden seçin."); return; }
            hatBox.setText(line); use(line, r); from = a; to = b;
            if (n + 1 < l.length()) out.put(legNow());
        }
        legs = out; refresh();
        withLocation(() -> start(false));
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
    @Override protected void onDestroy() { endListen(); if (probe != null) { probe.shutdown(); probe = null; } super.onDestroy(); }
}
