package tr.buzluk.seslidurak;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.pm.PackageManager;
import android.location.*;
import android.media.*;
import android.os.*;

/** Uygulama her öne geldiğinde açılış sesini çalar ve GPS'in durumunu söyler. Hangi ekranla açıldığı fark etmez. */
final class Front {
    private Front() {}
    private static int shown; private static long left = -1;
    private static MediaPlayer chime; private static LocationManager lm; private static GpsState gps; private static Speaker sp;
    private static final LocationListener FIX = new LocationListener() {
        @Override public void onLocationChanged(Location l) { if (busy()) stopGps(); else if (gps != null) gps.at(l); }
        @Override public void onProviderDisabled(String p) { if (sp != null && !busy()) sp.say("Telefonun konum özelliği kapalı. Lütfen açın.", false); }
        @Override public void onProviderEnabled(String p) { if (sp != null && !busy()) sp.say("Telefonun konum özelliği açıldı.", false); }
        @Override public void onStatusChanged(String p, int s, Bundle b) {}
    };
    /** Bir takip çalışıyorsa GPS'i o bildirir. */
    static boolean busy() { return TripService.running || WalkService.running || RecordService.running; }

    static void enter(Activity a) {
        // İzin penceresi gibi bir anlık kesintide ses çalmaz.
        if (shown++ == 0 && (left < 0 || SystemClock.elapsedRealtime() - left > 1500)) { chime(a); startGps(a); }
        else if (shown == 1) startGps(a);
    }
    static void leave() { if (shown > 0 && --shown == 0) { left = SystemClock.elapsedRealtime(); stopGps(); } }

    private static void chime(Context c) {
        if (!c.getSharedPreferences("ayar", 0).getBoolean("acilis", true)) return;
        try {
            if (chime != null) chime.release();
            chime = MediaPlayer.create(c.getApplicationContext(), R.raw.acilis, new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build(), c.getSystemService(AudioManager.class).generateAudioSessionId());
            if (chime == null) return;
            chime.setOnCompletionListener(m -> { m.release(); if (chime == m) chime = null; }); chime.start(); android.util.Log.i("SesliDurak", "Açılış sesi çaldı");
        } catch (RuntimeException ignored) { chime = null; }
    }

    /** İzin verildikten sonra da çağrılır. */
    static void startGps(Context c) {
        if (busy() || gps != null || shown == 0 || c.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) return;
        Context app = c.getApplicationContext(); LocationManager m = (LocationManager) app.getSystemService(Context.LOCATION_SERVICE); sp = Speaker.acquire(app);
        if (Build.VERSION.SDK_INT >= 28 && !m.isLocationEnabled()) sp.say("Telefonun konum özelliği kapalı. Lütfen açın.", false);
        gps = new GpsState(TripEngine.MAX_ACC, (on, t) -> { if (busy()) stopGps(); else if (sp != null) sp.say(t, false); }); lm = Gps.start(app, FIX);
    }
    static void stopGps() {
        if (lm != null) { lm.removeUpdates(FIX); lm = null; } if (gps != null) { gps.stop(); gps = null; }
        if (sp != null) { sp = null; Speaker.release(); }
    }
}
