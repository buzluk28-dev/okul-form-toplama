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
    static Intent mapsWalk(double lat, double lng) { return new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("google.navigation:q=" + lat + "," + lng + "&mode=w")).setPackage(MAPS); }
    static boolean hasMaps(Context c) { return mapsWalk(0, 0).resolveActivity(c.getPackageManager()) != null; }

    /** Yolculuğun ortasındaki yürüyüş: Android arka plandan ekran açtırmadığı için bildirimle açılır. */
    static void walk(Context c, String to, double lat, double lng) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("yuru", "Yürüyüş tarifi", NotificationManager.IMPORTANCE_HIGH));
        PendingIntent p = PendingIntent.getActivity(c, 51, mapsWalk(lat, lng), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        nm.notify(8, new Notification.Builder(c, "yuru").setSmallIcon(R.drawable.ic_note).setContentTitle("Yürüyüşü Google Haritalar'da başlat").setContentText(to).setAutoCancel(true).setContentIntent(p).build());
    }

    /** İndikten sonra yakına haber vermek için: dokununca mesaj hazır açılır, göndermek kullanıcıya kalır. */
    static void arrived(Context c, String message) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("indim", "İndim mesajı", NotificationManager.IMPORTANCE_DEFAULT));
        PendingIntent p = PendingIntent.getActivity(c, 50, new Intent(c, MainActivity.class).setAction("indim").putExtra("mesaj", message),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        nm.notify(9, new Notification.Builder(c, "indim").setSmallIcon(R.drawable.ic_note).setContentTitle("Yakınınıza haber verin")
                .setContentText(message).setAutoCancel(true).setContentIntent(p).build());
    }
}
