package tr.buzluk.seslidurak;

import android.app.*;
import android.content.*;

final class Notes {
    static Notification build(Context c, String text, String[] labels, Intent[] services) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("yolculuk", "Yolculuk takibi", NotificationManager.IMPORTANCE_LOW));
        int f = PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT;
        Notification.Builder b = new Notification.Builder(c, "yolculuk").setSmallIcon(R.drawable.ic_note)
                .setContentTitle("EGO Sesli Durak").setContentText(text).setOngoing(true).setOnlyAlertOnce(true)
                .setContentIntent(PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class), f));
        for (int i = 0; i < labels.length; i++)
            b.addAction(new Notification.Action.Builder(null, labels[i], PendingIntent.getService(c, 10 + i, services[i], f)).build());
        return b.build();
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
