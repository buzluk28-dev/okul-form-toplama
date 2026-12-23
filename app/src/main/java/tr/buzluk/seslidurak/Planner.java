package tr.buzluk.seslidurak;

import android.content.Context;
import android.location.*;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Adres arama ve yol tarifi. Yol tarifi: Transitous (transitous.org), harita: OpenStreetMap katkıcıları. */
final class Planner {
    static final class Place { String ad, adres = ""; double lat, lng; }
    static final class Route {
        List<Leg> legs = new ArrayList<>(); long start, end; int transfers; JSONArray raw;
        double walk() { double d = 0; for (Leg l : legs) if (l.type == Leg.WALK) d += l.metre; return d; }
        String summary() {
            StringBuilder b = new StringBuilder(); boolean any = false;
            for (Leg l : legs) if (l.type != Leg.WALK) { b.append(any ? ", sonra " : "").append(l.line()); any = true; }
            if (!any) return "Yürüyerek " + Math.round((end - start) / 60000.0) + " dakika, " + WalkGuide.m(walk());
            return b + ". Toplam " + Math.round((end - start) / 60000.0) + " dakika. Çıkış " + Leg.clock(start) + ", varış " + Leg.clock(end) + ". "
                    + (transfers == 0 ? "Aktarmasız" : transfers + " aktarma") + ", " + WalkGuide.m(walk()) + " yürüme";
        }
        String detail() { StringBuilder b = new StringBuilder(); int n = 1; for (Leg l : legs) if (!l.trivial()) b.append(n++).append(". ").append(l.describe()).append("\n\n"); return b.toString().trim(); }
        double cost() { return (end - System.currentTimeMillis()) / 60000.0 + (end - start) / 120000.0 + transfers * 10 + walk() / 100; }
    }

