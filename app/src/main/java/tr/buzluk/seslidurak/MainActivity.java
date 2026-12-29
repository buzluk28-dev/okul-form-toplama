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
        dp = getResources().getDisplayMetrics().density; int p = (int) (16 * dp);
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setFitsSystemWindows(true);
        root.setFocusableInTouchMode(true);   // açılışta yazı kutusu klavyeyi açmasın
        LinearLayout bar = new LinearLayout(this); root.addView(bar);
        info = new TextView(this); info.setTextSize(18); info.setPadding(p, p / 2, p, p / 2); info.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE); root.addView(info);
        FrameLayout body = new FrameLayout(this); root.addView(body, new LinearLayout.LayoutParams(-1, 0, 1));
        for (int i = 0; i < TABS.length; i++) {
            int n = i; Button t = new Button(this); t.setText(TABS[i]); t.setAllCaps(false); t.setTextSize(17); t.setSingleLine(); t.setPadding(0, p, 0, p); t.setContentDescription(TABS[i] + " sekmesi"); t.setOnClickListener(x -> tab(n));
            bar.addView(t, new LinearLayout.LayoutParams(0, -2, 1)); tabs[i] = t;
            page[i] = new LinearLayout(this); page[i].setOrientation(LinearLayout.VERTICAL); page[i].setPadding(p, p / 2, p, p); ScrollView s = new ScrollView(this); s.addView(page[i]); body.addView(s);
        }

        LinearLayout v = page[0];
        now = group(v); head(now, "Süren yolculuk");
        screen = button(now, "Yolculuk ekranı", x -> { if (TripService.running) openTrip(); });
        button(now, "Durumu söyle", x -> control(TripService.WHERE));
        nextStep = button(now, "Sonraki adıma geç", x -> { if (TripService.running) startService(new Intent(this, TripService.class).setAction(TripService.NEXT)); else say("Çalışan yönlendirme yok."); });
        again = button(now, "Buradan yeniden hesapla", x -> replan());
        maps = button(now, "Yürüyüşü Google Haritalar'da aç", x -> openMaps(false));
        button(now, "Durdur", x -> control(TripService.STOP));
        head(v, "Bir yere git");
        button(v, "Nereye gideceksiniz?", x -> askWhere());
        button(v, "Kayıtlı yerlerim", x -> myPlaces());
        button(v, "Kayıtlı yolculuklarım", x -> favorites());
        back = button(v, "Dönüş yolculuğu", x -> back());
        got = button(v, "İndim mesajı hazırla", x -> share(TripService.lastArrival.isEmpty() ? "Otobüsten indim." : TripService.lastArrival));
        head(v, "Bulunduğum yer");
        button(v, "Neredeyim?", x -> withLocation(() -> locate(this::whereAmI)));
        button(v, "Bulunduğum konumu kaydet", x -> withLocation(() -> locate(this::savePlace)));

        v = page[1];
        head(v, "Hat seçimi");
        TextView l = new TextView(this); l.setText("Hat numarasını yazın"); l.setTextSize(18); v.addView(l);
        hatBox = new EditText(this); hatBox.setId(View.generateViewId()); hatBox.setSingleLine();
        hatBox.setInputType(InputType.TYPE_CLASS_PHONE); hatBox.setTextSize(22); l.setLabelFor(hatBox.getId());
        hatBox.setText(pref.getString("hat", "487")); v.addView(hatBox);
        load = button(v, "Yazdığım hattı yükle", x -> loadLine(false));
        button(v, "Hattı listeden seç", x -> pickLine(false));
        clock = button(v, "Hattın hareket saatleri", x -> timetable());
        picks = group(v); head(picks, "Durak seçimi");
        board = button(picks, "", x -> { if (ready()) new AlertDialog.Builder(this).setTitle("Bineceğiniz durak").setItems(new String[]{"Yakınımdaki duraklar", "Hattın bütün durakları"}, (d, i) -> { if (i == 0) withLocation(() -> here(this::pickBoard)); else pickBoard(null); }).setNegativeButton("Vazgeç", null).show(); });
        exit = button(picks, "", x -> pickExit());
        ride = group(v); head(ride, "Yolculuk");
        go = button(ride, "Yolculuğu başlat", x -> withLocation(() -> start(false)));
        transfer = button(ride, "", x -> addTransfer());
        keep = button(ride, "Bu yolculuğu kaydet", x -> saveFavorite());
        wait = group(v); head(wait, "Durakta beklerken");
        button(wait, "Otobüsüm nerede?", x -> whereBus(false));
        button(wait, "Duraktan geçen bütün hatlar", x -> whereBus(true));
        button(wait, "Otobüs yaklaşınca haber ver", x -> waitBus());
        button(wait, "Biniş durağına yönlendir", x -> withLocation(this::walk));

        v = page[2];
        head(v, "Kendi yollarım");
        button(v, "Kayıtlı yollarım", x -> myPaths());
        rec = button(v, "", x -> recordPath()); recordLabel();
        head(v, "Geçitler ve kavşaklar");
        button(v, "Geçit ya da tehlike işaretle", x -> withLocation(() -> locate(l1 -> { if (!l1.hasAccuracy() || l1.getAccuracy() > 25) { say("Konum yeterince kesin değil. Açık havada biraz bekleyip yeniden deneyin."); return; } say(""); Marks.ask(this, l1.getLatitude(), l1.getLongitude(), this::say); })));
        button(v, "Işıklı kavşakları listeden işaretle", x -> withLocation(() -> locate(l1 -> Marks.pick(this, l1.getLatitude(), l1.getLongitude(), this::say))));
        button(v, "İşaretlediğim yerler", x -> Marks.show(this, this::say));

        v = page[3];
        head(v, "Otobüste söylenenler");
        check(v, "Her durağı söyle", "hepsi", true);
        check(v, "İneceğim durağa yaklaşırken 10 saniyede bir söyle", "tekrar", true);
        head(v, "Yürürken söylenenler");
        check(v, "Yaya geçidi, ışık, alt ve üst geçitleri söyle", "gecit", true);
        check(v, "Önünden geçtiğim sokakları da söyle", "sokak", false);
        check(v, "Toplu taşımada yürüyüşü Google Haritalar anlatsın", "google", false);
        head(v, "Ses");
        check(v, "Program konuşurken ekran okuyucuyu sustur", "sustur", true);
        check(v, "Uygulama açılırken ses çalsın", "acilis", true);
        button(v, "Ses motorunu seç", x -> pickEngine());
        check(v, "Neredeyim derken rakımı da söyle", "rakim", true);
        head(v, "Hat ve durak bilgileri");
        button(v, "Hattın duraklarını güncelle", x -> loadLine(true));
        button(v, "Bulunduğum durağın konumunu düzelt", x -> withLocation(() -> here(this::fixStop)));
        button(v, "Konum düzeltmelerini sil", x -> { pref.edit().remove("duzelt").apply(); stops = EgoApi.cached(this, hat); say("Düzeltmeler silindi, EGO konumlarına dönüldü."); });
        head(v, "Deneme");
        button(v, "Deneme yolculuğu", x -> withLocation(() -> start(true)));
        button(v, "Arabada dene", x -> withLocation(() -> start(false, true)));
        button(v, "Son yolculuğun kaydı", x -> record());
        head(v, "Yardım");
        button(v, "Nasıl kullanılır?", x -> help());
        button(v, "Veri kaynakları", x -> sources());

        setContentView(root); setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC); tab(b == null ? 0 : b.getInt("sekme", 0));
        hat = pref.getString("hat", "487");
        stops = EgoApi.cached(this, hat);
        from = to = -1;                        // her açılışta duraklar boş gelir
        info.setText("Bir yere gitmek için Nereye gideceksiniz düğmesine basın. Bildiğiniz hat için Otobüs sekmesini açın.");
        refresh();
        // Kayıtlı hattın bugünkü tarifesi eksikse sessizce tamamlanır; EGO kapalıyken işe yarar.
        if (stops != null) { String h = hat; new Thread(() -> { try {
            boolean changed = EgoApi.refreshTimes(this, h); List<Stop> n = EgoApi.cached(this, h);
            runOnUiThread(() -> { if (gone() || n == null || !h.equals(hat) || stops == null) return; if (n.size() == stops.size()) for (int i = 0; i < n.size(); i++) System.arraycopy(n.get(i).saat, 0, stops.get(i).saat, 0, 3); if (changed) say(h + " hattının durakları EGO'da değişmiş. Ayarlar sekmesinden Hattın duraklarını güncelle düğmesine basın."); });
        } catch (Exception ignored) { } }).start(); }
        boolean main = Intent.ACTION_MAIN.equals(getIntent().getAction()); if (b == null) handle(getIntent());
        if (!pref.getBoolean("v21", false)) pref.edit().putBoolean("v21", true).putBoolean("google", false).remove("bin").remove("in").remove("aktarma").apply();
        if (main && !pref.getBoolean("izin", false)) {      // ilk açılışta GPS ve bildirim izni birlikte istenir
            pref.edit().putBoolean("izin", true).apply(); List<String> n = new ArrayList<>(Arrays.asList(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)); if (Build.VERSION.SDK_INT >= 33) n.add(Manifest.permission.POST_NOTIFICATIONS);
            requestPermissions(n.toArray(new String[0]), 2);
        }
    }

    // --- Sekmeler ---
    private static final String[] TABS = {"Git", "Otobüs", "Yürüyüş", "Ayarlar"};
    private final Button[] tabs = new Button[4]; private final LinearLayout[] page = new LinearLayout[4]; private int shownTab; private float dp;
    private LinearLayout now, wait, picks, ride; private Button back, screen, nextStep, again, maps, got, go, keep, clock;
    private LinearLayout group(LinearLayout v) { LinearLayout g = new LinearLayout(this); g.setOrientation(LinearLayout.VERTICAL); v.addView(g); return g; }
    /** Seçimden sonra klavye açık kalıp ekranın altını kapatmasın. */
    private void hideKeys() {
        hatBox.clearFocus(); ((View) tabs[0].getParent().getParent()).requestFocus();
        ((android.view.inputmethod.InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(hatBox.getWindowToken(), 0);
    }
    private void tab(int n) {
        hideKeys();
        shownTab = n;
        for (int i = 0; i < 4; i++) { tabs[i].setSelected(i == n); tabs[i].setTypeface(null, i == n ? android.graphics.Typeface.BOLD : android.graphics.Typeface.NORMAL); tabs[i].setTextColor(i == n ? 0xFFFFFFFF : 0xFF222222); tabs[i].setBackgroundTintList(android.content.res.ColorStateList.valueOf(i == n ? 0xFF0B4F8A : 0xFFDDDDDD)); ((View) page[i].getParent()).setVisibility(i == n ? View.VISIBLE : View.GONE); }
        shape();
    }
    @Override protected void onSaveInstanceState(Bundle b) { super.onSaveInstanceState(b); b.putInt("sekme", shownTab); }
    @Override public void onBackPressed() { if (shownTab != 0) tab(0); else super.onBackPressed(); }
    private static void see(View v, boolean on) { int w = on ? View.VISIBLE : View.GONE; if (v.getVisibility() != w) v.setVisibility(w); }
    /** Yalnızca o anda işe yarayan düğmeler görünür. */
    private void shape() {
        if (go == null || back == null) return;
        boolean trip = TripService.running, any = trip || WalkService.running || WaitService.running, full = stops != null && from >= 0 && to > from;
        see(now, any); see(screen, trip); see(nextStep, trip); see(again, trip); see(maps, trip || WalkService.running); see(got, !trip && !TripService.lastArrival.isEmpty()); see(back, pref.contains("donus"));
        see(clock, stops != null); see(picks, stops != null); see(ride, full || legs.length() > 0); see(exit, from >= 0); see(go, full); see(keep, full); see(transfer, full || legs.length() > 0); see(wait, from >= 0 || trip && TripService.board != null);
    }
    private final Handler ticker = new Handler(Looper.getMainLooper());
    private final Runnable tick = new Runnable() { @Override public void run() { shape(); ticker.postDelayed(this, 2000); } };
    private void check(LinearLayout v, String t, String key, boolean def) {
        CheckBox c = new CheckBox(this); c.setText(t); c.setTextSize(18); c.setMinHeight((int) (48 * dp)); c.setChecked(pref.getBoolean(key, def)); c.setOnCheckedChangeListener((x, on) -> pref.edit().putBoolean(key, on).apply()); v.addView(c);
    }

    private Button button(LinearLayout v, String t, View.OnClickListener c) {
        Button b = new Button(this); b.setText(t); b.setAllCaps(false); b.setTextSize(20); b.setOnClickListener(c); v.addView(b); return b;
    }
    private void head(LinearLayout v, String t) {
        TextView h = new TextView(this); h.setText(t); h.setTextSize(22); h.setPadding(0, 40, 0, 8);
        if (Build.VERSION.SDK_INT >= 28) h.setAccessibilityHeading(true);
        v.addView(h);
    }
    /** Yönlendirme sürerken iletiyi program okur, ekran okuyucu ayrıca okumaz. */
    private void say(String s) {
        boolean own = Front.busy() && !s.isEmpty() && Speaker.tell(s); info.setAccessibilityLiveRegion(own ? View.ACCESSIBILITY_LIVE_REGION_NONE : View.ACCESSIBILITY_LIVE_REGION_POLITE);
        info.setText(s); if (status != null) { status.setAccessibilityLiveRegion(own ? View.ACCESSIBILITY_LIVE_REGION_NONE : View.ACCESSIBILITY_LIVE_REGION_ASSERTIVE); status.setText(s); }
    }
    private TextView status;                   // açık iletişim kutusundaki duyuru satırı; arkadaki ekran okunmaz

    @Override protected void onStart() { super.onStart(); Front.enter(this); }
    @Override protected void onStop() { Front.leave(); super.onStop(); }
    private boolean gone() { return isFinishing() || isDestroyed(); }
    /** Servis başlayınca yolculuk ekranı açılır; Google Haritalar açılacaksa onun altında kalır. */
    private void openTrip() { startActivity(new Intent(this, TripActivity.class)); }

    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); setIntent(i); handle(i); }

    /** Ana ekran kısayolu ya da "indim" bildirimi ile açıldıysa. */
    private void handle(Intent i) {
        if (i == null || i.getAction() == null) return;
        if ((i.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;   // son uygulamalardan açınca yolculuk kendiliğinden başlamasın
        if ("indim".equals(i.getAction())) { i.setAction(null); share(i.getStringExtra("mesaj")); }
        else if ("baslat".equals(i.getAction())) {
            JSONArray a = favs();
            for (int k = 0; k < a.length(); k++) if (a.optJSONObject(k).optString("id").equals(i.getStringExtra("id"))) { i.setAction(null); run(a.optJSONObject(k)); return; }
            say("Bu yolculuk silinmiş.");
        } else if ("donus".equals(i.getAction())) { i.setAction(null); tab(0); back(); }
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
                runOnUiThread(() -> { if (!gone()) busList(b, line, r); });
            } catch (Exception e) {
                String t = EgoApi.schedule(this, line, b.kod), m = EgoApi.why(this) + (t.isEmpty() ? " Bu durak için telefonda kayıtlı saat de yok." : " " + t);
                runOnUiThread(() -> {
                    if (gone()) return;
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
        say(x.hat + " takip ediliyor. Kalan süreyi duymak için Git sekmesinde Durumu söyle düğmesine basın.");
    }

    private void waitBus() {
        Stop b = boardStop(); if (b == null) return;
        startForegroundService(new Intent(this, WaitService.class).putExtra("hat", boardLine()).putExtra("kod", b.kod).putExtra("ad", b.ad));
    }

    private void walk() {
        Stop b = boardStop(); if (b == null) return;
        if (!b.hasPos()) { say("Bu durağın konumu yok."); return; }
        if (TripService.running) { startForegroundService(new Intent(this, WalkService.class).putExtra("lat", b.lat).putExtra("lng", b.lng).putExtra("ad", b.ad + " durağı")); return; }
        Planner.Place p = new Planner.Place(); p.ad = b.ad + " durağı"; p.lat = b.lat; p.lng = b.lng; p.kod = b.kod; walkTo(p);
    }

    /** transit: Google'ın toplu taşıma önerileri; değilse şu anki yürüyüşün ya da son hedefin yaya tarifi. */
    private void openMaps(boolean transit) {
        double[] t = transit ? null : TripService.walkTo;
        if (t == null) try { JSONObject o = new JSONObject(pref.getString("hedef", "")); t = new double[]{o.getDouble("lat"), o.getDouble("lng")}; } catch (JSONException e) { say("Önce bir hedef seçin."); return; }
        if (!Notes.openMaps(this, t[0], t[1], transit ? 1 : 2)) say("Google Haritalar telefonda bulunamadı.");
    }

    // --- Bir yere git ---
    private android.speech.SpeechRecognizer hear;
    private void endListen() { if (hear != null) { hear.destroy(); hear = null; } }
    /** Konuşma, Google'ın penceresi açılmadan alınır; ekran okuyucunun okuyacağı bir şey çıkmaz. */
    private void listen(AlertDialog[] d) {
        if (!android.speech.SpeechRecognizer.isRecognitionAvailable(this)) { say("Telefonda sesle yazma bulunamadı. Klavyedeki mikrofonu kullanın."); return; }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { afterMic = () -> listen(d); requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 3); return; }
        endListen(); say(""); hush(); hear = android.speech.SpeechRecognizer.createSpeechRecognizer(this);
        hear.setRecognitionListener(new android.speech.RecognitionListener() {
            @Override public void onReadyForSpeech(Bundle b) { hush(); android.os.Vibrator v = (android.os.Vibrator) getSystemService(VIBRATOR_SERVICE); if (v != null) v.vibrate(android.os.VibrationEffect.createOneShot(60, android.os.VibrationEffect.DEFAULT_AMPLITUDE)); }
            @Override public void onResults(Bundle b) {
                ArrayList<String> r = b.getStringArrayList(android.speech.SpeechRecognizer.RESULTS_RECOGNITION); endListen(); if (gone() || d[0] == null || !d[0].isShowing()) return;
                if (r == null || r.isEmpty() || r.get(0).trim().isEmpty()) { say("Anlaşılamadı. Yeniden deneyin."); return; }
                d[0].dismiss(); find(r.get(0).trim());
            }
            @Override public void onError(int e) {
                endListen(); if (gone() || d[0] == null || !d[0].isShowing()) return;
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

    private void askWhere() {
        LinearLayout v = new LinearLayout(this); v.setOrientation(LinearLayout.VERTICAL);
        EditText whereBox = new EditText(this); whereBox.setHint("Yer adı ya da adres"); whereBox.setSingleLine(); v.addView(whereBox);
        AlertDialog[] d = new AlertDialog[1];
        TextView st = new TextView(this); st.setTextSize(18); st.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_ASSERTIVE); v.addView(st);
        button(v, "Sesle söyle", x -> { if (hear != null) hear.stopListening(); else listen(d); });
        JSONArray mine = places();
        if (mine.length() > 8) button(v, "Kayıtlı yerlerim, " + mine.length() + " yer", x -> { d[0].dismiss(); myPlaces(); });
        else for (int i = 0; i < mine.length(); i++) { Planner.Place p = place(mine.optJSONObject(i)); button(v, "Kayıtlı yer: " + p.ad, x -> { d[0].dismiss(); chooseMode(p); }); }
        JSONArray old; try { old = new JSONArray(pref.getString("yerler", "[]")); } catch (JSONException e) { old = new JSONArray(); }
        for (int i = 0; i < Math.min(4, old.length()); i++) { Planner.Place p = place(old.optJSONObject(i)); if (indexOf(mine, p.ad) < 0) button(v, "Son aranan: " + p.ad, x -> { d[0].dismiss(); chooseMode(p); }); }
        ScrollView s = new ScrollView(this); s.addView(v);
        d[0] = new AlertDialog.Builder(this).setTitle("Nereye gideceksiniz?").setView(s).setPositiveButton("Ara", (x, w) -> find(whereBox.getText().toString().trim())).setNegativeButton("Vazgeç", null).create();
        d[0].setOnDismissListener(x -> { endListen(); if (status == st) status = null; }); d[0].show(); status = st;
    }
    private static Planner.Place place(JSONObject o) { Planner.Place p = new Planner.Place(); p.ad = o.optString("ad"); p.adres = o.optString("adres"); p.kod = o.optString("kod"); p.lat = o.optDouble("lat"); p.lng = o.optDouble("lng"); p.yak = o.optBoolean("yak"); return p; }

    // --- Hareket saatleri ---
    private void timetable() {
        if (!ready()) return;
        String h = hat; int day = EgoApi.day();
        if (stops.get(0).saat[day] != null && EgoApi.freshTimes(this, h)) { timetableStops(day); return; }
        say("Bugünkü saatler alınıyor.");
        new Thread(() -> {
            Exception err = null; try { EgoApi.refreshTimes(this, h); } catch (Exception e) { err = e; }
            List<Stop> r = EgoApi.cached(this, h); boolean ok = r != null && r.get(0).saat[day] != null; String m = err == null ? "EGO bu hat için bugünkü saatleri vermedi." : EgoApi.why(this);
            runOnUiThread(() -> {
                if (gone() || !h.equals(hat)) return;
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

    /** Adres ve rakımı programın sesiyle söyler, pencerede de bırakır ki parmakla yeniden okunabilsin. */
    private void whereAmI(Location l) {
        say("Adres aranıyor.");
        new Thread(() -> {
            String[] alt = {""}; Thread t = new Thread(() -> { if (pref.getBoolean("rakim", true)) alt[0] = Planner.altitude(l.getLatitude(), l.getLongitude()); }); t.start();
            String[] at = Planner.address(this, l.getLatitude(), l.getLongitude()); try { t.join(20000); } catch (InterruptedException ignored) { }
            String full = at == null ? "" : at[0] + (at[1].isEmpty() ? "" : ", " + at[1]);
            int acc = l.hasAccuracy() ? Math.round(l.getAccuracy()) : -1; String m = (at == null ? "Adres bulunamadı." : "Adresiniz: " + full + ".") + (alt[0].isEmpty() ? "" : " " + alt[0]) + (acc > 25 ? " Konum " + acc + " metre şaşabilir." : "");
            runOnUiThread(() -> {
                if (gone()) return; info.setText("");
                new AlertDialog.Builder(this).setTitle("Neredeyim").setMessage(m).setPositiveButton("Kapat", null).setNegativeButton("Konumu kaydet", (d, w) -> savePlace(l, at))
                        .setNeutralButton("Birine gönder", (d, w) -> share((at == null ? "Konumum" : full) + ": https://www.google.com/maps/search/?api=1&query=" + l.getLatitude() + "," + l.getLongitude())).show();
                Speaker.tell(m);
            });
        }).start();
    }
    /** Önce adres bulunur, sonra ad sorulur; ad kutusunda adres hazır gelir. */
    private void savePlace(Location l) {
        say("Konum alındı, adres aranıyor.");
        new Thread(() -> { String[] a = Planner.address(this, l.getLatitude(), l.getLongitude()); runOnUiThread(() -> { if (!gone()) savePlace(l, a); }); }).start();
    }
    private void savePlace(Location l, String[] at) {
        int acc = l.hasAccuracy() ? Math.round(l.getAccuracy()) : -1;
        String full = at == null ? "" : at[0] + (at[1].isEmpty() ? "" : ", " + at[1]);
        String m = (at == null ? "Adres bulunamadı. " : "Adres: " + full + ". Kapı numarası yaklaşık olabilir. ") + (acc < 0 ? "Konum alındı." : "Konum alındı, sapma payı " + acc + " metre." + (acc > 40 ? " Bu fazla. Dışarı çıkıp ya da pencereye yaklaşıp yeniden denemeniz iyi olur." : ""));
        say(m); EditText q = new EditText(this); q.setHint("Bu yerin adı, örneğin Ev"); q.setSingleLine(); if (at != null) { q.setText(at[0]); q.setSelectAllOnFocus(true); }
        new AlertDialog.Builder(this).setTitle("Bulunduğum konumu kaydet").setMessage(m).setView(q).setPositiveButton("Kaydet", (d, w) -> {
            String ad = q.getText().toString().trim();
            if (ad.isEmpty()) { say("Ad yazılmadığı için kaydedilmedi."); return; }
            try {
                JSONObject o = new JSONObject().put("ad", ad).put("adres", full).put("lat", l.getLatitude()).put("lng", l.getLongitude()); JSONArray a = places(); int i = indexOf(a, ad);
                if (i < 0) { storePlaces(a.put(o)); say(ad + " kaydedildi."); return; }
                new AlertDialog.Builder(this).setTitle(ad + " adıyla bir yer zaten kayıtlı").setPositiveButton("Yeni konumla değiştir", (e, z) -> { try { a.put(i, o); storePlaces(a); say(ad + " yeni konumla değiştirildi."); } catch (JSONException x) { say("Kaydedilemedi."); } })
                        .setNegativeButton("Eskisi kalsın", (e, z) -> say("Eski kayıt duruyor.")).show();
            } catch (JSONException e) { say("Kaydedilemedi."); }
        }).setNeutralButton("Konumu yeniden al", (d, w) -> locate(this::savePlace)).setNegativeButton("Vazgeç", null).show();
    }

    private void myPlaces() { myPlaces(""); }
    private void myPlaces(String ara) {
        JSONArray a = places(); String ff = Names.fold(ara);
        if (a.length() == 0) { say("Kayıtlı yer yok. Bulunduğum konumu kaydet düğmesiyle ekleyebilirsiniz."); return; }
        List<Integer> ix = new ArrayList<>(); for (int i = 0; i < a.length(); i++) if (Names.fold(a.optJSONObject(i).optString("ad")).contains(ff)) ix.add(i);
        if (ix.isEmpty()) { say(ara + " adında kayıtlı yer yok."); return; }
        java.text.Collator tr = java.text.Collator.getInstance(new Locale("tr", "TR")); ix.sort((x, y) -> tr.compare(a.optJSONObject(x).optString("ad"), a.optJSONObject(y).optString("ad")));
        String[] t = new String[ix.size()]; for (int i = 0; i < t.length; i++) { JSONObject o = a.optJSONObject(ix.get(i)); t[i] = o.optString("ad") + (o.optBoolean("yak") ? ", konumu yaklaşık" : ""); }
        AlertDialog.Builder b = new AlertDialog.Builder(this).setTitle(ara.isEmpty() ? "Kayıtlı yerlerim, " + t.length + " yer"   : ara + " için " + t.length + " yer").setItems(t, (d, z0) -> { int i = ix.get(z0);
            Planner.Place p = place(a.optJSONObject(i));
            new AlertDialog.Builder(this).setTitle(p.ad + (p.adres.isEmpty() || p.adres.equals(p.ad) ? "" : ". Adres: " + p.adres)).setItems(new String[]{"Buraya git", "Google Haritalar'da yürü", "Konumunu birine gönder", "Adını değiştir", "Sil", "Adresini söyle"}, (e, w) -> {
                if (w == 0) chooseMode(p);
                else if (w == 1) google(p, 2);
                else if (w == 2) share(p.ad + ": https://www.google.com/maps/search/?api=1&query=" + p.lat + "," + p.lng);
                else if (w == 5) { say("Adres aranıyor."); new Thread(() -> { String[] at = Planner.address(this, p.lat, p.lng); runOnUiThread(() -> {
                    if (gone()) return; if (at == null) { say("Bu yerin adresi bulunamadı."); return; } String full = at[0] + (at[1].isEmpty() ? "" : ", " + at[1]);
                    try { JSONArray n = places(); int k = indexOf(n, p.ad); if (k >= 0) { n.getJSONObject(k).put("adres", full); storePlaces(n); } } catch (JSONException ignored) { }
                    say(""); new AlertDialog.Builder(this).setTitle(p.ad).setMessage("Adres: " + full + ". Kapı numarası yaklaşık olabilir.").setPositiveButton("Kapat", null).show(); }); }).start(); }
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
                top.addAll(rest); runOnUiThread(() -> { if (!gone()) lineList(top); });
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
                    if (gone()) return;
                    int cut = q.trim().lastIndexOf(' ');
                    if (r.isEmpty() && cut > 2) { find(q.trim().substring(0, cut)); return; }   // son sözcük olmadan yeniden denenir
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

    /** Ankara dışındaki yer için uyarıp Google Haritalar'a geçer. */
    private void outside(Planner.Place p, String why) {
        new AlertDialog.Builder(this).setTitle(why + " Google Haritalar'la devam edilebilir.").setItems(new String[]{"Google Haritalar'la git", "Yine de bu programla dene"}, (d, i) -> { if (i == 0) googleModes(p, p.ad + ". Google Haritalar'la nasıl gideceksiniz?"); else ownModes(p); }).setNegativeButton("Vazgeç", null).show();
    }
    private void googleModes(Planner.Place p, String title) {
        new AlertDialog.Builder(this).setTitle(title + (p.adres.isEmpty() ? "" : " Adres: " + p.adres + ".") + " Haritalar açılınca Başlat düğmesine basın.").setItems(new String[]{"Arabayla", "Toplu taşımayla", "Yürüyerek"}, (d, i) -> { remember(p); google(p, i); }).setNegativeButton("Vazgeç", null).show();
    }
    /** Önceki yönlendirme durdurulur ki eski hedef anlatılmasın, sonra Haritalar yeni hedefle açılır. */
    private void google(Planner.Place p, int kind) {
        stopService(new Intent(this, TripService.class)); stopService(new Intent(this, WalkService.class));
        if (!Notes.openMaps(this, p.lat, p.lng, kind)) say("Google Haritalar telefonda bulunamadı.");
    }

    private void chooseMode(Planner.Place p) {
        if (stops != null) for (Stop s : stops) if (s.hasPos() && TripEngine.dist(p.lat, p.lng, s.lat, s.lng) < 3000) { say(""); modes(p); return; }   // bilinen durağa yakın, ağa sorulmaz
        say(p.ad + " seçildi, bakılıyor.");
        new Thread(() -> {
            boolean out = Planner.outside(p.lat, p.lng);
            runOnUiThread(() -> { if (gone()) return; say(""); if (out) outside(p, p.ad + ", Ankara toplu taşıma ağının dışında."); else modes(p); });
        }).start();
    }
    /** Otobüslü yol yoksa Haritalar'a kendiliğinden geçilmez, ne yapılacağını kullanıcı seçer. */
    private void noRoute(Planner.Place p, double la, double ln) {
        say(p.ad + " için otobüslü yol bulunamadı.");
        new AlertDialog.Builder(this).setTitle(p.ad + " için otobüslü yol bulunamadı. Ne yapmak istersiniz?").setItems(new String[]{"En yakın durağa yürü", "Hedefe yürüyerek git", "Google Haritalar'la git"}, (d, i) -> {
            if (i == 1) { walkTo(p); return; }
            if (i == 2) { googleModes(p, p.ad + ". Google Haritalar'la nasıl gideceksiniz?"); return; }
            say("En yakın duraklar aranıyor.");
            new Thread(() -> {
                List<Planner.Place> r = new ArrayList<>(); try { r.addAll(Planner.stopsAround(la, ln, 12)); } catch (Exception ignored) { }
                runOnUiThread(() -> {
                    if (gone()) return; if (r.isEmpty()) { say("12 kilometre çevrenizde EGO durağı bulunamadı."); return; }
                    int n = Math.min(6, r.size()); String[] t = new String[n]; for (int k = 0; k < n; k++) t[k] = r.get(k).ad + ", kuş uçuşu " + WalkGuide.m(TripEngine.dist(la, ln, r.get(k).lat, r.get(k).lng)); say("");
                    new AlertDialog.Builder(this).setTitle("En yakın duraklar").setItems(t, (e, k) -> walkTo(r.get(k))).setNegativeButton("Vazgeç", null).show();
                });
            }).start();
        }).setNegativeButton("Vazgeç", null).show();
    }
    private void modes(Planner.Place p) {
        new AlertDialog.Builder(this).setTitle(p.ad + "." + (p.yak ? " Konumu yaklaşık." : "") + " Google Haritalar'la mı gideceksiniz?").setItems(new String[]{"Hayır, bu programla", "Evet, Google Haritalar'la"}, (d, i) -> { if (i == 0) ownModes(p); else googleModes(p, p.ad + ". Google Haritalar'la nasıl gideceksiniz?"); }).setNegativeButton("Vazgeç", null).show();
    }
    private void ownModes(Planner.Place p) {
        new AlertDialog.Builder(this).setTitle(p.ad + "." + (p.yak ? " Konumu yaklaşık." : "") + " Nasıl gideceksiniz?").setItems(new String[]{"Toplu taşımayla", "Yürüyerek"}, (d, i) -> withLocation(() -> { remember(p); if (i == 0) goTo(p); else walkTo(p); })).setNegativeButton("Vazgeç", null).show();
    }

    /** Yaya modu: kendi yolları ve haritadaki yollar, uzunluğu ve dönüş sayısıyla. */
    private void walkTo(Planner.Place p) {
        locate(l -> {
            say(p.ad + " için yürüyüş yolu aranıyor."); double la = l.getLatitude(), ln = l.getLongitude();
            new Thread(() -> {
                List<Planner.Route> r = new ArrayList<>(); try { r.addAll(Planner.walks(this, la, ln, p)); } catch (Exception ignored) { }
                runOnUiThread(() -> {
                    if (gone()) return;
                    List<String> t = new ArrayList<>(); for (Planner.Route x : r) t.add(x.summary());
                    t.add("Google Haritalar'da yürü"); t.add("Yalnızca yönünü ve uzaklığını söyle");
                    say(r.isEmpty() ? "Sokak yolu bulunamadı." : r.size() + " yürüyüş yolu bulundu." + (l.hasAccuracy() && l.getAccuracy() > 30 ? " Konumunuz " + Math.round(l.getAccuracy()) + " metre şaşabilir, dışarı çıkınca yeniden arayın." : ""));
                    new AlertDialog.Builder(this).setTitle(p.ad + " için yürüyüş").setItems(t.toArray(new String[0]), (d, i) -> {
                        if (i < r.size()) { walkDetail(r.get(i), p, la, ln); return; }
                        if (i == r.size()) { google(p, 2); return; }
                        startForegroundService(new Intent(this, WalkService.class).putExtra("lat", p.lat).putExtra("lng", p.lng).putExtra("ad", p.ad));
                    }).setNegativeButton("Vazgeç", null).show();
                });
            }).start();
        });
    }
    private void walkDetail(Planner.Route r, Planner.Place p, double la, double ln) {
        say("Geçitlere bakılıyor.");
        new Thread(() -> {
            Planner.Route n = r; try { n = Planner.route(Planner.addSpots(this, r.raw), p.ad); n.title = r.title; } catch (JSONException ignored) { }
            Planner.Route q = n; runOnUiThread(() -> { if (!gone()) { say(""); walkShow(q, p, la, ln); } });
        }).start();
    }
    private void walkShow(Planner.Route r, Planner.Place p, double la, double ln) {
        String g = r.legs.get(0).spotText();
        new AlertDialog.Builder(this).setTitle("Yürüyüş yolu").setMessage(r.summary() + (g.isEmpty() ? "" : "\n\n" + g)).setPositiveButton("Yürüyüşü başlat", (d, w) -> launch(r, p, false, la, ln, false))
                .setNeutralButton("Evde dene", (d, w) -> launch(r, p, true, la, ln, false)).setNegativeButton("Vazgeç", null).show();
    }

    // --- Kendi yolunu kaydetme ---
    private void recordLabel() { rec.setText(RecordService.running || RecordService.pending ? "Yol kaydını bitir" : "Yürüdüğüm yolu kaydet"); }
    @Override protected void onResume() { super.onResume(); if (rec != null) recordLabel(); ticker.removeCallbacks(tick); tick.run(); }
    @Override protected void onPause() { ticker.removeCallbacks(tick); super.onPause(); }

    private void recordPath() {
        if (!RecordService.running && !RecordService.pending) {
            new AlertDialog.Builder(this).setTitle("Yürüdüğüm yolu kaydet").setMessage("Kapının önüne, açık havaya çıkın ve Başlat düğmesine basın. Hazır denince her zamanki yolunuzdan yürüyün. Hedefe varınca uygulamayı açıp Yol kaydını bitir düğmesine basın. İlk kaydı yanınızda biri varken yapmanız iyi olur.")
                    .setPositiveButton("Başlat", (d, w) -> withLocation(() -> { startForegroundService(new Intent(this, RecordService.class)); rec.setText("Yol kaydını bitir"); say("Yol kaydı açıldı."); })).setNegativeButton("Vazgeç", null).show();
            return;
        }
        List<double[]> raw; synchronized (RecordService.raw) { raw = new ArrayList<>(RecordService.raw); }
        RecordService.pending = false; stopService(new Intent(this, RecordService.class)); rec.setText("Yürüdüğüm yolu kaydet");
        List<double[]> p = Track.clean(raw); double m = Track.length(p);
        if (p.size() < 2 || m < 20) { say("Yol kaydedilemedi. Yeterli konum alınamadı ya da yol çok kısa."); return; }
        EditText q = new EditText(this); q.setHint("Yolun adı, örneğin Evden durağa"); q.setSingleLine(); String t = WalkGuide.m(m); say("Yol kaydı bitti, " + t + ".");
        new AlertDialog.Builder(this).setTitle("Yol kaydı bitti, " + t).setView(q).setCancelable(false).setPositiveButton("Devam", (d, w) -> {
            String ad = q.getText().toString().trim(); if (ad.isEmpty()) ad = "Yolum " + (Planner.myPaths(this).length() + 1); String name = ad; double[] e = p.get(p.size() - 1); say("Yakındaki duraklara bakılıyor.");
            new Thread(() -> {
                List<Planner.Place> near = new ArrayList<>(); try { near.addAll(EgoApi.nearStops(e[0], e[1], 60)); } catch (Exception ignored) { }
                runOnUiThread(() -> {
                    if (gone()) return; if (near.isEmpty()) { askSide(name, p, null); return; }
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

    private void goTo(Planner.Place p) { goTo(p, null); }
    private void goTo(Planner.Place p, String same) { locate(l -> routes(p, l.getLatitude(), l.getLongitude(), same, false)); }

    /** same: önce gösterilecek hatlar, noktalı virgülle. look: başka yerden çıkışa yalnızca bakılıyor, yönlendirme başlatılmaz. */
    private void routes(Planner.Place p, double la, double ln, String same, boolean look) {
            say(p.ad + " için yol aranıyor.");
            new Thread(() -> {
                try {
                    List<Planner.Route> r = new ArrayList<>();
                    r.addAll(Planner.plan(this, la, ln, p, () -> runOnUiThread(() -> say("Yakındaki duraklardan otobüs bulunamadı, daha uzaktaki duraklar aranıyor."))));
                    if (same != null) r.sort(Comparator.comparingInt(x -> sameLines(x, same) ? 0 : 1));   // geldiği hatlar öne
                    runOnUiThread(() -> {
                        if (gone()) return;
                        if (r.isEmpty()) {
                            if (look) say("Dönüş için otobüslü yol bulunamadı."); else noRoute(p, la, ln);
                            return;
                        }
                        String[] t = new String[r.size()]; for (int i = 0; i < t.length; i++) t[i] = (same != null && sameLines(r.get(i), same) ? "Geldiğiniz hatlarla. " : "") + r.get(i).summary();
                        Leg fw = r.get(0).firstWalk(); boolean far = fw != null && fw.metre > 1800;
                        String head = far ? "Yakınınızda uygun durak yok. Önce " + WalkGuide.m(fw.metre) + " yürüyüp " + fw.goal() + "gideceksiniz, oradan bineceksiniz. Yol uzun, kaldırım olmayan yerler olabilir. " : ""; say(head + r.size() + " yol bulundu." + (Planner.noTimes ? " EGO yanıt vermiyor, otobüs saatleri kesin değil." : "") + (Planner.otherDay ? " Yarının tarifesi farklı olabilir, sabah yeniden bakın." : ""));
                        AlertDialog.Builder w = new AlertDialog.Builder(this).setTitle(head + p.ad + " için yollar").setItems(t, (d, i) -> { Planner.Route x = r.get(i); if (!look && x.legs.size() == 1 && x.legs.get(0).type == Leg.WALK) walkTo(p); else detail(x, p, la, ln, look); }).setNegativeButton("Vazgeç", null); if (!look) w.setNeutralButton("Google önerileri", (d, i) -> openMaps(true)); w.show();
                    });
                } catch (Planner.NoTimes e) {
                    runOnUiThread(() -> { if (gone()) return; if (look) say("Dönüş için otobüs saatleri alınamadı."); else noRoute(p, la, ln); });
                } catch (Exception e) { runOnUiThread(() -> say("Yol tarifi alınamadı. Yol tarifi sunucusuna ulaşılamıyor, biraz sonra yeniden deneyin.")); }
            }).start();
    }

    /** Yürüyüşler gerçek yaya yoluyla hesaplandıktan sonra gösterilir ki okunan metreler yoldakiyle aynı olsun. */
    private void detail(Planner.Route r, Planner.Place p, double la, double ln, boolean look) {
        say("Yürüyüş yolu hesaplanıyor.");
        new Thread(() -> {
            Planner.Route n = r;
            try { int t = r.transfers; n = Planner.route(Planner.addSpots(this, Planner.detailWalks(this, r.raw, la, ln)), p.ad); n.transfers = t; } catch (JSONException ignored) { }
            Planner.Route q = n;
            runOnUiThread(() -> {
                if (gone()) return;
                say("Yolun ayrıntısı açıldı.");
                if (look) { new AlertDialog.Builder(this).setTitle("Dönüş yolunun ayrıntısı").setMessage(q.detail()).setPositiveButton("Kapat", null).show(); return; }
                new AlertDialog.Builder(this).setTitle("Yolun ayrıntısı").setMessage(q.detail()).setPositiveButton("Yönlendirmeyi başlat", (d, w) -> launch(q, p, false, la, ln, true))
                        .setNeutralButton("Evde dene", (d, w) -> launch(q, p, true, la, ln, true)).setNegativeButton("Vazgeç", null).show();
            });
        }).start();
    }

    private void launch(Planner.Route r, Planner.Place p, boolean sim, double la, double ln, boolean mayGoogle) {
        say("Yürüyüş yolu hazırlanıyor.");
        boolean maps = mayGoogle && !sim && pref.getBoolean("google", false) && Notes.hasMaps(this);
        new Thread(() -> {
            try { Planner.save(this, Planner.addSpots(this, Planner.detailWalks(this, r.raw, la, ln)), p); } catch (Exception e) { runOnUiThread(() -> say("Yönlendirme başlatılamadı.")); return; }
            runOnUiThread(() -> {
                if (gone()) return;
                stopService(new Intent(this, WaitService.class)); stopService(new Intent(this, WalkService.class)); keepBack(r, p, la, ln);
                startForegroundService(new Intent(this, TripService.class).putExtra("plan", true).putExtra("deneme", sim).putExtra("google", maps)); say(p.ad + " için yönlendirme başladı."); openTrip();
                Leg f = null; for (Leg x : r.legs) if (!x.trivial()) { f = x; break; }
                if (maps && f != null && f.type == Leg.WALK && !f.own) { double a = f.lat, b = f.lng; new Handler(Looper.getMainLooper()).postDelayed(() -> { if (!Notes.openMaps(this, a, b, 2)) say("Google Haritalar açılamadı."); }, 1200); }
            });
        }).start();
    }

    // --- Dönüş yolculuğu ---
    private void keepBack(JSONArray yol) { try { pref.edit().putString("donus", new JSONObject().put("yol", yol).toString()).apply(); } catch (JSONException ignored) { } }
    /** Adresle bulunan yolculukta çıkış yeri ve binilen hatlar saklanır. */
    private void keepBack(Planner.Route r, Planner.Place p, double la, double ln) {
        if (!r.transit()) return;
        try {
            String ad = "Başladığınız yer"; JSONArray mine = places(); JSONObject old = new JSONObject(pref.getString("donus", "{}"));
            if (old.has("vad") && TripEngine.dist(la, ln, old.getDouble("vlat"), old.getDouble("vlng")) < 400) ad = old.getString("vad");
            for (int i = 0; i < mine.length(); i++) { Planner.Place m = place(mine.optJSONObject(i)); if (TripEngine.dist(la, ln, m.lat, m.lng) < 200) { ad = m.ad; break; } }
            StringBuilder b = new StringBuilder(); for (Leg x : r.legs) if (x.type != Leg.WALK) b.append(b.length() > 0 ? ";" : "").append(x.hat);
            pref.edit().putString("donus", new JSONObject().put("ad", ad).put("lat", la).put("lng", ln).put("vad", p.ad).put("vlat", p.lat).put("vlng", p.lng).put("hatlar", b.toString()).toString()).apply();
        } catch (JSONException ignored) { }
    }
    /** Yolun hatları, gelinen hatların tersten sıralanmışıyla aynı mı? */
    private static boolean sameLines(Planner.Route r, String same) {
        String[] want = same.split(";"); int k = want.length - 1;
        for (Leg x : r.legs) { if (x.type == Leg.WALK) continue; if (k < 0 || Collections.disjoint(Arrays.asList(x.hat.split(",")), Arrays.asList(want[k].split(",")))) return false; k--; }
        return k == -1;
    }

    private void back() {
        try {
            JSONObject o = new JSONObject(pref.getString("donus", "{}"));
            if (o.has("yol")) backLines(o.getJSONArray("yol"));
            else if (o.has("lat")) { Planner.Place a = new Planner.Place(), v = new Planner.Place(); a.ad = o.getString("ad"); a.lat = o.getDouble("lat"); a.lng = o.getDouble("lng"); v.ad = o.getString("vad"); v.lat = o.getDouble("vlat"); v.lng = o.getDouble("vlng"); backPlan(v, a, o.optString("hatlar")); }
            else say("Önce bir yolculuk seçin ya da yapın. Sonra tersini hazırlarım.");
        } catch (JSONException e) { say("Dönüş yolculuğu hazırlanamadı."); }
    }
    /** Dönüşün yolu yeniden aranır; geldiği hatlarla olan başa konur. */
    private void backPlan(Planner.Place start, Planner.Place home, String same) {
        new AlertDialog.Builder(this).setTitle("Dönüş yolculuğu. Çıkış: " + start.ad + ". Varış: " + home.ad + ".").setItems(new String[]{"Şimdi bulunduğum yerden başla", "Yalnızca bak, " + start.ad + " çıkışlı"}, (d, i) -> {
            if (i == 0) withLocation(() -> {
                try { pref.edit().putString("hedef", new JSONObject().put("ad", home.ad).put("adres", "").put("kod", "").put("lat", home.lat).put("lng", home.lng).toString()).apply(); } catch (JSONException ignored) { }
                goTo(home, same); }); else routes(home, start.lat, start.lng, same, true);
        }).setNegativeButton("Vazgeç", null).show();
    }

    /** Elle seçilen yolculuğun aynı hatlarla tersi. */
    private void backLines(JSONArray yol) {
        if (yol == null || yol.length() == 0) return; say("Dönüş yolculuğu hazırlanıyor.");
        new Thread(() -> {
            try {
                List<List<Stop>> lines = new ArrayList<>(); List<int[]> trip = new ArrayList<>(); int n = yol.length();
                for (int k = 0; k < n; k++) {
                    JSONObject o = yol.getJSONObject(k); String line = o.getString("hat"); List<Stop> l = EgoApi.cached(this, line);
                    if (l == null) { runOnUiThread(() -> say(line + " hattının durakları indiriliyor. Bir iki dakika sürebilir.")); l = EgoApi.download(this, line, (a, b) -> { }); }
                    int[] t = where(l, o); if (t == null) throw new JSONException("durak"); lines.add(l); trip.add(t);
                }
                List<int[]> r = Reverse.find(lines, trip); Stop home = lines.get(0).get(trip.get(0)[0]), off = lines.get(n - 1).get(trip.get(n - 1)[1]);
                if (r == null) { runOnUiThread(() -> { if (!gone()) noReverse(off, home); }); return; }
                JSONArray out = new JSONArray(); StringBuilder m = new StringBuilder(), title = new StringBuilder("Dönüş: "); Stop last = null;
                for (int k = 0; k < n; k++) {
                    List<Stop> l = lines.get(n - 1 - k); int[] t = r.get(k); Stop a = l.get(t[0]), b = l.get(t[1]); String line = yol.getJSONObject(n - 1 - k).getString("hat");
                    out.put(new JSONObject().put("hat", line).put("bin", a.kod).put("in", b.kod).put("bi", t[0]).put("ii", t[1]).put("ad", line + ", " + a.ad + " durağından " + b.ad + " durağına"));
                    title.append(k > 0 ? ", sonra " : "").append(line); double w = Reverse.gap(k == 0 ? off : last, a);
                    if (k == 0) m.append(w < 5 ? "Biniş, indiğiniz durakta." : "Biniş durağı, gelirken indiğiniz durağa kuş uçuşu " + WalkGuide.m(w) + " uzakta" + (w < 80 ? ", karşı kaldırımda olabilir." : "."));
                    else m.append(w < 5 ? "Aktarma aynı durakta." : "Aktarma durağı kuş uçuşu " + WalkGuide.m(w) + " uzakta.");
                    m.append("\n\n").append(k + 1).append(". ").append(line).append(" otobüsü: ").append(a.ad).append(" durağından binin, ").append(t[1] - t[0]).append(" durak sonra ").append(b.ad).append(" durağında inin.");
                    if (k == 0) { String s = EgoApi.schedule(this, line, a.kod); if (!s.isEmpty()) m.append(" ").append(s); }
                    m.append("\n\n"); last = b;
                }
                double w = Reverse.gap(last, home); m.append(w < 5 ? "Son durak, ilk bindiğiniz durak." : "Son durak, ilk bindiğiniz durağa kuş uçuşu " + WalkGuide.m(w) + " uzakta.");
                runOnUiThread(() -> {
                    if (gone()) return; say("");
                    new AlertDialog.Builder(this).setTitle(title).setMessage(m).setPositiveButton("Dönüşü başlat", (d, z) -> { try { run(new JSONObject().put("yol", out)); } catch (JSONException ignored) { } })
                            .setNeutralButton("Kaydet", (d, z) -> { try { pref.edit().putString("favori", favs().put(new JSONObject().put("id", "y" + System.currentTimeMillis()).put("ad", title.toString()).put("yol", out)).toString()).apply(); say(title + " kaydedildi. Kayıtlı yolculuklarım listesinden başlatabilirsiniz."); } catch (JSONException ignored) { } })
                            .setNegativeButton("Vazgeç", null).show();
                });
            } catch (JSONException e) { runOnUiThread(() -> say("Hattın durakları değişmiş. Yolculuğu yeniden seçin.")); }
            catch (Exception e) { runOnUiThread(() -> say("Dönüş hazırlanamadı. " + EgoApi.why(this))); }
        }).start();
    }
    private void noReverse(Stop off, Stop home) {
        say(""); if (!off.hasPos() || !home.hasPos()) { say("Durakların konumu bilinmediği için dönüş bulunamadı."); return; }
        Planner.Place a = new Planner.Place(), b = new Planner.Place(); a.ad = off.ad + " durağı"; a.lat = off.lat; a.lng = off.lng; b.ad = home.ad + " durağı"; b.lat = home.lat; b.lng = home.lng;
        new AlertDialog.Builder(this).setTitle("Aynı hatlarla dönüş bulunamadı").setMessage("Bu hatlar dönüşte o durakların yakınından geçmiyor.").setPositiveButton("Başka hatlarla ara", (d, w) -> backPlan(a, b, null)).setNegativeButton("Kapat", null).show();
    }
    /** Kayıtlı biniş ve inişin hattaki yeri; sıra değiştiyse durak numarasından bulunur. */
    private static int[] where(List<Stop> r, JSONObject o) {
        int a = o.optInt("bi", -1), b = o.optInt("ii", -1); String x = o.optString("bin"), y = o.optString("in");
        if (a >= 0 && b > a && b < r.size() && r.get(a).kod.equals(x) && r.get(b).kod.equals(y)) return new int[]{a, b};
        for (a = 0; a < r.size(); a++) if (r.get(a).kod.equals(x)) for (b = a + 1; b < r.size(); b++) if (r.get(b).kod.equals(y)) return new int[]{a, b};
        return null;
    }

    private void record() {
        String t;
        try (Scanner c = new Scanner(openFileInput("kayit.txt"), "UTF-8").useDelimiter("\\A")) { t = c.hasNext() ? c.next() : ""; } catch (java.io.IOException e) { t = ""; }
        if (t.isEmpty()) { say("Henüz kayıt yok. Kayıt, yolculuk bitince ya da Durdur düğmesine basınca oluşur."); return; }
        String u = t;
        new AlertDialog.Builder(this).setTitle("Son yolculuğun kaydı").setMessage(t).setPositiveButton("Gönder", (d, w) -> share(u)).setNegativeButton("Kapat", null).show();
    }

    private void sources() {
        new AlertDialog.Builder(this).setTitle("Veri kaynakları").setMessage("Canlı otobüs ve durak bilgisi: EGO Genel Müdürlüğü.\n\nToplu taşıma yolları: Transitous, transitous.org. Yaya yolu: Valhalla, FOSSGIS sunucusu. Yaya geçitleri ve ışıklar: OpenStreetMap, Overpass sunucusu. İsterseniz yürüyüşü Google Haritalar anlatır.\n\nHarita ve adres verisi: OpenStreetMap katkıcıları, openstreetmap.org/copyright. Adres araması: Photon ve telefonunuzun adres servisi. Rakım: Open-Meteo, open-meteo.com, CC BY 4.0 lisansı; Copernicus yükseklik verisi.\n\n"
                + "Yol ararken bulunduğunuz konum Transitous ve FOSSGIS sunucularına, yürüyeceğiniz yol Overpass sunucusuna, yazdığınız yer adı adres servislerine gönderilir. Neredeyim dediğinizde ve yer kaydettiğinizde konumunuz adres servisine, Neredeyim için ayrıca Open-Meteo sunucusuna sorulur. Kayıtlı yer, yol ve işaret listeleriniz telefonda durur.")
                .setPositiveButton("Kapat", null).setNeutralButton("Transitous kaynak sayfası", (d, w) -> { try { startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://transitous.org/sources/"))); } catch (ActivityNotFoundException e) { say("İnternet tarayıcısı bulunamadı."); } }).show();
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
            "Sekmeler:\n\nEkranın üstünde dört sekme var.\n\nGit: bir yere gitmek, kayıtlı yerler ve yolculuklar, dönüş, Neredeyim. Yolculuk sürerken en üstte Süren yolculuk bölümü çıkar; Durumu söyle ve Durdur oradadır.\n\nOtobüs: hattı, sonra durakları seçmek, yolculuğu başlatmak, durakta beklemek.\n\nYürüyüş: kendi yollarınızı kaydetmek, geçit ve kavşak işaretlemek.\n\nAyarlar: konuşma ve ses ayarları, durak güncelleme, deneme, yardım.\n\nO anda işe yaramayan düğmeler gizlenir; örneğin Yolculuğu başlat, duraklar seçilince çıkar.\n\n"
            + "Neredeyim:\n\nBulunduğunuz sokağın adresini ve zeminin rakımını söyler. Rakım arazi haritasından gelir, en yakın onluğa yuvarlanır; bulunduğunuz katı bilmez. Kapı numarası yandaki binanınki çıkabilir.\n\n"
            + "Bir yere gitmek:\n\nNereye gideceksiniz düğmesine basın, yeri yazın ya da söyleyin. Toplu taşıma ya da yürüyüş seçin. Durağa yürüyüşü, otobüsü, metroyu ve sonraki yürüyüşü sırayla anlatır. Ankara dışındaki yerler için Google Haritalar önerilir. Yanlış yere gidilirse Buradan yeniden hesapla düğmesini kullanın.\n\n"
            + "Bildiğiniz bir hatla gitmek:\n\n1. Hattı numarasıyla ya da listeden seçin.\n\n2. Bineceğiniz ve ineceğiniz durağı seçin.\n\n3. Durağa gelince Yolculuğu başlat düğmesine basın. Otobüsün gelişini, durakları ve ineceğiniz yeri söyler. Ekranı kapatabilirsiniz.\n\n4. Aktarma için ilk otobüsün duraklarını seçin, Aktarma ekle düğmesine basın, sonra ikinci hattı seçin.\n\n5. Yolculuğu kaydedince ana ekrana kısayol koyabilirsiniz.\n\n6. Dönüş yolculuğu düğmesi, son yolculuğunuzun tersini aynı hatlarla hazırlar.\n\n"
            + "Yolculuk sırasında:\n\nYolculuk ekranında parmağınızla süpürerek nerede olduğunuzu, sıradaki durağı ve bütün durakları okursunuz. Kulaklığın oynat düğmesi de nerede olduğunuzu söyler; o sırada müzik çalıyorsa düğme müziğe gidebilir. GPS bağlanınca ve kopunca haber verilir.\n\n"
            + "Otobüs beklerken:\n\nOtobüsüm nerede listesinde bir otobüse dokunursanız o otobüs takip edilir. Henüz kalkmamış seferi seçerseniz yoldaki otobüsler atlanır. Hattın hareket saatleri düğmesi bugünkü seferleri gösterir.\n\n"
            + "Yürürken:\n\nSaat 12 tam karşınız, saat 3 sağınız, saat 9 solunuzdur. Bildiğiniz bir yolu Yürüdüğüm yolu kaydet düğmesiyle bir kez yürüyerek öğretin. Program o yolu sonra kendiliğinden kullanır, dönüşte tersinden de anlatır. Yaya geçidi, ışıklı kavşak, alt ve üst geçitler haritada varsa söylenir. Haritada yoksa oradayken Burayı işaretle düğmesine basın; sonraki yürüyüşlerde söylenir. Sık gittiğiniz yerleri Bulunduğum konumu kaydet düğmesiyle kaydedin.\n\n"
            + "Bilgiler EGO'dan ve haritadan alınır, yanlış olabilir. Trafiği, ışıkları ve engelleri bilmez. İneceğiniz durağı şoföre de söyleyin.").setPositiveButton("Kapat", null).show();
    }

    private void refresh() {
        board.setText("Bineceğim durak: " + (from < 0 ? "seçilmedi" : stops.get(from).ad));
        exit.setText("İneceğim durak: " + (to < 0 ? "seçilmedi" : stops.get(to).ad));
        transfer.setText(legs.length() == 0 ? "Aktarma ekle" : "Aktarmayı kaldır. İlk otobüs: " + legs.optJSONObject(0).optString("ad"));
        pref.edit().putString("hat", hat).apply(); shape();
    }

    private int loads;   // indirme sürerken başka hat seçilirse geç gelen yanıt seçimi bozmaz
    private void loadLine(boolean force) {
        String want = hatBox.getText().toString().trim();
        if (want.isEmpty()) { say("Hat numarasını yazın."); return; }
        int turn = ++loads; List<Stop> old = force ? null : EgoApi.cached(this, want);
        if (old != null) { use(want, old); return; }
        load.setEnabled(false); say(want + " hattının durakları indiriliyor. Bir iki dakika sürebilir.");
        new Thread(() -> {
            int[] said = {0};
            try {
                List<Stop> r = EgoApi.download(this, want, (d, t) -> {
                    int q = d * 4 / t;
                    if (q > said[0] && q < 4) { said[0] = q; runOnUiThread(() -> say("Yüzde " + q * 25 + " indi.")); }
                });
                runOnUiThread(() -> { if (gone()) return; load.setEnabled(true); if (turn == loads) use(want, r); });
            } catch (Exception e) {
                runOnUiThread(() -> { load.setEnabled(true); say("Duraklar indirilemedi. " + (e.getMessage() != null && e.getMessage().startsWith("Bu numarayla") ? e.getMessage() : EgoApi.why(this))); });
            }
        }).start();
    }

    private void use(String h, List<Stop> r) {
        hideKeys(); hat = h; stops = r; from = to = -1;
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
        lv.setOnItemClickListener((a, b, pos, id) -> { d.dismiss(); hideKeys(); pick.on(shown.get(pos)); });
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
            to = i; try { keepBack(new JSONArray(legs.toString()).put(legNow())); } catch (JSONException ignored) { }
            refresh(); say("İniş: " + stops.get(i).ad + ", arada " + (to - from) + " durak." + (legs.length() > 0 ? " Aktarmalı yolculuk hazır. Tersi için Git sekmesindeki Dönüş yolculuğu düğmesine basın." : ""));
        });
    }

    private interface Got { void at(Location l); }

    private void here(Got g) {
        if (!ready()) return;
        locate(g);
    }

    private void locate(Got g) {
        LocationManager lm = (LocationManager) getSystemService(LOCATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 28 && !lm.isLocationEnabled()) { say("Telefonun konum özelliği kapalı. Hızlı ayarlardan Konum düğmesini açıp yeniden deneyin."); return; }
        say("Konumunuz alınıyor.");
        try {
            if (Build.VERSION.SDK_INT >= 31)
                lm.getCurrentLocation(LocationManager.FUSED_PROVIDER, new LocationRequest.Builder(1000).setQuality(LocationRequest.QUALITY_HIGH_ACCURACY).build(), null, getMainExecutor(),
                        l -> { if (gone()) return; if (l == null) say("Konum alınamadı. GPS bağlanamadı, açık havada ya da pencere yanında yeniden deneyin."); else g.at(l); });
            else lm.requestSingleUpdate(LocationManager.GPS_PROVIDER, new LocationListener() {
                @Override public void onLocationChanged(Location l) { if (!gone()) g.at(l); }
                @Override public void onStatusChanged(String p, int s, Bundle b) {}
                @Override public void onProviderEnabled(String p) {}
                @Override public void onProviderDisabled(String p) { say("Telefonun konum özelliği kapalı."); }
            }, Looper.getMainLooper());
        } catch (SecurityException | IllegalArgumentException e) { say("Konum alınamadı. Konum iznini denetleyin."); }
    }

    private void start(boolean sim) { start(sim, false); }

    private void start(boolean sim, boolean car) {
        if (stops == null || from < 0 || to <= from) { tab(1); say(stops == null ? "Önce Otobüs sekmesinde hattı yükleyin." : "Otobüs sekmesi açıldı. Önce bineceğiniz ve ineceğiniz durağı seçin."); return; }
        try {
            JSONArray a = new JSONArray();
            for (int i = 0; i <= legs.length(); i++) {
                JSONObject o = i < legs.length() ? legs.getJSONObject(i) : legNow();
                a.put(new JSONObject().put("hat", o.getString("hat")).put("bin", o.getInt("bi")).put("in", o.getInt("ii")));
            }
            stopService(new Intent(this, WaitService.class)); stopService(new Intent(this, WalkService.class));
            startForegroundService(new Intent(this, TripService.class).putExtra("yol", a.toString()).putExtra("deneme", sim).putExtra("araba", car)); keepBack(new JSONArray(legs.toString()).put(legNow())); openTrip();
        } catch (JSONException e) { say("Yolculuk başlatılamadı."); }
    }

    private void withLocation(Runnable r) {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) { r.run(); return; }
        afterPermission = r;
        requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, 1);
    }
    @Override public void onRequestPermissionsResult(int code, String[] p, int[] g) {
        if (code == 3) { Runnable m = afterMic; afterMic = null; if (g.length > 0 && g[0] == PackageManager.PERMISSION_GRANTED) { if (m != null) m.run(); } else say("Sesle söylemek için mikrofon izni gerekiyor."); return; }
        Front.startGps(this); if (code != 1) return;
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
            new AlertDialog.Builder(this).setTitle(t[i]).setItems(new String[]{"Başlat", "Dönüş yolculuğu", "Ana ekrana kısayol koy", "Sil"}, (e, w) -> {
                if (w == 0) run(a.optJSONObject(i));
                else if (w == 1) backLines(a.optJSONObject(i).optJSONArray("yol"));
                else if (w == 2) shortcut(a.optJSONObject(i));
                else new AlertDialog.Builder(this).setTitle(t[i] + " silinsin mi?").setPositiveButton("Sil", (f, z) -> { a.remove(i); pref.edit().putString("favori", a.toString()).apply(); say("Silindi."); }).setNegativeButton("Vazgeç", null).show();
            }).setNegativeButton("Vazgeç", null).show()
        ).setNegativeButton("Kapat", null).show();
    }

    /** Kayıtlı yolculuğu seçer ve başlatır. Duraklar numarasından bulunur, çünkü sıra güncellemeyle değişebilir. */
    private void run(JSONObject fav) {
        JSONArray l = fav.optJSONArray("yol"), out = new JSONArray();
        for (int n = 0; l != null && n < l.length(); n++) {
            JSONObject o = l.optJSONObject(n); String line = o.optString("hat");
            List<Stop> r = EgoApi.cached(this, line);
            if (r == null) { hatBox.setText(line); tab(1); say(line + " hattını yeniden yükleyin."); return; }
            int[] at = where(r, o); int a = at == null ? -1 : at[0], b = at == null ? -1 : at[1];
            if (a < 0 || b < 0) { say(line + " hattının durakları değişmiş, yeniden seçin."); tab(1); return; }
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
