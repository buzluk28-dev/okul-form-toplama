package tr.buzluk.seslidurak;

import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.location.*;
import android.os.*;
import java.util.*;

/** Kullanıcının yürüdüğü yolu kaydeder. Kayıt yalnızca telefonda durur. */
public class RecordService extends Service implements LocationListener {
    static volatile boolean running, pending;   // pending: kayıt var ama henüz adlandırılmadı
    static final List<double[]> raw = Collections.synchronizedList(new ArrayList<>());
    private Speaker sp; private LocationManager lm; private PowerManager.WakeLock wl; private double done; private int said; private double[] last; private GpsState gps;
    private final Handler h = new Handler(Looper.getMainLooper());
    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int f, int id) {
        if (i == null || running) return START_NOT_STICKY;
        android.app.Notification n = Notes.build(this, "Yürüyüş yolu kaydediliyor. Bitirmek için uygulamayı açın.", new String[0], new Intent[0]);
        try { if (Build.VERSION.SDK_INT >= 29) startForeground(4, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION); else startForeground(4, n); } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
        raw.clear(); running = pending = true; sp = Speaker.acquire(this); lm = Gps.start(this, this);
        wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:kayit"); wl.acquire(90 * 60 * 1000L);
        if (lm == null) { pending = false; sp.say("Konum alınamıyor. Konum iznini denetleyin.", false); h.postDelayed(() -> stopSelf(), 6000); return START_NOT_STICKY; }
        gps = new GpsState(25, (on, t) -> sp.say(on ? t : t + (last == null ? "" : " Durup bekleyin."), !on));
        sp.say("Konum bekleniyor. Hazır olunca söyleyeceğim, o zaman yürümeye başlayın.", false);
        h.postDelayed(() -> { sp.say("Kayıt bir buçuk saati geçti, durduruldu. Uygulamayı açıp Yol kaydını bitir düğmesine basın.", false); h.postDelayed(() -> stopSelf(), 6000); }, 89 * 60 * 1000L);
        return START_NOT_STICKY;
    }
    @Override public void onLocationChanged(Location l) {
        if (!running) return;
        gps.at(l); double acc = l.hasAccuracy() ? l.getAccuracy() : 99; if (acc > 25) return;
        double[] p = {l.getLatitude(), l.getLongitude(), acc}; raw.add(p);
        if (last == null) { last = p; sp.say("Yol kaydı başladı. Normal yürüyün, dönüşlerde köşeyi kesmeyin.", false); return; }
        double d = TripEngine.dist(last[0], last[1], p[0], p[1]); if (d < 8) return;
        done += d; last = p; if (done >= (said + 1) * 100) { said = (int) (done / 100); sp.say(said * 100 + " metre kaydedildi.", false); }
    }
    @Override public void onProviderDisabled(String p) { if (sp != null) sp.say("Telefonun konum özelliği kapalı. Lütfen açın.", true); }
    @Override public void onProviderEnabled(String p) { if (sp != null) sp.say("Telefonun konum özelliği açıldı.", false); }
    @Override public void onStatusChanged(String p, int s, Bundle b) {}
    @Override public void onDestroy() {
        running = false; if (gps != null) gps.stop(); h.removeCallbacksAndMessages(null); if (lm != null) lm.removeUpdates(this); if (wl != null && wl.isHeld()) wl.release(); if (sp != null) Speaker.release(); super.onDestroy();
    }
}
