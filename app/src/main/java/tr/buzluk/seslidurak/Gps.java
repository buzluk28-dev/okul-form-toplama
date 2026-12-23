package tr.buzluk.seslidurak;

import android.content.Context;
import android.location.*;
import android.os.*;

/** Saniyede bir, yüksek doğruluklu konum. */
final class Gps {
    static LocationManager start(Context c, LocationListener l) {
        LocationManager lm = (LocationManager) c.getSystemService(Context.LOCATION_SERVICE);
        String prov = Build.VERSION.SDK_INT >= 31 && lm.hasProvider(LocationManager.FUSED_PROVIDER)
                ? LocationManager.FUSED_PROVIDER : LocationManager.GPS_PROVIDER;
        try {
            if (Build.VERSION.SDK_INT >= 31)
                lm.requestLocationUpdates(prov, new LocationRequest.Builder(1000).setQuality(LocationRequest.QUALITY_HIGH_ACCURACY).build(), c.getMainExecutor(), l);
            else lm.requestLocationUpdates(prov, 1000, 0, l, Looper.getMainLooper());
            return lm;
        } catch (SecurityException | IllegalArgumentException e) { return null; }
    }
}
