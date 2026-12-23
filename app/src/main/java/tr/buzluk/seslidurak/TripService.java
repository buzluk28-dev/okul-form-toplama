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
    static final String STOP = "durdur", WHERE = "neredeyim", RELOAD = "duzeltildi";
    static volatile boolean running;
    static volatile Stop board;              // sıradaki (ya da şimdiki) biniş durağı
    static volatile String boardHat = "", lastArrival = "";

    private final Handler h = new Handler(Looper.getMainLooper());
    private Speaker sp;
    private TripEngine engine;
    private List<Stop> seg;
    private final List<String> hats = new ArrayList<>();
    private final List<List<Stop>> legs = new ArrayList<>();
    private int leg;
    private LocationManager lm;
    private PowerManager.WakeLock wl;
    private MediaSession ms;
    private BusWatch bus;
    private boolean everyStop, lost, simulated, busTried;
    private long lastGood;

    // Doğru otobüs denetimi: telefonun izi ile EGO'daki otobüs konumları karşılaştırılır.
    private final ArrayDeque<double[]> track = new ArrayDeque<>();   // zaman, enlem, boylam, hız
    private final Map<String, Set<Long>> match = new HashMap<>();
    private int checks; private boolean checking, checkDone;

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        if (i == null) { stopSelf(); return START_NOT_STICKY; }
        if (STOP.equals(i.getAction())) { finish(running ? "Takip durduruldu." : null); return START_NOT_STICKY; }
        if (WHERE.equals(i.getAction())) { if (!where()) stopSelf(); return START_NOT_STICKY; }
        if (RELOAD.equals(i.getAction())) {
            for (List<Stop> l : legs) for (Stop s : l) if (s.kod.equals(i.getStringExtra("kod"))) { s.lat = i.getDoubleExtra("lat", s.lat); s.lng = i.getDoubleExtra("lng", s.lng); }
            if (!running) stopSelf();
            return START_NOT_STICKY;
        }
        begin(i);
        return START_NOT_STICKY;
    }

    private boolean where() {
        if (engine == null || sp == null) return false;
        sp.say(engine.status() + (bus != null ? " " + bus.status() : ""), true);
        return true;
    }

    private void begin(Intent i) {
        cleanup();
        simulated = i.getBooleanExtra("deneme", false);
        Notification n = Notes.build(this, "Yolculuk takip ediliyor", new String[]{"Neredeyim", "Takibi durdur"},
                new Intent[]{new Intent(this, TripService.class).setAction(WHERE), new Intent(this, TripService.class).setAction(STOP)});
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION);
            else startForeground(1, n);
        } catch (RuntimeException e) { stopSelf(); return; }
        sp = Speaker.acquire(this);
        try {
            JSONArray a = new JSONArray(i.getStringExtra("yol"));
            for (int k = 0; k < a.length(); k++) {
                JSONObject o = a.getJSONObject(k); String hat = o.getString("hat");
                List<Stop> all = EgoApi.cached(this, hat); int from = o.getInt("bin"), to = o.getInt("in");
                if (all == null || from < 0 || to >= all.size() || from >= to) throw new JSONException("durak");
                hats.add(hat); legs.add(new ArrayList<>(all.subList(from, to + 1)));
            }
            if (legs.isEmpty()) throw new JSONException("bos");
        } catch (JSONException | NullPointerException e) { finish("Duraklar okunamadı. Hattı yeniden yükleyin."); return; }

        everyStop = getSharedPreferences("ayar", 0).getBoolean("hepsi", true);
        running = true; lost = false; lastGood = SystemClock.elapsedRealtime();
        wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:yolculuk");
        wl.acquire(5 * 60 * 60 * 1000L);
        headset();
        startLeg(0);
        say((simulated ? "Deneme yolculuğu başladı. " : "Takip başlatıldı. ") + hats.get(0) + " hattı. İneceğiniz durak " + end(0)
                + "." + (legs.size() > 1 ? " Oradan " + hats.get(1) + " hattına aktarma var." : ""), false);
        if (simulated) { simulate(); return; }
        lm = Gps.start(this, this);
        if (lm == null) { finish("Konum alınamıyor. Konum iznini denetleyin."); return; }
        h.postDelayed(watch, 15000);
    }

    private String end(int k) { List<Stop> l = legs.get(k); return l.get(l.size() - 1).ad; }

    private void startLeg(int k) {
        leg = k; seg = legs.get(k); board = seg.get(0); boardHat = hats.get(k);
        engine = new TripEngine(seg, this, k == 0 ? 200 : 1500);
        if (bus != null) { bus.stop(); bus = null; }
        busTried = false; checks = 0; checkDone = false; checking = false; match.clear(); track.clear();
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

    /** Konum kesilirse sessiz kalmaz, haber verir. */
    private final Runnable watch = new Runnable() {
        @Override public void run() {
            if (!running) return;
            if (!lost && SystemClock.elapsedRealtime() - lastGood > 45000) {
                lost = true;
                say("Dikkat, konum alınamıyor. Durak uyarıları gelmeyebilir. Şoföre haber verin.", true);
            }
            h.postDelayed(this, 10000);
        }
    };

    @Override public void onLocationChanged(Location l) {
        if (engine == null || !running) return;
        float acc = l.hasAccuracy() ? l.getAccuracy() : 999;
        if (acc <= TripEngine.MAX_ACC) {
            lastGood = SystemClock.elapsedRealtime();
            if (lost) { lost = false; say("Konum yeniden alınıyor.", false); }
        }
        double v = l.hasSpeed() ? l.getSpeed() : 0;
        TripEngine e = engine;
        e.onLocation(l.getLatitude(), l.getLongitude(), acc, l.getElapsedRealtimeNanos() / 1000000);
        if (e != engine || e.isDone() || acc > TripEngine.MAX_ACC) return;

        // Durakta beklerken otobüsün gelişini de söyler; otobüs hareket edince susar.
        if (bus == null && !busTried && !WaitService.running && e.nextIndex() <= 1 && e.toBoard() < 250 && v < 3) {
            busTried = true; bus = new BusWatch(hats.get(leg), board.kod, null, null, this::say);
        } else if (bus != null && (v > 5 || e.nextIndex() > 1)) { bus.stop(); bus = null; }

        long now = System.currentTimeMillis();
        track.addLast(new double[]{now, l.getLatitude(), l.getLongitude(), v});
        while (!track.isEmpty() && now - track.peekFirst()[0] > 300000) track.removeFirst();
        if (!checking && !checkDone && v > 5) { checking = true; h.postDelayed(this::check, 40000); }
    }

    private void check() {
        if (!running || engine == null || checkDone) return;
        String hat = hats.get(leg); int k = leg; String kod = seg.get(seg.size() - 1).kod;
        new Thread(() -> {
            List<EgoApi.Bus> r = null;
            try { r = EgoApi.buses(hat, kod); } catch (Exception ignored) { }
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
                if (s.size() >= 2) { checkDone = true; say("Doğru otobüstesiniz: " + hat + ", araç numarası " + b.arac.replace("-", " ") + ".", false); return; }
                break;
            }
        }
        if (++checks >= 10) { checkDone = true; say(hat + " otobüsünde olduğunuzu EGO bilgisinden doğrulayamadım. Emin değilseniz şoföre sorun.", false); }
        else h.postDelayed(this::check, 30000);
    }

    @Override public void onProviderDisabled(String p) { say("Telefonun konum özelliği kapalı. Lütfen açın.", true); }
    @Override public void onProviderEnabled(String p) {}
    @Override public void onStatusChanged(String p, int s, Bundle b) {}

    @Override public void onEvent(TripEngine.Kind k, String text) {
        switch (k) {
            case STOP: if (everyStop) say(text, false); break;
            case REMAIN: case INFO: say(text, false); break;
            case NEXT_IS_EXIT: buzz(400, 1); say(text, true); break;
            case NEAR_EXIT: buzz(400, 2); say(text, false); break;
            case OFF_ROUTE: buzz(200, 2); say(text, false); break;
            case MISSED: buzz(800, 4); say(text, true); say(text, false); h.postDelayed(() -> { if (engine != null && !engine.isDone()) finish(null); }, 600000); break;
            case ARRIVED:
                buzz(800, 4); say(text, true); say(text, false);
                if (leg + 1 < legs.size()) { h.post(() -> { if (running) transfer(); }); break; }
                lastArrival = end(leg) + " durağında otobüsten indim.";
                if (!simulated) Notes.arrived(this, lastArrival);
                h.postDelayed(() -> finish(null), 25000);
                break;
        }
    }

    private void transfer() {
        Stop off = seg.get(seg.size() - 1);
        startLeg(leg + 1);
        double d = off.hasPos() && board.hasPos() ? TripEngine.dist(off.lat, off.lng, board.lat, board.lng) : -1;
        say("Şimdi " + hats.get(leg) + " hattına aktarma. Biniş durağı " + board.ad + (off.kod.equals(board.kod) ? ", aynı durak." : d >= 0 ? ", yaklaşık " + TripEngine.meters(d) + " uzakta." : ".")
                + " İneceğiniz durak " + end(leg) + ".", false);
    }

    private void say(String t, boolean urgent) { if (sp != null) sp.say(t, urgent); }

    private void buzz(int ms, int times) {
        long[] p = new long[times * 2];
        for (int i = 0; i < times; i++) { p[i * 2] = i == 0 ? 0 : 250; p[i * 2 + 1] = ms; }
        Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        if (v != null) v.vibrate(VibrationEffect.createWaveform(p, -1));
    }

    /** Otobüse binmeden uyarıları dinlemek için: duraklar arasında yaklaşık 8 saniyede bir ilerler. */
    private void simulate() {
        long t = 5000, clock = 0;
        for (int k = 0; k < legs.size(); k++) {
            Stop prev = null; int mine = k;
            for (Stop s : legs.get(k)) {
                if (!s.hasPos()) continue;
                for (int j = prev == null ? 8 : 1; j <= 8; j++) {
                    double la = prev == null ? s.lat : prev.lat + (s.lat - prev.lat) * j / 8, ln = prev == null ? s.lng : prev.lng + (s.lng - prev.lng) * j / 8;
                    t += 1000; clock += 15000; long c = clock;
                    h.postDelayed(() -> { if (running && engine != null && leg == mine) engine.onLocation(la, ln, 5, c); }, t);
                }
                prev = s;
            }
            t += 18000;
        }
    }

    private void finish(String text) {
        running = false; board = null;
        h.removeCallbacksAndMessages(null);
        if (lm != null) { lm.removeUpdates(this); lm = null; }
        if (bus != null) { bus.stop(); bus = null; }
        engine = null;
        if (text != null) { if (sp == null) sp = Speaker.acquire(this); say(text, true); h.postDelayed(() -> stopSelf(), 5000); }
        else stopSelf();
    }

    private void cleanup() {
        running = false; board = null;
        h.removeCallbacksAndMessages(null);
        if (lm != null) { lm.removeUpdates(this); lm = null; }
        if (bus != null) { bus.stop(); bus = null; }
        if (ms != null) { ms.setActive(false); ms.release(); ms = null; }
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) { Speaker.release(); sp = null; }
        engine = null; hats.clear(); legs.clear();
    }

    @Override public void onDestroy() { cleanup(); super.onDestroy(); }
}
