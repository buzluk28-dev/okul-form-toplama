package tr.buzluk.seslidurak;

import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.hardware.*;
import android.location.*;
import android.os.*;

/** Biniş durağına kalan uzaklığı ve yönü söyler. Yön kuş uçuşudur, yolu ve trafiği bilmez. */
public class WalkService extends Service implements LocationListener, SensorEventListener {
    static volatile boolean running;
    private Speaker sp; private LocationManager lm; private SensorManager sm;
    private double lat, lng, heading = Double.NaN, decl, saidDist = -1; private int saidClock = -1;
    private long saidAt, started; private String ad = "", last = "Konum bekleniyor."; private boolean near;
    private final Handler h = new Handler(Looper.getMainLooper());
    private PowerManager.WakeLock wl;
    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int f, int id) {
        if (i == null || TripService.STOP.equals(i.getAction())) { stopSelf(); return START_NOT_STICKY; }
        if (TripService.WHERE.equals(i.getAction())) { if (sp != null) sp.say(last, true); else stopSelf(); return START_NOT_STICKY; }
        android.app.Notification n = Notes.build(this, "Durağa yönlendiriliyor", new String[]{"Tekrar söyle", "Yönlendirmeyi durdur"},
                new Intent[]{new Intent(this, WalkService.class).setAction(TripService.WHERE), new Intent(this, WalkService.class).setAction(TripService.STOP)});
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(2, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION); else startForeground(2, n);
        } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
        lat = i.getDoubleExtra("lat", 0); lng = i.getDoubleExtra("lng", 0); ad = i.getStringExtra("ad");
        saidDist = -1; near = false; saidAt = 0;
        if (sp == null) {
            sp = Speaker.acquire(this);
            sm = (SensorManager) getSystemService(SENSOR_SERVICE);
            Sensor s = sm.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR);
            if (s != null) sm.registerListener(this, s, SensorManager.SENSOR_DELAY_UI);
            lm = Gps.start(this, this);
            wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:yurume"); wl.acquire(60 * 60 * 1000L);
        }
        running = true;
        sp.say(ad + " durağına yönlendirme başladı. Telefonun ucunu gittiğiniz yöne tutun. Yön kuş uçuşudur; yolu, karşıya geçişi ve trafiği bilmez.", false);
        if (lm == null) { sp.say("Konum alınamıyor.", false); h.postDelayed(() -> stopSelf(), 5000); }
        return START_NOT_STICKY;
    }

    @Override public void onLocationChanged(Location l) {
        if (!running || near || !l.hasAccuracy() || l.getAccuracy() > 50) return;
        decl = new GeomagneticField((float) l.getLatitude(), (float) l.getLongitude(), 900, System.currentTimeMillis()).getDeclination();
        double d = TripEngine.dist(l.getLatitude(), l.getLongitude(), lat, lng), b = TripEngine.bearing(l.getLatitude(), l.getLongitude(), lat, lng);
        double head = l.hasBearing() && l.hasSpeed() && l.getSpeed() > 1.2 ? l.getBearing() : Double.isNaN(heading) ? Double.NaN : heading + decl;
        long now = SystemClock.elapsedRealtime();
        if (d <= Math.max(12, Math.min(20, l.getAccuracy()))) {
            near = true; last = ad + " durağı birkaç metre yakınınızda. Tam yerini bastonla ya da sorarak bulun.";
            sp.say(last, true); h.postDelayed(() -> stopSelf(), 12000); return;
        }
        int c = Double.isNaN(head) ? 0 : TripEngine.clock(b, head);
        int m = d < 100 ? (int) (Math.round(d / 5) * 5) : (int) (Math.round(d / 10) * 10);
        String t = (d >= 1000 ? TripEngine.meters(d) : m + " metre") + (c > 0 ? ", saat " + c + " yönünde." : ".");
        last = t;
        boolean moved = saidDist < 0 || Math.abs(d - saidDist) >= (d > 200 ? 40 : 12), turned = c != saidClock;
        if (saidAt == 0 || now - saidAt > 30000 || (now - saidAt > 9000 && (moved || turned))) {
            sp.say(t, false); saidAt = now; saidDist = d; saidClock = c;
        }
    }
    @Override public void onSensorChanged(SensorEvent e) {
        float[] r = new float[9], q = new float[9], o = new float[3];
        SensorManager.getRotationMatrixFromVector(r, e.values);
        SensorManager.getOrientation(r, o);
        if (Math.abs(o[1]) > Math.PI / 4) {   // telefon dik tutuluyor
            SensorManager.remapCoordinateSystem(r, SensorManager.AXIS_X, SensorManager.AXIS_Z, q);
            SensorManager.getOrientation(q, o);
        }
        heading = (Math.toDegrees(o[0]) + 360) % 360;
    }
    @Override public void onAccuracyChanged(Sensor s, int a) {}
    @Override public void onProviderDisabled(String p) { sp.say("Telefonun konum özelliği kapalı. Lütfen açın.", true); }
    @Override public void onProviderEnabled(String p) {}
    @Override public void onStatusChanged(String p, int s, Bundle b) {}
    @Override public void onDestroy() {
        running = false; h.removeCallbacksAndMessages(null);
        if (lm != null) lm.removeUpdates(this);
        if (sm != null) sm.unregisterListener(this);
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) Speaker.release();
        super.onDestroy();
    }
}
