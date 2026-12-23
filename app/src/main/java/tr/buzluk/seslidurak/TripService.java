package tr.buzluk.seslidurak;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.location.*;
import android.os.*;
import java.util.*;

/** Ekran kapalıyken de konumu izler ve durakları seslendirir. */
public class TripService extends Service implements LocationListener, TripEngine.Listener {
    static final String STOP = "durdur", WHERE = "neredeyim";
    static volatile boolean running;
    static volatile String lastText = "";

    private final Handler h = new Handler(Looper.getMainLooper());
    private Speaker sp;
    private TripEngine engine;
    private LocationManager lm;
    private PowerManager.WakeLock wl;
    private boolean everyStop, lost, simulated;
    private long lastGood;

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        if (i == null) { stopSelf(); return START_NOT_STICKY; }
        if (STOP.equals(i.getAction())) { finish(running ? "Takip durduruldu." : null); return START_NOT_STICKY; }
        if (WHERE.equals(i.getAction())) {
            if (engine != null && sp != null) sp.say(engine.status(), true); else stopSelf();
            return START_NOT_STICKY;
        }
        begin(i);
        return START_NOT_STICKY;
    }

    private void begin(Intent i) {
        cleanup();
        String hat = i.getStringExtra("hat");
        int from = i.getIntExtra("bin", 0), to = i.getIntExtra("in", 0);
        simulated = i.getBooleanExtra("deneme", false);
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("yolculuk", "Yolculuk takibi", NotificationManager.IMPORTANCE_LOW));
        Notification n = note(hat + " hattı takip ediliyor");
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION);
            else startForeground(1, n);
        } catch (RuntimeException e) { stopSelf(); return; }

        sp = new Speaker(this);
        List<Stop> all = EgoApi.cached(this, hat);
        if (all == null || from < 0 || to >= all.size() || from >= to) { finish("Duraklar okunamadı. Hattı yeniden yükleyin."); return; }
        List<Stop> seg = new ArrayList<>(all.subList(from, to + 1));
        everyStop = getSharedPreferences("ayar", 0).getBoolean("hepsi", true);
        engine = new TripEngine(seg, this);
        running = true; lost = false;
        lastGood = SystemClock.elapsedRealtime();
        wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:yolculuk");
        wl.acquire(5 * 60 * 60 * 1000L);
        speak((simulated ? "Deneme yolculuğu başladı. " : "Takip başlatıldı. ") + hat + " hattı. İneceğiniz durak "
                + seg.get(seg.size() - 1).ad + ".", false);

        if (simulated) { simulate(seg); return; }
        lm = (LocationManager) getSystemService(LOCATION_SERVICE);
        String prov = Build.VERSION.SDK_INT >= 31 && lm.hasProvider(LocationManager.FUSED_PROVIDER)
                ? LocationManager.FUSED_PROVIDER : LocationManager.GPS_PROVIDER;
        try {
            if (Build.VERSION.SDK_INT >= 31)
                lm.requestLocationUpdates(prov, new LocationRequest.Builder(1000).setQuality(LocationRequest.QUALITY_HIGH_ACCURACY).build(), getMainExecutor(), this);
            else lm.requestLocationUpdates(prov, 1000, 0, this, Looper.getMainLooper());
        } catch (SecurityException e) { finish("Konum izni verilmemiş."); return; }
        h.postDelayed(watch, 15000);
    }

    /** Konum kesilirse sessiz kalmaz, haber verir. */
    private final Runnable watch = new Runnable() {
        @Override public void run() {
            if (!running) return;
            if (!lost && SystemClock.elapsedRealtime() - lastGood > 45000) {
                lost = true;
                speak("Dikkat, konum alınamıyor. Durak uyarıları gelmeyebilir. Şoföre haber verin.", true);
            }
            h.postDelayed(this, 10000);
        }
    };

    @Override public void onLocationChanged(Location l) {
        if (engine == null || !running) return;
        float acc = l.hasAccuracy() ? l.getAccuracy() : 999;
        if (acc <= TripEngine.MAX_ACC) {
            lastGood = SystemClock.elapsedRealtime();
            if (lost) { lost = false; speak("Konum yeniden alınıyor.", false); }
        }
        engine.onLocation(l.getLatitude(), l.getLongitude(), acc, l.getElapsedRealtimeNanos() / 1000000);
    }
    @Override public void onProviderDisabled(String p) { speak("Telefonun konum özelliği kapalı. Lütfen açın.", true); }
    @Override public void onProviderEnabled(String p) {}
    @Override public void onStatusChanged(String p, int s, Bundle b) {}

    @Override public void onEvent(TripEngine.Kind k, String text) {
        switch (k) {
            case STOP: if (everyStop) speak(text, false); break;
            case REMAIN: speak(text, false); break;
            case INFO: speak(text, false); break;
            case NEXT_IS_EXIT: buzz(400, 1); speak(text, true); break;
            case NEAR_EXIT: buzz(400, 2); speak(text, false); break;
            case OFF_ROUTE: buzz(200, 2); speak(text, false); break;
            case ARRIVED: case MISSED:
                buzz(800, 4); speak(text, true); speak(text, false);
                h.postDelayed(() -> finish(null), k == TripEngine.Kind.ARRIVED ? 25000 : 600000);
                break;
        }
    }

    private void speak(String t, boolean urgent) { lastText = t; android.util.Log.i("SesliDurak", t); if (sp != null) sp.say(t, urgent); }

    private void buzz(int ms, int times) {
        long[] p = new long[times * 2];
        for (int i = 0; i < times; i++) { p[i * 2] = i == 0 ? 0 : 250; p[i * 2 + 1] = ms; }
        Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        if (v != null) v.vibrate(VibrationEffect.createWaveform(p, -1));
    }

    /** Otobüse binmeden uyarıları dinlemek için: duraklar arasında yaklaşık 8 saniyede bir ilerler. */
    private void simulate(List<Stop> seg) {
        List<double[]> pts = new ArrayList<>();
        Stop prev = null;
        for (Stop s : seg) {
            if (!s.hasPos()) continue;
            if (prev != null) for (int k = 1; k < 8; k++)
                pts.add(new double[]{prev.lat + (s.lat - prev.lat) * k / 8, prev.lng + (s.lng - prev.lng) * k / 8});
            pts.add(new double[]{s.lat, s.lng});
            prev = s;
        }
        TripEngine mine = engine;
        for (int i = 0; i < pts.size(); i++) {
            double[] q = pts.get(i); long t = i * 1000L;
            h.postDelayed(() -> { if (engine == mine && running) mine.onLocation(q[0], q[1], 5, t); }, 5000 + t);
        }
    }

    private Notification note(String text) {
        int f = PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT;
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), f);
        PendingIntent where = PendingIntent.getService(this, 1, new Intent(this, TripService.class).setAction(WHERE), f);
        PendingIntent stop = PendingIntent.getService(this, 2, new Intent(this, TripService.class).setAction(STOP), f);
        return new Notification.Builder(this, "yolculuk").setSmallIcon(R.drawable.ic_note)
                .setContentTitle("EGO Sesli Durak").setContentText(text).setContentIntent(open).setOngoing(true)
                .addAction(new Notification.Action.Builder(null, "Neredeyim", where).build())
                .addAction(new Notification.Action.Builder(null, "Takibi durdur", stop).build()).build();
    }

    private void finish(String text) {
        running = false;
        h.removeCallbacksAndMessages(null);
        if (lm != null) { lm.removeUpdates(this); lm = null; }
        engine = null;
        if (text != null) { if (sp == null) sp = new Speaker(this); speak(text, true); h.postDelayed(() -> stopSelf(), 5000); }
        else stopSelf();
    }

    private void cleanup() {
        running = false;
        h.removeCallbacksAndMessages(null);
        if (lm != null) { lm.removeUpdates(this); lm = null; }
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) { sp.close(); sp = null; }
        engine = null;
    }

    @Override public void onDestroy() { cleanup(); super.onDestroy(); }
}
