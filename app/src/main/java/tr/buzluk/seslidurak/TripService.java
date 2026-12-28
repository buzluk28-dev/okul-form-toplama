package tr.buzluk.seslidurak;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.location.*;
import android.media.*;
import android.media.session.*;
import android.os.*;
import org.json.*;
import java.util.*;

/** Ekran kapalıyken de konumu izler ve durakları seslendirir. Yolculuk bir ya da birkaç otobüsten oluşabilir. */
public class TripService extends Service implements LocationListener, TripEngine.Listener {
    static final String NEXT = "sonraki", STOP = "durdur", WHERE = "neredeyim", RELOAD = "duzeltildi";
    static volatile boolean running;
    static volatile Stop board;              // sıradaki (ya da şimdiki) biniş durağı
    static volatile String boardHat = "", lastArrival = "";

    private final Handler h = new Handler(Looper.getMainLooper());
    private static TripService self; private long lastSaid;

    /** Yolculuk ekranının okuduğu durum. Ekran da servis de ana iş parçacığında çalışır. */
    static TripActivity.View1 snapshot() {
        TripActivity.View1 v = new TripActivity.View1(); TripService t = self;
        if (t == null || !running && t.engine == null || t.legs.isEmpty() || t.engine == null && t.guide == null) { v.top.add(lastArrival.isEmpty() ? "Şu anda çalışan bir yolculuk yok." : "Yolculuk bitti. " + lastArrival); return v; }
        Leg l = t.legs.get(t.leg); boolean rail = l.type == Leg.RAIL; v.key = t.leg + "/" + System.identityHashCode(t.guide != null ? t.guide : t.engine);
        v.active = running; v.done = t.leg == t.legs.size() - 1 && t.engine != null && t.engine.isDone();
        if (t.guide != null) {
            v.top.add("Yürüyorsunuz: " + (l.stopLike ? l.place() : l.to)); v.top.addAll(t.guide.lines()); v.listTitle = "Yolun tarifi"; v.rows.addAll(t.guide.rows());
        } else {
            v.top.add(l.type == Leg.BUS ? "Hat: " + l.hat.replace(",", " ya da ") : l.line()); if (rail) v.top.add("Yer altında konum alınamaz, istasyon anonslarını dinleyin.");
            for (String s : t.engine.lines()) v.top.add(rail ? station(s) : s); v.listTitle = rail ? "Bütün istasyonlar" : "Bütün duraklar"; for (String s : t.engine.rows()) v.rows.add(rail ? station(s) : s);
        }
        if (t.gps != null && !rail) v.top.add(t.gps.line());
        if (t.bus != null) v.top.add("Otobüs: " + t.bus.status());
        int k = t.leg + 1; while (k < t.legs.size() && t.legs.get(k).trivial()) k++;
        v.more = running && k < t.legs.size() || running && t.plan;
        if (k < t.legs.size()) { Leg n = t.legs.get(k); v.top.add("Sonraki adım: " + (n.type == Leg.WALK ? n.goal() + WalkGuide.m(n.metre) + " yürüyüş" : n.ride())); }
        return v;
    }
    /** İşaretleme için son güvenilir konum; yoksa null. */
    static double[] position() { TripService t = self; return t == null || t.simulated || t.gps == null || !t.gps.on() ? null : t.here; }
    private static String station(String s) { return s.replace("durağına", "istasyonuna").replace("durağını", "istasyonunu").replace("durağında", "istasyonunda").replace("durağı", "istasyonu").replace("durakta", "istasyonda").replace("durak", "istasyon"); }

