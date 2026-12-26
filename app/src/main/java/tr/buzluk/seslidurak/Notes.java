package tr.buzluk.seslidurak;

import android.app.*;
import android.content.*;

final class Notes {
    static Notification build(Context c, String text, String[] labels, Intent[] services) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("yolculuk", "Yolculuk takibi", NotificationManager.IMPORTANCE_LOW));
        int f = PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT;
        boolean trip = services.length > 0 && services[0].getComponent().getClassName().endsWith("TripService");
        Notification.Builder b = new Notification.Builder(c, "yolculuk").setSmallIcon(R.drawable.ic_note)
                .setContentTitle("EGO Sesli Durak").setContentText(text).setOngoing(true).setOnlyAlertOnce(true)
                .setContentIntent(PendingIntent.getActivity(c, trip ? 1 : 0, new Intent(c, trip ? TripActivity.class : MainActivity.class), f));
        for (int i = 0; i < labels.length; i++)
            b.addAction(new Notification.Action.Builder(null, labels[i], PendingIntent.getService(c, 10 + i, services[i], f)).build());
        return b.build();
    }

    static final String MAPS = "com.google.android.apps.maps";
    private static String route(double lat, double lng, int kind) { return "https://www.google.com/maps/dir/?api=1&destination=" + lat + "," + lng + "&travelmode=" + (kind == 0 ? "driving" : kind == 1 ? "transit" : "walking"); }
    /** Yönlendirmeyi kendiliğinden başlatan bağlantı kullanılmaz: denemede Haritalar bazen yarım kalan eski yolculuğu sürdürdü. */
    static Intent mapsWalk(double lat, double lng) { return new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(route(lat, lng, 2))).setPackage(MAPS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK); }
    /** kind: 0 araba, 1 toplu taşıma, 2 yürüyüş. Haritalar önce küçük pencereden öne alınır, sonra yeni hedefin yol ekranı temiz açılır. */
    static boolean openMaps(Context c, double lat, double lng, int kind) {
        Intent to = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(route(lat, lng, kind))).setPackage(MAPS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK), front = c.getPackageManager().getLaunchIntentForPackage(MAPS);
        try { if (front != null) c.startActivities(new Intent[]{front.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), to}); else c.startActivity(to); return true; } catch (ActivityNotFoundException e) { /* tarayıcı denenir */ }
        try { c.startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(route(lat, lng, kind))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; } catch (ActivityNotFoundException e) { return false; }
    }
    static boolean hasMaps(Context c) { return mapsWalk(0, 0).resolveActivity(c.getPackageManager()) != null; }

    /** Yolculuğun ortasındaki yürüyüş: Android arka plandan ekran açtırmadığı için bildirimle açılır. */
    static void walk(Context c, String to, double lat, double lng) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("yuru2", "Yürüyüş tarifi", NotificationManager.IMPORTANCE_LOW));
        PendingIntent p = PendingIntent.getActivity(c, 51, mapsWalk(lat, lng), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        nm.notify(8, new Notification.Builder(c, "yuru2").setSmallIcon(R.drawable.ic_note).setContentTitle("Yürüyüşü Google Haritalar'da başlat").setContentText(to).setAutoCancel(true).setContentIntent(p).build());
    }

    /** İndikten sonra yakına haber vermek için: dokununca mesaj hazır açılır, göndermek kullanıcıya kalır. */
    static void arrived(Context c, String message) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("indim2", "İndim mesajı", NotificationManager.IMPORTANCE_LOW));
        PendingIntent p = PendingIntent.getActivity(c, 50, new Intent(c, MainActivity.class).setAction("indim").putExtra("mesaj", message),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        nm.notify(9, new Notification.Builder(c, "indim2").setSmallIcon(R.drawable.ic_note).setContentTitle("Yakınınıza haber verin")
                .setContentText(message).setAutoCancel(true).setContentIntent(p).build());
    }
}