    private static String get(String u) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(u).openConnection(); h.setConnectTimeout(15000); h.setReadTimeout(30000);
        h.setRequestProperty("User-Agent", "EgoSesliDurak/1.3 (https://github.com/buzluk28-dev/okul-form-toplama)");
        try {
            if (h.getResponseCode() != 200) throw new IOException("Sunucu yanıtı " + h.getResponseCode());
            ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[16384]; int n;
            try (InputStream in = h.getInputStream()) { while ((n = in.read(b)) > 0) o.write(b, 0, n); }
            return new String(o.toByteArray(), StandardCharsets.UTF_8);
        } finally { h.disconnect(); }
    }
    private static String e(String s) throws IOException { return URLEncoder.encode(s, "UTF-8"); }

    /** Telefonun adres servisi, OpenStreetMap ve EGO durakları birlikte aranır. */
    static List<Place> search(Context c, String q) throws IOException {
        List<Place> r = new ArrayList<>(); IOException err = null; int ok = 0;
        if (Geocoder.isPresent()) try {
            Geocoder g = new Geocoder(c, new Locale("tr", "TR"));
            List<Address> a = g.getFromLocationName(Names.fold(q).contains("ankara") ? q : q + ", Ankara", 5, 38.6, 31.4, 40.9, 34.1);
            if (a != null) for (Address x : a) {
                // Bulunamayınca şehir merkezini döndürebilir; sokağı ya da adı olmayan sonuç alınmaz.
                if (x.getThoroughfare() == null && (x.getFeatureName() == null || Names.fold(x.getFeatureName()).equals("ankara"))) continue;
                Place p = new Place(); String line = x.getMaxAddressLineIndex() >= 0 ? x.getAddressLine(0) : "", n = x.getFeatureName();
                p.ad = n == null || n.matches("[0-9/ -]*[A-Za-z]?") ? line : n; 
                // Aranan ad adresin içinde geçiyorsa başa o yazılır ("Mebusevleri" yerine "Anıtkabir").
                String key = Names.fold(q.trim().split("\\s+")[0]);
                if (!Names.fold(p.ad).contains(key)) for (String part : line.split(",")) if (Names.fold(part).contains(key)) { p.ad = part.trim(); break; }
                if (p.ad.equals(line)) {   // uzun adresin yalnızca başı ad olarak okunur
                    StringBuilder b = new StringBuilder(); int k = 0;
                    for (String part : line.split(",")) if (!part.trim().isEmpty() && k++ < 2) b.append(k > 1 ? ", " : "").append(part.trim());
                    if (b.length() > 0) p.ad = b.toString();
                }
                p.adres = p.ad.equals(line) ? "" : line; p.lat = x.getLatitude(); p.lng = x.getLongitude(); add(r, p);
            }
            ok++;
        } catch (IOException | RuntimeException x) { err = new IOException(x); }
        try {
            JSONArray f = new JSONObject(get("https://photon.komoot.io/api/?limit=6&lat=39.93&lon=32.86&bbox=31.4,38.6,34.1,40.9&q=" + e(q))).getJSONArray("features");
            for (int i = 0; i < f.length(); i++) {
                JSONObject o = f.getJSONObject(i), k = o.getJSONObject("properties"); JSONArray xy = o.getJSONObject("geometry").getJSONArray("coordinates"); Place p = new Place();
                p.ad = k.optString("name"); String st = k.optString("street") + (k.has("housenumber") ? " " + k.optString("housenumber") : "");
                if (p.ad.isEmpty()) { p.ad = st.trim(); st = ""; }
                if ("bus_stop".equals(k.optString("osm_value"))) p.ad += " durağı";
                StringBuilder b = new StringBuilder(st.trim()); for (String z : new String[]{k.optString("district"), k.optString("city")}) if (!z.isEmpty()) b.append(b.length() > 0 ? ", " : "").append(z);
                p.adres = b.toString(); p.lng = xy.getDouble(0); p.lat = xy.getDouble(1); if (!p.ad.isEmpty()) add(r, p);
            }
            ok++;
        } catch (IOException | JSONException x) { err = new IOException(x); }
        try { for (Place p : EgoApi.findStops(q)) add(r, p); ok++; } catch (Exception x) { err = new IOException(x); }
        if (ok == 0 && err != null) throw err;
        return r;
    }
    private static void add(List<Place> r, Place p) {
        if (p.lat < 38.6 || p.lat > 40.9 || p.lng < 31.4 || p.lng > 34.1) return;
        for (Place x : r) if (TripEngine.dist(x.lat, x.lng, p.lat, p.lng) < 60) return;
        r.add(p);
    }

    static List<Route> plan(double a, double b, Place to) throws Exception {
        java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US); f.setTimeZone(TimeZone.getTimeZone("UTC"));
        String u = "https://api.transitous.org/api/v5/plan?numItineraries=6&maxTransfers=3&fromPlace=" + a + "," + b + "&toPlace=" + to.lat + "," + to.lng + "&time=" + e(f.format(new Date()));
        JSONObject o = new JSONObject(get(u)); List<Route> r = new ArrayList<>(); Set<String> seen = new HashSet<>();
        for (String k : new String[]{"itineraries", "direct"}) {
            JSONArray x = o.optJSONArray(k);
            for (int i = 0; x != null && i < x.length(); i++) {
                Route t = route(x.getJSONObject(i).getJSONArray("legs"), to.ad); t.transfers = x.getJSONObject(i).optInt("transfers");
                String s = t.summary(); if (seen.add(s) && (!k.equals("direct") || t.walk() < 3000)) r.add(t);
            }
        }
        r.sort(Comparator.comparingDouble(Route::cost));
        return r;
    }
    static Route route(JSONArray legs, String dest) throws JSONException {
        Route t = new Route(); t.raw = legs;
        for (int j = 0; j < legs.length(); j++) { Leg l = Leg.parse(legs.getJSONObject(j), dest); l.stopLike = j + 1 < legs.length(); t.legs.add(l); }
        t.start = t.legs.get(0).start; t.end = t.legs.get(t.legs.size() - 1).end;
        return t;
    }
    /** Yalnızca yürüyüş yolu. */
    static Leg walk(double a, double b, double c, double d, String ad, boolean stop) throws Exception {
        JSONArray x = new JSONObject(get("https://api.transitous.org/api/v5/plan?directModes=WALK&transitModes=&maxDirectTime=5400&fromPlace=" + a + "," + b + "&toPlace=" + c + "," + d)).optJSONArray("direct");
        if (x == null || x.length() == 0) throw new IOException("Yürüyüş yolu bulunamadı");
        JSONObject o = x.getJSONObject(0).getJSONArray("legs").getJSONObject(0); Leg l = Leg.parse(o, ad); l.to = ad; l.stopLike = stop; return l;
    }

    static void save(Context c, JSONArray legs, Place to) throws Exception {
        try (OutputStream o = new FileOutputStream(new File(c.getFilesDir(), "plan.json"))) { o.write(new JSONObject().put("ad", to.ad).put("lat", to.lat).put("lng", to.lng).put("legs", legs).toString().getBytes(StandardCharsets.UTF_8)); }
    }
    static Route load(Context c) throws Exception {
        try (InputStream in = new FileInputStream(new File(c.getFilesDir(), "plan.json"))) {
            ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[16384]; int n; while ((n = in.read(b)) > 0) o.write(b, 0, n);
            JSONObject j = new JSONObject(new String(o.toByteArray(), StandardCharsets.UTF_8)); return route(j.getJSONArray("legs"), j.getString("ad"));
        }
    }
}