    /** İnilecek durağa yaklaşırken bilgi 10 saniyede bir yinelenir. */
    private final Runnable repeat = new Runnable() {
        @Override public void run() {
            if (!running) return;
            if (engine != null && (gps == null || gps.on()) && legs.get(leg).type != Leg.RAIL && sp != null) {
                if (sp.busy()) lastSaid = Math.max(lastSaid, SystemClock.elapsedRealtime() - 7000);   // uzun söz bitince hemen üstüne konuşulmaz
                else if (SystemClock.elapsedRealtime() - lastSaid >= 10000) { String s = engine.approach(); if (!s.isEmpty() && getSharedPreferences("ayar", 0).getBoolean("tekrar", true)) say(s, false); }
            }
            h.postDelayed(this, 500);
        }
    };
    private Speaker sp;
    private TripEngine engine;
    private WalkGuide guide;                 // yürürken engine yerine bu çalışır
    private Compass compass;
    private List<Stop> seg;
    private final List<Leg> legs = new ArrayList<>();
    static volatile double[] walkTo;          // şu anki yürüyüşün hedefi, Google Haritalar için
    private boolean google, car; private int firstLeg;
    private boolean kept;
    private final StringBuilder record = new StringBuilder();   // son yolculuğun kaydı, yalnızca telefonda durur
    private boolean plan, walking;            // walking: yeni yürüyüş yolu isteniyor
    private long legStart; private double[] here;
    private int leg;
    private LocationManager lm;
    private PowerManager.WakeLock wl;
    private MediaSession ms;
    private BusWatch bus;
    private boolean everyStop, simulated, busTried;
    private GpsState gps; private int noRoute;

