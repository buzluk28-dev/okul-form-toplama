package tr.buzluk.seslidurak;

import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.location.*;
import android.os.*;

/** Hedefe kalan uzaklığı ve yönü söyler. Yön kuş uçuşudur, yolu ve trafiği bilmez. */
public class WalkService extends Service implements LocationListener {
    static volatile boolean running;
    private static final long LIMIT = 60 * 60 * 1000L;
    private Speaker sp; private LocationManager lm; private Compass compass; private GpsState gps;
    private double lat, lng, saidDist = -1; private int saidClock = -1;
    private long saidAt; private String ad = "", last = "Konum bekleniyor."; private boolean near;
    private final Handler h = new Handler(Looper.getMainLooper());
    private PowerManager.WakeLock wl;
    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int f, int id) {
        if (i == null || TripService.STOP.equals(i.getAction())) { stopSelf(); return START_NOT_STICKY; }
        if (TripService.WHERE.equals(i.getAction())) { if (sp != null) sp.say(last, true); else stopSelf(); return START_NOT_STICKY; }
        android.app.Notification n = Notes.build(this, "Yön ve uzaklık söyleniyor", new String[]{"Tekrar söyle", "Yönlendirmeyi durdur"},
                new Intent[]{new Intent(this, WalkService.class).setAction(TripService.WHERE), new Intent(this, WalkService.class).setAction(TripService.STOP)});
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(2, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION); else startForeground(2, n);
        } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
        h.removeCallbacksAndMessages(null);      // önceki hedefin kapanışı yeni yönlendirmeyi bitirmesin
        lat = i.getDoubleExtra("lat", 0); lng = i.getDoubleExtra("lng", 0); ad = i.getStringExtra("ad");
        saidDist = -1; saidClock = -1; near = false; saidAt = 0; last = "Konum bekleniyor.";
        if (sp == null) {
            sp = Speaker.acquire(this); compass = new Compass(this); lm = Gps.start(this, this);
            wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:yurume"); wl.setReferenceCounted(false);
            if (lm != null) gps = new GpsState(50, (on, t) -> { if (!near) sp.say(t, !on); });
        }
        wl.acquire(LIMIT + 60000);
        running = true;
        sp.say(ad + " için yönlendirme başladı. Yön kuş uçuşudur; yolu, karşıya geçişi ve trafiği bilmez.", false);
        if (lm == null) { sp.say("Konum alınamıyor. Konum iznini denetleyin.", false); h.postDelayed(() -> stopSelf(), 6000); }
        else h.postDelayed(() -> { sp.say("Bir saat doldu, yönlendirme durduruldu.", false); h.postDelayed(() -> stopSelf(), 5000); }, LIMIT);
        return START_NOT_STICKY;
    }

    @Override public void onLocationChanged(Location l) {
        if (!running) return;
        gps.at(l); if (near || !l.hasAccuracy() || l.getAccuracy() > 50) return;
        double d = TripEngine.dist(l.getLatitude(), l.getLongitude(), lat, lng), b = TripEngine.bearing(l.getLatitude(), l.getLongitude(), lat, lng), head = compass.get(l);
        long now = SystemClock.elapsedRealtime();
        if (d <= Math.max(12, Math.min(20, l.getAccuracy()))) {
            near = true; last = ad + " birkaç metre yakınınızda. Tam yerini bastonla ya da sorarak bulun.";
            sp.say(last, true); h.removeCallbacksAndMessages(null); h.postDelayed(() -> stopSelf(), 12000); return;
        }
        int c = Double.isNaN(head) ? 0 : TripEngine.clock(b, head);
        last = WalkGuide.m(d) + (c > 0 ? ", saat " + c + " yönünde." : ".");
        boolean moved = saidDist < 0 || Math.abs(d - saidDist) >= (d > 200 ? 40 : 12), turned = c != saidClock;
        if (saidAt == 0 || now - saidAt > 30000 || (now - saidAt > 9000 && (moved || turned))) { sp.say(last, false); saidAt = now; saidDist = d; saidClock = c; }
    }
    @Override public void onProviderDisabled(String p) { if (sp != null) sp.say("Telefonun konum özelliği kapalı. Lütfen açın.", true); }
    @Override public void onProviderEnabled(String p) { if (sp != null) sp.say("Telefonun konum özelliği açıldı.", false); }
    @Override public void onStatusChanged(String p, int s, Bundle b) {}
    @Override public void onDestroy() {
        running = false; h.removeCallbacksAndMessages(null);
        if (gps != null) gps.stop();
        if (lm != null) lm.removeUpdates(this);
        if (compass != null) compass.stop();
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) Speaker.release();
        super.onDestroy();
    }
}
