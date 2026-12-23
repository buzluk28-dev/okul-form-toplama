package tr.buzluk.seslidurak;

import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.*;

/** Evdeyken ya da duraktayken: otobüs yaklaşınca haber verir. */
public class WaitService extends Service {
    static volatile boolean running;
    private Speaker sp; private BusWatch w; private PowerManager.WakeLock wl;
    private final Handler h = new Handler(Looper.getMainLooper());
    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int f, int id) {
        if (i == null || TripService.STOP.equals(i.getAction())) { stopSelf(); return START_NOT_STICKY; }
        if (TripService.WHERE.equals(i.getAction())) { if (w != null) sp.say(w.last, true); else stopSelf(); return START_NOT_STICKY; }
        String hat = i.getStringExtra("hat"), kod = i.getStringExtra("kod"), ad = i.getStringExtra("ad");
        android.app.Notification n = Notes.build(this, hat + " bekleniyor", new String[]{"Ne kadar kaldı", "Beklemeyi durdur"},
                new Intent[]{new Intent(this, WaitService.class).setAction(TripService.WHERE), new Intent(this, WaitService.class).setAction(TripService.STOP)});
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(3, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC); else startForeground(3, n);
        } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
        if (w != null) w.stop();
        if (sp == null) sp = Speaker.acquire(this);
        if (wl == null) { wl = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "seslidurak:bekleme"); wl.acquire(2 * 60 * 60 * 1000L); }
        running = true;
        sp.say(ad + " durağında " + hat + " bekleniyor. Yaklaşınca haber vereceğim.", false);
        w = new BusWatch(hat, kod, sp::say);
        h.removeCallbacksAndMessages(null);
        h.postDelayed(() -> { sp.say("İki saat doldu, otobüs bekleme durduruldu.", false); h.postDelayed(() -> stopSelf(), 5000); }, 2 * 60 * 60 * 1000L - 10000);
        return START_NOT_STICKY;
    }
    @Override public void onDestroy() {
        running = false; h.removeCallbacksAndMessages(null);
        if (w != null) w.stop();
        if (wl != null && wl.isHeld()) wl.release();
        if (sp != null) Speaker.release();
        super.onDestroy();
    }
}