    // Doğru otobüs denetimi: telefonun izi ile EGO'daki otobüs konumları karşılaştırılır.
    private final ArrayDeque<double[]> track = new ArrayDeque<>();   // zaman, enlem, boylam, hız
    private final Map<String, Set<Long>> match = new HashMap<>();
    private int checks; private boolean checking, checkDone;

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        if (i == null) { stopSelf(); return START_NOT_STICKY; }
        if (STOP.equals(i.getAction())) { finish(running ? "Takip durduruldu." : null); return START_NOT_STICKY; }
        if (WHERE.equals(i.getAction())) { if (!where()) stopSelf(); return START_NOT_STICKY; }
        if (NEXT.equals(i.getAction())) { if (running) advance(true); else stopSelf(); return START_NOT_STICKY; }
        if (RELOAD.equals(i.getAction())) {
            for (Leg l : legs) for (Stop s : l.stops) if (s.kod.equals(i.getStringExtra("kod"))) { s.lat = i.getDoubleExtra("lat", s.lat); s.lng = i.getDoubleExtra("lng", s.lng); }
            if (!running) stopSelf();
            return START_NOT_STICKY;
        }
        begin(i);
        return START_NOT_STICKY;
    }

    private boolean where() {
        if (sp == null || engine == null && guide == null) return false;
        Leg l = legs.get(leg);
        String s = guide != null ? "Yürüyorsunuz: " + l.to + ". " + guide.status() : (l.type == Leg.RAIL ? l.line() + ". " : "") + engine.status();
        sp.say(s + (bus != null ? " " + bus.status() : ""), true);
        return true;
    }

    private void begin(Intent i) {
        cleanup();
        simulated = i.getBooleanExtra("deneme", false); car = i.getBooleanExtra("araba", false); record.setLength(0);
        Notification n = Notes.build(this, "Yolculuk takip ediliyor", new String[]{"Durumu söyle", "Sonraki adıma geç", "Durdur"},
                new Intent[]{new Intent(this, TripService.class).setAction(WHERE), new Intent(this, TripService.class).setAction(NEXT), new Intent(this, TripService.class).setAction(STOP)});
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION);
            else startForeground(1, n);
        } catch (RuntimeException e) { stopSelf(); return; }
        sp = Speaker.acquire(this);
        plan = i.getBooleanExtra("plan", false); google = plan && !simulated && i.getBooleanExtra("google", false);
        try {
            if (plan) legs.addAll(Planner.load(this).legs);
            JSONArray a = new JSONArray(plan ? "[]" : i.getStringExtra("yol"));
            for (int k = 0; k < a.length(); k++) {
                JSONObject o = a.getJSONObject(k); String hat = o.getString("hat");
                List<Stop> all = EgoApi.cached(this, hat); int from = o.getInt("bin"), to = o.getInt("in");
                if (all == null || from < 0 || to >= all.size() || from >= to) throw new JSONException("durak");
                legs.add(Leg.bus(hat, new ArrayList<>(all.subList(from, to + 1))));
            }
            if (legs.isEmpty()) throw new JSONException("bos");
        } catch (Exception e) { finish(plan ? "Yol okunamadı. Hedefi yeniden arayın." : "Duraklar okunamadı. Hattı yeniden yükleyin."); return; }

        everyStop = getSharedPreferences("ayar", 0).getBoolean("hepsi", true);
        self = this; h.postDelayed(repeat, 3000);
        running = true; lastArrival = ""; noRoute = 0;
        wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:yolculuk");
        wl.acquire(5 * 60 * 60 * 1000L);
        headset();
        if (plan) {
            compass = new Compass(this);
            say((simulated ? "Deneme başladı. " : "Yönlendirme başladı. ") + "Geçitleri haritadan söylerim; ışığın rengini ve gelen araçları bilmem. Bastonunuzu ve kulağınızı esas alın.", false);
            while (leg + 1 < legs.size() && legs.get(leg).trivial()) leg++;
            firstLeg = leg; startLeg(leg); say(intro(), false);
        } else startLeg(0);
        if (!plan) say((simulated ? "Deneme yolculuğu başladı. " : car ? "Araba denemesi başladı. Otobüs bilgisi söylenmeyecek. " : "Takip başlatıldı. ") + legs.get(0).hat + " hattı. İneceğiniz durak " + end(0)
                + "." + (legs.size() > 1 ? " Oradan " + legs.get(1).hat + " hattına aktarma var." : ""), false);
        if (simulated) { simulate(); return; }
        lm = Gps.start(this, this);
        if (lm == null) { finish("Konum alınamıyor. Konum iznini denetleyin."); return; }
        gps = new GpsState(TripEngine.MAX_ACC, this::gpsChange);
    }

    private String end(int k) { return legs.get(k).to; }

    private void startLeg(int k) {
        keep(); kept = false;
        leg = k; Leg l = legs.get(k); legStart = SystemClock.elapsedRealtime(); engine = null; guide = null;
        walkTo = null;
        if (l.type == Leg.WALK) { guide = walkGuide(l); guide.quiet = google && !l.own; walkTo = new double[]{l.lat, l.lng}; }
        else { seg = l.stops; engine = new TripEngine(seg, this, k == 0 && !plan ? 200 : 1500); engine.car = car; }
        // Yürürken "Otobüsüm nerede?" bir sonraki otobüsü sorar.
        Leg b = l; for (int j = k; j < legs.size() && b.type != Leg.BUS; j++) b = legs.get(j);
        board = b.type == Leg.BUS ? b.first() : null; boardHat = b.hat;
        if (bus != null) { bus.stop(); bus = null; }
        busTried = false; checks = 0; checkDone = false; checking = false; match.clear(); track.clear();
    }

    private WalkGuide walkGuide(Leg l) {
        return l.guide(new WalkGuide.Listener() {
            @Override public void say(String t, boolean urgent) { if (urgent) buzz(150, 1); TripService.this.say(t, urgent); }
            @Override public void arrived() { h.post(() -> { if (running && legs.get(leg) == l) advance(false); }); }
            @Override public void lostPath() { if (simulated) return; if (l.own) TripService.this.say("Kendi yolunuzdan uzaklaştınız. Yola dönün ya da bilen birine sorun.", true); else rewalk(l); }
        });
    }

    /** Yoldan ayrılınca bulunulan yerden aynı hedefe yeni yürüyüş yolu alınır. */
    private void rewalk(Leg l) {
        if (walking || here == null) return;
        walking = true; double a = here[0], b = here[1]; int k = leg; if (noRoute == 0) say("Yeni yol aranıyor.", false);
        new Thread(() -> {
            Leg n = null; try { n = Planner.walk(TripService.this, a, b, l.lat, l.lng, l.to, l.stopLike); } catch (Exception ignored) { }
            Leg q = n;
            h.post(() -> {
                walking = false; if (!running || leg != k) return;
                if (q == null) { if (noRoute++ == 0) say("Yeni yol alınamadı. İnternet gelince yeniden denenecek.", false); if (guide != null) guide.retry(); return; }
                noRoute = 0;
                legs.set(k, q); guide = walkGuide(q); guide.quiet = google; say("Yeni yol bulundu, " + WalkGuide.m(q.metre) + ".", false);
            });
        }).start();
    }

    /** Başlayan adımın kısa anlatımı. */
    private String intro() {
        Leg l = legs.get(leg);
        if (l.type == Leg.WALK) {
            String s = l.goal() + (l.own ? "kendi yolunuzdan " : "") + WalkGuide.m(l.metre) + " yürüyeceksiniz." + (l.side.isEmpty() ? "" : " Varınca " + l.sideText() + ".") + (l.spotText().isEmpty() ? "" : " " + l.spotText());
            if (!google || l.own) return s;
            if (leg == firstLeg) return s + " Yolu Google Haritalar anlatacak, orada Başlat düğmesine basın. Varınca ben devam ederim.";
            Notes.walk(this, l.to, l.lat, l.lng);
            return s + " Yol tarifi için gelen bildirime dokunun, Google Haritalar açılır.";
        }
        if (l.type == Leg.RAIL) return l.describe() + " Yer altında konum alınamaz, istasyon anonslarını dinleyin. Trenden inip dışarı çıkınca devam ederim. Devam etmezsem Sonraki adıma geç düğmesine basın.";
        return l.describe();
    }

    /** Yürüyüş ya da tren bitince bir sonraki adıma geçer. */
    private void advance(boolean manual) {
        Leg old = legs.get(leg); int k = leg + 1;
        while (k < legs.size() && legs.get(k).trivial()) k++;
        if (k >= legs.size()) {
            keep();   // elle bitirilen son otobüsün kaydı kaybolmasın
            if (old.type == Leg.WALK) { buzz(800, 2); lastArrival = old.to + " hedefine vardım."; say("Hedefinize geldiniz. " + (old.side.isEmpty() ? old.to + " birkaç metre çevrenizde." : old.sideText() + "."), true); }
            else { lastArrival = old.to + (old.type == Leg.RAIL ? " istasyonunda" : " durağında") + " indim."; say("Son adımdaydınız, yolculuk tamamlandı.", true); }
            offerBack(); if (!simulated) Notes.arrived(this, lastArrival.isEmpty() ? "Vardım." : lastArrival);
            if (bus != null) { bus.stop(); bus = null; }
            engine = null; guide = null; running = false; h.postDelayed(() -> finish(null), 15000); return;
        }
        if (!plan) { transfer(); return; }
        String head = manual ? "Sonraki adım. " : old.type == Leg.WALK && old.stopLike ? (old.side.isEmpty() ? old.place() + " birkaç metre yakınınızda" : old.sideText() + ", birkaç metre yakınınızda") + ". Tam yerini bastonla bulun. " : "";
        if (old.type == Leg.WALK) buzz(400, 2);
        startLeg(k); say(head + intro(), manual);
    }

    private void offerBack() {
        for (Leg l : legs) if (l.type != Leg.WALK) { say("Bu yolculuğun tersini isterseniz yolculuk ekranında Dönüş yolculuğunu hazırla düğmesine basın.", false); return; }
    }

    /** Biten otobüs parçasının durak kaydını dosyaya ekler. */
    private void keep() {
        if (engine == null || simulated || kept || legs.isEmpty()) return;
        kept = true;
        long off = System.currentTimeMillis() - SystemClock.elapsedRealtime(); String r = engine.report(off);
        if (record.length() == 0) record.append(new java.text.SimpleDateFormat("d MMMM yyyy, HH:mm", new Locale("tr", "TR")).format(new Date())).append(car ? ", araba denemesi" : "").append("\n");
        record.append("\n").append(legs.get(leg).hat).append(" hattı, ").append(seg.get(0).ad).append(" - ").append(seg.get(seg.size() - 1).ad).append("\n").append(r);
        try (java.io.Writer w = new java.io.OutputStreamWriter(openFileOutput("kayit.txt", 0), java.nio.charset.StandardCharsets.UTF_8)) { w.write(record.toString()); } catch (java.io.IOException ignored) { }
    }

    /** Kulaklığın oynat/duraklat düğmesi "Neredeyim?" der. */
    private void headset() {
        ms = new MediaSession(this, "SesliDurak");
        ms.setCallback(new MediaSession.Callback() {
            @Override public void onPlay() { where(); }
            @Override public void onPause() { where(); }
            @Override public void onStop() { where(); }
        }, h);
        ms.setPlaybackState(new PlaybackState.Builder().setActions(PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_STOP)
                .setState(PlaybackState.STATE_PLAYING, 0, 1).build());
        ms.setActive(true);
        // Android düğmeyi en son ses çalan uygulamaya verir; bu yüzden yarım saniyelik sessizlik çalınır.
        new Thread(() -> {
            try {
                int rate = 8000; byte[] z = new byte[rate];
                AudioTrack t = new AudioTrack.Builder().setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build())
                        .setAudioFormat(new AudioFormat.Builder().setSampleRate(rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
                        .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(z.length).build();
                t.write(z, 0, z.length); t.play(); Thread.sleep(700); t.release();
            } catch (Exception ignored) { }
        }).start();
    }

    /** GPS bağlandı ya da koptu. Yer altında kopması olağandır, orada yalnızca geri gelişi söylenir. */
    private void gpsChange(boolean on, String text) {
        if (!running) return; Leg l = legs.get(leg);
        if (on) { buzz(80, 1); say(text, false); return; }
        if (l.type == Leg.RAIL || engine != null && engine.isDone()) return;
        buzz(200, 3); say(text + (l.type == Leg.BUS ? " Durak uyarıları gelmeyebilir." + (car ? "" : " Şoföre haber verin.") : ""), true);
    }

    @Override public void onLocationChanged(Location l) {
        if (!running) return;
        float acc = l.hasAccuracy() ? l.getAccuracy() : 999;
        if (gps != null) gps.at(l);
        double v = l.hasSpeed() ? l.getSpeed() : 0;
        if (acc <= TripEngine.MAX_ACC) here = new double[]{l.getLatitude(), l.getLongitude()};
        if (guide != null) {
            guide.onLocation(l.getLatitude(), l.getLongitude(), acc, compass == null ? Double.NaN : compass.get(l), l.getElapsedRealtimeNanos() / 1000000);
            // Durağa yaklaşırken otobüsün ne kadar kaldığı da izlenir.
            if (bus == null && !busTried && !WaitService.running && guide != null && guide.left() < 250 && leg + 1 < legs.size() && board != null) {
                int j = leg + 1; while (j < legs.size() && legs.get(j).trivial()) j++;
                if (j < legs.size() && legs.get(j).type == Leg.BUS) { busTried = true; bus = new BusWatch(this, boardHat, board.kod, null, null, this::say); }
            }
            return;
        }
        TripEngine e = engine;
        if (e == null) return;
        if (legs.get(leg).type == Leg.RAIL) {
            // Yer altından çıkınca iniş istasyonunun yakınındaysa adım tamamdır.
            Stop x = seg.get(seg.size() - 1); double d = TripEngine.dist(l.getLatitude(), l.getLongitude(), x.lat, x.lng), b = TripEngine.dist(l.getLatitude(), l.getLongitude(), board0().lat, board0().lng);
            if (acc <= 40 && d < 250 && d < b && SystemClock.elapsedRealtime() - legStart > 90000) { say(x.ad + " istasyonundasınız.", false); advance(false); return; }
        }
        e.onLocation(l.getLatitude(), l.getLongitude(), acc, l.getElapsedRealtimeNanos() / 1000000);
        if (e != engine || e.isDone() || acc > TripEngine.MAX_ACC) return;

        // Durakta beklerken otobüsün gelişini de söyler; otobüs hareket edince susar.
        if (legs.get(leg).type != Leg.BUS || car) return;
        if (bus == null && !busTried && !WaitService.running && e.nextIndex() <= 1 && e.toBoard() < 250 && v < 3) {
            busTried = true; bus = new BusWatch(this, legs.get(leg).hat, board.kod, null, null, this::say);
        } else if (bus != null && (v > 5 || e.nextIndex() > 1)) { bus.stop(); bus = null; }

        long now = System.currentTimeMillis();
        track.addLast(new double[]{now, l.getLatitude(), l.getLongitude(), v});
        while (!track.isEmpty() && now - track.peekFirst()[0] > 300000) track.removeFirst();
        if (!checking && !checkDone && v > 5) { checking = true; h.postDelayed(this::check, 40000); }
    }

    private Stop board0() { return seg.get(0); }

    private void check() {
        if (!running || engine == null || checkDone) return;
        String hat = legs.get(leg).hat; int k = leg; String kod = seg.get(seg.size() - 1).kod;
        new Thread(() -> {
            List<EgoApi.Bus> r = null;
            try { r = BusWatch.ask(hat, kod); } catch (Exception ignored) { }
            List<EgoApi.Bus> q = r;
            h.post(() -> { if (running && k == leg) compare(hat, q); });
        }).start();
    }

    private void compare(String hat, List<EgoApi.Bus> r) {
        if (r != null) for (EgoApi.Bus b : r) {
            if (!b.live() || b.time == 0) continue;
            for (double[] p : track) if (Math.abs(p[0] - b.time) <= 6000 && p[3] > 3 && TripEngine.dist(p[1], p[2], b.lat, b.lng) < 130) {
                Set<Long> s = match.get(b.arac); if (s == null) match.put(b.arac, s = new HashSet<>());
                s.add(b.time);
                if (s.size() >= 2) { checkDone = true; say("Doğru otobüstesiniz: " + b.hat + ", araç numarası " + b.arac.replace("-", " ") + ".", false); return; }
                break;
            }
        }
        if (++checks >= 10) { checkDone = true; say(hat.replace(",", " ya da ") + " otobüsünde olduğunuzu EGO bilgisinden doğrulayamadım. Emin değilseniz şoföre sorun.", false); }
        else h.postDelayed(this::check, 30000);
    }

    @Override public void onProviderDisabled(String p) { say("Telefonun konum özelliği kapalı. Lütfen açın.", true); }
    @Override public void onProviderEnabled(String p) { say("Telefonun konum özelliği açıldı.", false); }
    @Override public void onStatusChanged(String p, int s, Bundle b) {}

    @Override public void onEvent(TripEngine.Kind k, String text) {
        if (legs.get(leg).type == Leg.RAIL && k == TripEngine.Kind.OFF_ROUTE) return;   // metro düz gitmez, yer altında konum şaşar
        if (legs.get(leg).type == Leg.RAIL) text = text.replace(" İniş düğmesine basın.", "").replace(" Şoföre sorun.", "").replace("durağına", "istasyonuna").replace("durağa", "istasyona").replace("durağı", "istasyonu").replace("durakta", "istasyonda").replace("durak", "istasyon");
        if (k == TripEngine.Kind.MISSED && plan) text += " İnince Buradan yeniden hesapla düğmesine basın.";
        switch (k) {
            case STOP: if (everyStop) say(text, false); break;
            case REMAIN: case INFO: say(text, false); break;
            case NEXT_IS_EXIT: buzz(400, 1); say(text, true); break;
            case NEAR_EXIT: buzz(400, 2); say(text, false); break;
            case OFF_ROUTE: buzz(200, 2); say(text, false); break;
            case MISSED: buzz(800, 4); say(text, true); say(text, false); TripEngine e = engine; h.postDelayed(() -> { if (e != null && engine == e && !e.isDone()) finish("On dakikadır durağınıza dönülmedi, takip durduruldu."); }, 600000); break;
            case ARRIVED:
                buzz(800, 4); say(text, true); say(text, false);
                if (leg + 1 < legs.size()) { h.post(() -> { if (!running) return; if (plan) advance(false); else transfer(); }); break; }
                lastArrival = end(leg) + " durağında otobüsten indim.";
                // Durağın gerçek geçiş mesafesi de ölçülsün diye kayıt biraz sonra yazılır.
                if (car) h.postDelayed(() -> { keep(); say("Deneme kaydı hazır. Uygulamada Son yolculuğun kaydı düğmesinden okuyabilir ya da gönderebilirsiniz.", false); }, 14000);
                else { offerBack(); if (!simulated) Notes.arrived(this, lastArrival); }
                h.postDelayed(() -> finish(null), 25000);
                break;
        }
    }

    private void transfer() {
        Stop off = seg.get(seg.size() - 1);
        startLeg(leg + 1);
        double d = off.hasPos() && board.hasPos() ? TripEngine.dist(off.lat, off.lng, board.lat, board.lng) : -1;
        say("Şimdi " + legs.get(leg).hat + " hattına aktarma. Biniş durağı " + board.ad + (off.kod.equals(board.kod) ? ", aynı durak." : d >= 0 ? ", yaklaşık " + TripEngine.meters(d) + " uzakta." : ".")
                + " İneceğiniz durak " + end(leg) + ".", false);
    }

    private void say(String t, boolean urgent) { lastSaid = SystemClock.elapsedRealtime(); if (sp != null) sp.say(t, urgent); }

    private void buzz(int ms, int times) {
        long[] p = new long[times * 2];
        for (int i = 0; i < times; i++) { p[i * 2] = i == 0 ? 0 : 250; p[i * 2 + 1] = ms; }
        Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        if (v != null) v.vibrate(VibrationEffect.createWaveform(p, -1));
    }

    /** Otobüse binmeden dinlemek için. Konuşma bitmeden bir sonraki noktaya geçilmez, söylenen metreler tutar. */
    private void simulate() {
        ArrayDeque<Runnable> q = new ArrayDeque<>(); long clock = 0;
        for (int k = 0; k < legs.size(); k++) {
            int mine = k; Leg w = legs.get(k); if (w.trivial()) continue;
            if (w.type == Leg.WALK) for (int j = 1; j < w.path.size(); j++) {
                double[] p = w.path.get(j - 1), z = w.path.get(j); double d = TripEngine.dist(p[0], p[1], z[0], z[1]), dir = TripEngine.bearing(p[0], p[1], z[0], z[1]); int n = (int) Math.max(1, Math.round(d / 4));
                for (int x = 1; x <= n; x++) {
                    double la = p[0] + (z[0] - p[0]) * x / n, ln = p[1] + (z[1] - p[1]) * x / n; clock += 3500; long c = clock;
                    q.add(() -> { if (guide != null && leg == mine) guide.onLocation(la, ln, 5, dir, c); });
                }
            } else {
                Stop prev = null;
                for (Stop s : w.stops) {
                    if (!s.hasPos()) continue;
                    for (int j = prev == null ? 8 : 1; j <= 8; j++) {
                        double la = prev == null ? s.lat : prev.lat + (s.lat - prev.lat) * j / 8, ln = prev == null ? s.lng : prev.lng + (s.lng - prev.lng) * j / 8; clock += 15000; long c = clock;
                        q.add(() -> { if (engine != null && leg == mine) engine.onLocation(la, ln, 5, c); });
                    }
                    prev = s;
                }
            }
        }
        h.postDelayed(new Runnable() {
            @Override public void run() {
                if (!running || q.isEmpty()) return;
                if (sp != null && sp.busy()) { h.postDelayed(this, 250); return; }
                q.poll().run(); h.postDelayed(this, 130);
            }
        }, 1500);
    }

    private void finish(String text) {
        keep();
        running = false; board = null; walkTo = null;
        h.removeCallbacksAndMessages(null);
        if (lm != null) { lm.removeUpdates(this); lm = null; }
        if (bus != null) { bus.stop(); bus = null; }
        if (gps != null) { gps.stop(); gps = null; }
        engine = null; guide = null;
        if (text != null) { if (sp == null) sp = Speaker.acquire(this); say(text, true); h.postDelayed(() -> stopSelf(), 5000); }
        else stopSelf();
    }

    private void cleanup() {
        running = false; board = null; walkTo = null;
        h.removeCallbacksAndMessages(null);
        if (lm != null) { lm.removeUpdates(this); lm = null; }
        if (bus != null) { bus.stop(); bus = null; }
        if (ms != null) { ms.setActive(false); ms.release(); ms = null; }
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) { Speaker.release(); sp = null; }
        if (compass != null) { compass.stop(); compass = null; }
        if (gps != null) { gps.stop(); gps = null; }
        engine = null; guide = null; leg = 0; walking = false; here = null; legs.clear();
    }

    @Override public void onDestroy() { if (self == this) self = null; cleanup(); super.onDestroy(); }
}
