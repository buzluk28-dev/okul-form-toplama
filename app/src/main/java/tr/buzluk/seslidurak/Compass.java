package tr.buzluk.seslidurak;

import android.content.Context;
import android.hardware.*;
import android.location.*;

/** Telefonun baktığı gerçek yön. Hızlı yürürken gidiş yönü daha güvenilirdir. */
final class Compass implements SensorEventListener {
    private final SensorManager sm; private double heading = Double.NaN;
    Compass(Context c) { sm = (SensorManager) c.getSystemService(Context.SENSOR_SERVICE); Sensor s = sm.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR); if (s != null) sm.registerListener(this, s, SensorManager.SENSOR_DELAY_UI); }
    void stop() { sm.unregisterListener(this); }
    double get(Location l) {
        if (l.hasBearing() && l.hasSpeed() && l.getSpeed() > 0.9) return l.getBearing();
        return Double.isNaN(heading) ? heading : heading + new GeomagneticField((float) l.getLatitude(), (float) l.getLongitude(), 900, System.currentTimeMillis()).getDeclination();
    }
    @Override public void onSensorChanged(SensorEvent e) {
        float[] r = new float[9], q = new float[9], o = new float[3];
        SensorManager.getRotationMatrixFromVector(r, e.values); SensorManager.getOrientation(r, o);
        if (Math.abs(o[1]) > Math.PI / 4) { SensorManager.remapCoordinateSystem(r, SensorManager.AXIS_X, SensorManager.AXIS_Z, q); SensorManager.getOrientation(q, o); }
        heading = (Math.toDegrees(o[0]) + 360) % 360;
    }
    @Override public void onAccuracyChanged(Sensor s, int a) {}
}
