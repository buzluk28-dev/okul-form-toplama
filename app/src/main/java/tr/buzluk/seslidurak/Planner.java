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
    static final class Place { String ad, adres = "", kod = ""; double lat, lng; boolean yak, main; String label = ""; }
    static final class Route {
        boolean transit() { for (Leg l : legs) if (l.type != Leg.WALK) return true; return false; }
        /** İlk binişe kadar yürünecek yol. */
        Leg firstWalk() { return legs.size() > 1 && legs.get(0).type == Leg.WALK ? legs.get(0) : null; }
        List<Leg> legs = new ArrayList<>(); long start, end; int transfers; JSONArray raw; String title = "";
        double walk() { double d = 0; for (Leg l : legs) if (l.type == Leg.WALK) d += l.metre; return d; }
        String summary() {
            StringBuilder b = new StringBuilder(); boolean any = false;
            for (Leg l : legs) if (l.type != Leg.WALK) { b.append(any ? ", sonra " : "").append(l.line()); any = true; }
            if (!any) { Leg l = legs.get(0); int t = l.path.size() < 2 ? 0 : l.guide(null).realTurns(); return (l.own ? "Kendi yolum" + (title.isEmpty() ? "" : ", " + title) + ": " : "Yürüyerek: ") + WalkGuide.m(walk()) + ", " + mins(Math.max(1, Math.round((end - start) / 60000.0))) + ", " + (t == 0 ? "dönüş yok" : t + " dönüş") + ". " + (walk() > 5000 ? "Yürümek için uzak." : l.outline()); }
            return b + ". Toplam " + Math.round((end - start) / 60000.0) + " dakika. Çıkış " + Leg.clock(start) + ", varış " + Leg.clock(end) + ". "
                    + (transfers == 0 ? "Aktarmasız" : transfers + " aktarma") + ", " + WalkGuide.m(walk()) + " yürüme. " + rides();
        }
        private String rides() { StringBuilder b = new StringBuilder(); for (Leg l : legs) if (l.type != Leg.WALK) b.append(b.length() > 0 ? ". Sonra " : "").append(l.ride()); return b.append(".").toString(); }
        String detail() { StringBuilder b = new StringBuilder(); int n = 1;
            if (transit()) b.append("Çıkış saati ").append(Leg.clock(start)).append(", varış ").append(Leg.clock(end)).append(".").append(start < System.currentTimeMillis() - 2 * 60000 ? " Dikkat, yürüyüş uzun olduğu için bu sefere yetişemeyebilirsiniz." : "").append("\n\n");
             for (Leg l : legs) if (!l.trivial()) b.append(n++).append(". ").append(l.describe()).append("\n\n"); return b.toString().trim(); }
    }

    private static String get(String u) throws IOException { return get(u, 15000, 30000); }
    private static String get(String u, int connect, int wait) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(u).openConnection(); h.setConnectTimeout(connect); h.setReadTimeout(wait);
        h.setRequestProperty("User-Agent", UA);
        try {
            if (h.getResponseCode() != 200) throw new IOException("Sunucu yanıtı " + h.getResponseCode());
            return read(h);
        } finally { h.disconnect(); }
    }
    private static final String UA = "EgoSesliDurak/2.5 (https://github.com/buzluk28-dev/okul-form-toplama)";
    private static String read(HttpURLConnection h) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[16384]; int n;
        try (InputStream in = h.getInputStream()) { while ((n = in.read(b)) > 0) o.write(b, 0, n); }
        return new String(o.toByteArray(), StandardCharsets.UTF_8);
    }
    private static String e(String s) throws IOException { return URLEncoder.encode(s, "UTF-8"); }

    /** Telefonun adres servisi, OpenStreetMap ve EGO durakları birlikte aranır. */
    static List<Place> search(Context c, String q) throws IOException {
        List<Rank.C> in = new ArrayList<>(), out = new ArrayList<>(); IOException err = null; String city = Rank.city(q); boolean good = false;
        try { in = Rank.rank(q, collect(c, q, false)); } catch (IOException e) { err = e; }
        boolean exact = false; for (Rank.C x : in) if (x.main) { good |= Rank.covers(q, x); exact |= Rank.exact(x); }
        // Ankara'da tam karşılığı yoksa ya da başka bir ilin adı geçiyorsa bütün Türkiye'de aranır.
        if (!exact || !city.isEmpty()) try {
            List<Rank.C> all = collect(c, q, true), w = new ArrayList<>(all); w.removeIf(x -> !Rank.covers(q, x));
            for (Rank.C x : Rank.rank(city.isEmpty() ? q : Rank.without(q, city), w)) if (x.main && Rank.full(x) && (!good || !city.isEmpty() || Rank.exact(x))) other(out, x);
            // "Eskişehir Garı" haritada yalnızca "Eskişehir" istasyonu olabilir: ildeki ilk sonuçlar gösterilir.
            if (out.isEmpty() && !city.isEmpty() && !good) for (Rank.C x : all) if (out.size() < 4 && Rank.covers(city, x)) { x.station = x.tag.equals("railway=station"); other(out, x); }
        } catch (IOException e) { if (err != null) throw e; }
        if (!out.isEmpty() && !good) for (Rank.C x : in) x.main = false;
        if (exact) { List<Rank.C> t = new ArrayList<>(in); t.removeIf(x -> !x.main); in.removeAll(t); t.addAll(out); out = t; }
        List<Place> l = new ArrayList<>(); out.addAll(in);
        for (Rank.C x : out) { Place p = (Place) x.ref; p.main = x.main; p.label = x.label(); l.add(p); }
        return l;
    }
    /** Aynı yerin aynı adlı kopyaları bir kez gösterilir. */
    private static void other(List<Rank.C> out, Rank.C x) {
        for (Rank.C y : out) if (Names.fold(y.ad).equals(Names.fold(x.ad)) && TripEngine.dist(x.lat, x.lng, y.lat, y.lng) < 50000) return;
        x.main = true; out.add(x);
    }
    private static boolean inside(double lat, double lng) { return lat >= 38.6 && lat <= 40.9 && lng >= 31.4 && lng <= 34.1; }
    /** Yer EGO'nun hizmet alanı dışında mı? Yakında EGO durağı aranır; ağ isteği yapabilir. */
    static boolean outside(double lat, double lng) {
        if (!inside(lat, lng)) return true; double km = TripEngine.dist(lat, lng, 39.925, 32.855) / 1000; if (km < 20) return false;
        try { return stopsAround(lat, lng, 9).isEmpty(); } catch (IOException | JSONException e) { return km > 90; }
    }

    /** Noktanın sokak adresi: {"Irmak Sokak No 12", "Yavuz Selim Mahallesi, Çubuk"}. Bulunamazsa null. */
    static String[] address(Context c, double lat, double lng) {
        String place = "";
        if (Geocoder.isPresent()) try {
            List<Address> l = new Geocoder(c, new Locale("tr", "TR")).getFromLocation(lat, lng, 5); Address best = null;
            if (l != null) for (Address x : l) if (x.getThoroughfare() != null && (best == null || best.getSubThoroughfare() == null && x.getSubThoroughfare() != null && x.getThoroughfare().equals(best.getThoroughfare()))) best = x;
if (best != null) {
                String il = ""; for (Address x : l) if (il.isEmpty()) il = district(x); String ma = area(best.getSubLocality(), il);
                if (!nameless(best.getThoroughfare())) return new String[]{street(best.getThoroughfare(), best.getSubThoroughfare()), ma}; place = ma;
            }
        } catch (IOException | RuntimeException ignored) { }
        try {
            JSONArray f = new JSONObject(get("https://photon.komoot.io/reverse?limit=5&radius=0.15&lat=" + lat + "&lon=" + lng, 6000, 8000)).getJSONArray("features"); String st = "", no = "", ma = "", il = "";
            for (int i = 0; i < f.length(); i++) {
                JSONObject k = f.getJSONObject(i).getJSONObject("properties"); String s = k.has("street") ? k.optString("street") : "highway".equals(k.optString("osm_key")) && !"bus_stop".equals(k.optString("osm_value")) ? k.optString("name") : ""; if (s.isEmpty()) continue;
                if (st.isEmpty()) { st = s; ma = k.optString("district"); il = k.optString("city"); }
                if (st.equals(s) && no.isEmpty()) no = k.optString("housenumber");
            }
            if (!st.isEmpty()) return new String[]{street(st, no), place.isEmpty() ? area(ma, il) : place};
        } catch (IOException | JSONException ignored) { }
        return place.isEmpty() ? null : new String[]{"Adı olmayan yol", place};
    }
    /** Denizden yükseklik, okunacak biçimde; bulunamazsa boş. Önce arazi haritası, olmazsa GPS. */
    static String altitude(Context c, Location l) {
        try {
            double v = new JSONObject(get("https://api.open-meteo.com/v1/elevation?latitude=" + l.getLatitude() + "&longitude=" + l.getLongitude(), 5000, 6000)).getJSONArray("elevation").getDouble(0);
            if (!Double.isNaN(v)) return "Rakım yaklaşık " + Math.round(v) + " metre.";
        } catch (IOException | JSONException ignored) { }
        if (!l.hasAltitude()) return ""; double v = l.getAltitude() - 37;   // GPS yüksekliği Ankara'da deniz seviyesinden yaklaşık 37 metre fazladır
        if (android.os.Build.VERSION.SDK_INT >= 34) try { if (!l.hasMslAltitude()) new android.location.altitude.AltitudeConverter().addMslAltitudeToLocation(c, l); if (l.hasMslAltitude()) v = l.getMslAltitudeMeters(); } catch (IOException | RuntimeException ignored) { }
        return "Rakım GPS'e göre yaklaşık " + Math.round(v) + " metre.";
    }
    private static String street(String s, String no) {
        s = Names.speak(s).replaceAll("(?<=\\s)(Sk|Sok)\\.?$", "Sokak").replaceAll("(?<=\\s)(Cd|Cad)\\.?$", "Caddesi").replaceAll("(?<=\\s)(Blv|Bulv)\\.?$", "Bulvarı");
        return s + (no == null || no.trim().isEmpty() ? "" : " No " + no.trim());
    }
    private static boolean nameless(String s) { String f = Names.fold(s); return f.startsWith("isimsiz") || f.startsWith("unnamed") || f.startsWith("adsiz"); }
    private static final Set<String> TOWN = new HashSet<>(Arrays.asList("akyurt altindag ayas bala beypazari camlidere cankaya cubuk elmadag etimesgut evren golbasi gudul haymana kahramankazan kalecik kecioren kizilcahamam mamak nallihan polatli pursaklar sincan sereflikochisar yenimahalle".split(" ")));
    /** Adres Ankara ilinde mi? O zaman ilçe adı bilinen ilçelerden olmalı. */
    private static boolean ankara(Address x) { return Names.fold(String.valueOf(x.getAdminArea())).contains("ankara") || Names.fold(String.valueOf(x.getAddressLine(0))).contains("/ankara"); }
    /** İlçe önce adres satırından okunur ("06420 Çankaya/Ankara"); servisin ilçe alanı bazen başka ilin ilçesini veriyor. */
    private static String district(Address x) {
        for (int i = 0; i <= x.getMaxAddressLineIndex(); i++) { java.util.regex.Matcher m = java.util.regex.Pattern.compile("([^,/\\d]+)/([^,/]+)").matcher(String.valueOf(x.getAddressLine(i))); String last = ""; while (m.find()) last = m.group(1).trim(); if (last.length() > 2 && (!ankara(x) || TOWN.contains(Names.fold(last)))) return last; }
        return "";
    }
    private static String area(String a, String b) {
        a = a == null ? "" : a.trim().replaceAll("\\bMah?\\.?$", "Mahallesi"); b = b == null ? "" : b.trim(); if (!a.isEmpty() && !a.endsWith("Mahallesi") && !a.endsWith("Köyü")) a += " Mahallesi";
        return a.isEmpty() ? b : b.isEmpty() ? a : a + ", " + b;
    }

    /** wide: bütün Türkiye; değilse Ankara ve çevresi. */
    private static List<Rank.C> collect(Context c, String q, boolean wide) throws IOException {
        List<Rank.C> r = new ArrayList<>(); IOException err = null; int ok = 0;
        if (Geocoder.isPresent()) try {
            Geocoder g = new Geocoder(c, new Locale("tr", "TR"));
            List<Address> a = wide ? g.getFromLocationName(q, 5, 35.8, 25.6, 42.2, 44.9) : g.getFromLocationName(Names.fold(q).contains("ankara") ? q : q + ", Ankara", 5, 38.6, 31.4, 40.9, 34.1);
            if (a != null) for (Address x : a) {
                // Bulunamayınca şehir merkezini döndürebilir; sokağı ya da adı olmayan sonuç alınmaz.
                if (x.getThoroughfare() == null && (x.getFeatureName() == null || Names.fold(x.getFeatureName()).equals("ankara"))) continue;
                Place p = new Place(); String line = x.getMaxAddressLineIndex() >= 0 ? x.getAddressLine(0) : "", n = x.getFeatureName();
                p.ad = n == null || n.matches("[0-9/ -]*[A-Za-z]?") ? line : n; 
                // Adresin aranan sözcükleri en çok taşıyan parçası ad olur ("Mebusevleri" yerine "Anıtkabir").
                String[] words = Names.fold(q.trim()).split("\\s+"); int top = 0; String pick = null;
                for (String part : line.split(",")) { String z = part.trim(); if (z.matches("\\d{5}.*")) continue; int k = 0; for (String o : words) if (o.length() > 2 && Names.fold(z).contains(o)) k++; if (k > top) { top = k; pick = z; } }
                int own = 0; for (String o : words) if (Names.fold(p.ad).contains(o)) own++;
                if (pick != null && top > own && !p.ad.equals(line)) p.ad = pick;
                if (p.ad.equals(line) || p.ad.matches("\\d{5}.*")) {   // uzun adresin yalnızca başı ad olarak okunur
                    StringBuilder b = new StringBuilder(); int k = 0;
                    for (String part : line.split(",")) if (!part.trim().isEmpty() && !part.trim().matches("\\d{5}.*") && k++ < 2) b.append(k > 1 ? ", " : "").append(part.trim());
                    if (b.length() > 0) p.ad = b.toString();
                }
                p.adres = p.ad.equals(line) ? "" : line; p.lat = x.getLatitude(); p.lng = x.getLongitude(); add(r, p, 0, "", wide);
            }
            ok++;
        } catch (IOException | RuntimeException x) { err = new IOException(x); }
        try {
            JSONArray f = new JSONObject(get("https://photon.komoot.io/api/?limit=12&" + (wide ? "bbox=25.6,35.8,44.9,42.2" : "lat=39.93&lon=32.86&bbox=31.4,38.6,34.1,40.9") + "&q=" + e(q))).getJSONArray("features");
            for (int i = 0; i < f.length(); i++) {
                JSONObject o = f.getJSONObject(i), k = o.getJSONObject("properties"); JSONArray xy = o.getJSONObject("geometry").getJSONArray("coordinates"); Place p = new Place();
                p.ad = k.optString("name"); String st = k.optString("street") + (k.has("housenumber") ? " " + k.optString("housenumber") : "");
                if (p.ad.isEmpty()) { p.ad = st.trim(); st = ""; }
                if ("bus_stop".equals(k.optString("osm_value"))) p.ad += " durağı";
                StringBuilder b = new StringBuilder(st.trim()); for (String z : new String[]{k.optString("district"), k.optString("city"), wide && !k.optString("state").equals(k.optString("city")) ? k.optString("state") : ""}) if (!z.isEmpty()) b.append(b.length() > 0 ? ", " : "").append(z);
                p.adres = b.toString(); p.lng = xy.getDouble(0); p.lat = xy.getDouble(1); if (!p.ad.isEmpty()) add(r, p, 1, k.optString("osm_key") + "=" + k.optString("osm_value"), wide);
            }
            ok++;
        } catch (IOException | JSONException x) { err = new IOException(x); }
        if (!wide) try { for (Place p : EgoApi.findStops(q)) add(r, p, 2, "", false); ok++; } catch (Exception x) { err = new IOException(x); }
        if (ok == 0 && err != null) throw err;
        return r;
    }
    private static void add(List<Rank.C> r, Place p, int src, String tag, boolean wide) {
        if (inside(p.lat, p.lng) == wide || p.lat < 35.8 || p.lat > 42.2 || p.lng < 25.6 || p.lng > 44.9) return;
        r.add(new Rank.C(p, p.ad, p.adres, p.lat, p.lng, src, tag));
    }

    /** Son aramada saatler alınamadığı için otobüslü yollar gösterilemedi. */
    static volatile boolean noTimes;
    /** Öneriler başka bir günün tarifesine göre: bugün hafta içi, yarın cumartesi gibi. */
    static volatile boolean otherDay;
    /** Servisin UTC saatinden Türkiye saatiyle günün dakikası; gece yarısından sonrası önceki güne eklenir. */
    private static int minute(String iso) { if (iso.length() < 16) return -1; try { int m = (Integer.parseInt(iso.substring(11, 13)) * 60 + Integer.parseInt(iso.substring(14, 16)) + 180) % 1440; return m < 180 ? m + 1440 : m; } catch (NumberFormatException e) { return -1; } }

    /** EGO bazı kalkış duraklarına (Çubuk Terminali gibi) saat yazmıyor. O zaman sonraki durağın saatinden geriye gidilir. */
    private static List<Integer> fromNext(String hat, JSONObject ride) throws Exception {
        List<Integer> r = new ArrayList<>(); JSONArray m = ride == null ? null : ride.optJSONArray("intermediateStops"); int a = ride == null ? -1 : minute(ride.optString("startTime"));
        for (int i = 0; m != null && a >= 0 && i < 4 && i < m.length() && r.isEmpty(); i++) {
            JSONObject s = m.getJSONObject(i); int b = minute(s.optString("arrival")); if (b < a || b - a > 30) continue;
            for (int x : EgoApi.times(hat, kod(s))) r.add(x - (b - a));
        }
        return r;
    }

    /** Bir noktanın çevresindeki EGO durakları, yakından uzağa. EGO kapalıyken de çalışır. */
    static List<Place> stopsAround(double lat, double lng, double km) throws IOException, JSONException {
        double y = km / 111.2, x = y / Math.cos(Math.toRadians(lat)); String u = String.format(Locale.US, "https://api.transitous.org/api/v1/map/stops?min=%.5f,%.5f&max=%.5f,%.5f", lat - y, lng - x, lat + y, lng + x);
        JSONArray t = new JSONArray(get(u)); List<Place> r = new ArrayList<>();
        for (int i = 0; i < t.length(); i++) { JSONObject o = t.getJSONObject(i); if (!o.optString("stopId").startsWith("tr-ankara_")) continue; Place p = new Place(); p.kod = kod(o); p.ad = Names.speak(o.optString("name")); if (!Names.fold(p.ad).contains("durag")) p.ad += " durağı"; p.lat = o.getDouble("lat"); p.lng = o.getDouble("lon"); if (TripEngine.dist(lat, lng, p.lat, p.lng) <= km * 1000) r.add(p); }
        r.sort(Comparator.comparingDouble(p -> TripEngine.dist(lat, lng, p.lat, p.lng))); return r;
    }

    private static final String API = "https://api.transitous.org/api/v5/plan?";
    private static String iso(long t) { java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US); f.setTimeZone(TimeZone.getTimeZone("UTC")); return f.format(new Date(t)); }
    private static String kod(JSONObject stop) { String id = stop.optString("stopId"); return id.substring(id.lastIndexOf('_') + 1); }

    /** Bir aday: hatların sırası Transitous'tan, saatleri EGO'nun kendi tarifesinden. */
    private static final class Cand { JSONArray legs; List<JSONObject> ride = new ArrayList<>(); double walk, cost; long start, end; int transfers; }

    /** Otobüs saatleri ne EGO'dan ne telefondan alınabildi. */
    static final class NoTimes extends IOException { NoTimes() { super("saat yok"); } }

    static List<Route> plan(Context ctx, double a, double b, Place to, Runnable far) throws Exception {
        // Yakında durak yoksa vazgeçilmez: en çok iki buçuk saatlik yürüyüşle ulaşılan duraklar da aranır.
        List<Route> r = new ArrayList<>(); long now = System.currentTimeMillis(); try { r = plan(ctx, a, b, to, 1500, 1800, now); } catch (NoTimes ignored) { }
        for (Route x : r) if (x.transit()) return r;
        far.run(); List<Route> w = new ArrayList<>(); try { w = plan(ctx, a, b, to, 9000, 9000, now + 15 * 60000); } catch (NoTimes ignored) { }
        for (Route x : w) if (x.transit()) return w;
        // Yürüyüş bitene kadar son otobüs kaçıyorsa yarın sabahın yolları aranır.
        Calendar c = Calendar.getInstance(TimeZone.getTimeZone("Europe/Istanbul")); if (c.get(Calendar.HOUR_OF_DAY) >= 5) c.add(Calendar.DATE, 1); c.set(Calendar.HOUR_OF_DAY, 6); c.set(Calendar.MINUTE, 0);
        w = plan(ctx, a, b, to, 9000, 9000, c.getTimeInMillis()); return w.isEmpty() ? r : w;
    }
    private static List<Route> plan(Context ctx, double a, double b, Place to, int pre, int post, long at) throws Exception {
        String from = "fromPlace=" + a + "," + b + "&time=" + e(iso(at)) + "&maxPreTransitTime=" + pre, point = "&toPlace=" + to.lat + "," + to.lng + "&maxPostTransitTime=" + post + "&numItineraries=5";
        List<String> q = new ArrayList<>(); List<Double> extra = new ArrayList<>();
        // Az aktarmalı yollar ayrıca sorulur, yoksa servis yalnızca birkaç dakika kazandıran aktarmaları gösteriyor.
        q.add(from + point + "&maxTransfers=0"); q.add(from + point + "&maxTransfers=1&additionalTransferTime=3"); q.add(from + point + "&maxTransfers=2&additionalTransferTime=4");
        for (int i = 0; i < 3; i++) extra.add(0.0);
        // Az aktarma için biraz uzaktaki duraklara da bakılır: bir saate kadar yürüyüş.
        if (pre < 3600) { String w = from.replace("maxPreTransitTime=" + pre, "maxPreTransitTime=3600") + "&toPlace=" + to.lat + "," + to.lng + "&maxPostTransitTime=3600"; q.add(w + "&numItineraries=4&maxTransfers=0"); q.add(w + "&numItineraries=8&maxTransfers=1&additionalTransferTime=3"); extra.add(0.0); extra.add(0.0); }
        // Hedefin yakınındaki metro ve durak: haritada bahçe, kampüs gibi yerler yüzünden atlanabiliyor.
        try {
            int rail = 0, bus = 0;
            for (Object[] s : EgoApi.near(to.lat, to.lng, 1500)) {
                String k = (String) s[0]; double m = (Double) s[1] * 1.3;
                if (k.matches("\\d+")) { if (bus++ < 1) { q.add(from + "&toPlace=tr-ankara_" + k + "&numItineraries=4&maxTransfers=2&additionalTransferTime=3"); extra.add(m); } continue; }
                // Metro ve Ankaray: iniş istasyonunun komşusundan geçme şartı konur, böylece yol raylı hattı kullanmak zorunda kalır.
                List<String> n = neighbours(k); if (n.isEmpty() || rail++ >= 2) continue;
                for (String v : n) { q.add(from + "&toPlace=tr-ankara_" + k + "&via=tr-ankara_" + v + "&numItineraries=3&maxTransfers=3&additionalTransferTime=3"); extra.add(m); }
            }
            if (rail > 0) { q.add(from.replace("maxPreTransitTime=1500", "maxPreTransitTime=1800") + "&toPlace=" + to.lat + "," + to.lng + "&maxPostTransitTime=" + post + "&numItineraries=3&transitModes=SUBWAY,TRAM"); extra.add(0.0); }
        } catch (Exception ignored) { }
        java.util.concurrent.ExecutorService ex = java.util.concurrent.Executors.newFixedThreadPool(6);
        List<Cand> all = new ArrayList<>(); Exception err = null; int ok = 0; Route direct = null; boolean egoDown = false;
        Map<String, List<Integer>> times = new java.util.concurrent.ConcurrentHashMap<>();
        try {
            List<java.util.concurrent.Future<JSONObject>> f = new ArrayList<>();
            for (String u : q) f.add(ex.submit(() -> new JSONObject(get(API + u))));
            Set<String> need = new LinkedHashSet<>(); Map<String, JSONObject> rideOf = new java.util.concurrent.ConcurrentHashMap<>();
            for (int i = 0; i < f.size(); i++) try {
                JSONObject o = f.get(i).get(); ok++; JSONArray it = o.optJSONArray("itineraries"), d = o.optJSONArray("direct");
                if (i == 0 && d != null && d.length() > 0) { Route r = route(d.getJSONObject(0).getJSONArray("legs"), to.ad); if (r.walk() < 3000) direct = r; }
                for (int j = 0; it != null && j < it.length(); j++) {
                    Cand c = new Cand(); c.legs = it.getJSONObject(j).getJSONArray("legs");
                    if (extra.get(i) > 0) c.legs = finish(c.legs, to, extra.get(i));
                    for (int k = 0; k < c.legs.length(); k++) { JSONObject l = c.legs.getJSONObject(k); if (l.getString("mode").equals("WALK")) c.walk += l.optDouble("distance", 0); else { c.ride.add(l); String key = l.optString("routeShortName") + "|" + kod(l.getJSONObject("from")); need.add(key); rideOf.put(key, l); } }
                    if (c.ride.isEmpty()) continue;
                    c.transfers = c.ride.size() - 1; if (!turnsBack(c)) all.add(c);
                }
            } catch (java.util.concurrent.ExecutionException x) { err = x; }
            java.util.concurrent.atomic.AtomicInteger bad = new java.util.concurrent.atomic.AtomicInteger(), good0 = new java.util.concurrent.atomic.AtomicInteger();
            List<java.util.concurrent.Future<?>> g = new ArrayList<>();
            for (String n : need) g.add(ex.submit(() -> { int p = n.indexOf('|'); String h = n.substring(0, p), k = n.substring(p + 1);
                List<Integer> v = null;
                // EGO kapalıysa her saat için ayrı ayrı beklenmez.
                if (bad.get() < 3 || good0.get() > 0) try { v = EgoApi.times(h, k); if (v.isEmpty()) v = fromNext(h, rideOf.get(n)); good0.incrementAndGet(); } catch (Exception x) { bad.incrementAndGet(); }
                if (v == null) { v = EgoApi.saved(ctx, h, k); if (v.isEmpty()) v = null; }
                if (v != null) times.put(n, v); }));
            for (java.util.concurrent.Future<?> x : g) x.get();
            egoDown = good0.get() == 0 && bad.get() > 0;
            // EGO kapalıysa yol servisinin kendi tarifesi kullanılır ve kullanıcıya saatlerin kesin olmadığı söylenir.
            if (egoDown) for (Cand c : all) for (JSONObject l : c.ride) {
                String n = l.optString("routeShortName") + "|" + kod(l.getJSONObject("from")); int m = minute(l.optString("startTime")); if (m < 0) continue;
                List<Integer> v = times.get(n); if (v == null) times.put(n, v = new ArrayList<>()); if (!v.contains(m)) { v = new ArrayList<>(v); v.add(m); Collections.sort(v); times.put(n, v); }
            }
        } finally { ex.shutdown(); }
        if (ok == 0) throw err == null ? new IOException("yanıt yok") : err;

        Calendar c = Calendar.getInstance(TimeZone.getTimeZone("Europe/Istanbul")); int now = c.get(Calendar.HOUR_OF_DAY) * 60 + c.get(Calendar.MINUTE); if (now < 180) { now += 1440; c.add(Calendar.DATE, -1); }
        c.set(Calendar.HOUR_OF_DAY, 0); c.set(Calendar.MINUTE, 0); c.set(Calendar.SECOND, 0); c.set(Calendar.MILLISECOND, 0);
        List<Cand> good = pick(all, times, now, c.getTimeInMillis());
        // Bugün sefer kalmadıysa yarın sabahtan itibaren bakılır.
        otherDay = false;
        if (good.isEmpty()) { int g = kind(c); c.add(Calendar.DATE, 1); otherDay = kind(c) != g; good = pick(all, times, 330, c.getTimeInMillis()); }
        List<Route> r = new ArrayList<>();
        for (Cand x : good) { Route t = route(x.legs, to.ad); t.transfers = x.transfers; r.add(t); }
        noTimes = !all.isEmpty() && egoDown;       // telefonda yalnızca yüklenmiş hatların saati var, öneriler eksik kalır
        if (r.isEmpty() && direct == null && noTimes) throw new NoTimes();
        if (direct != null) { if (r.isEmpty() || direct.walk() < 1200) r.add(0, direct); else r.add(direct); }
        return r;
    }

    private static int kind(Calendar c) { int d = c.get(Calendar.DAY_OF_WEEK); return d == Calendar.SUNDAY ? 2 : d == Calendar.SATURDAY ? 1 : 0; }
    /** İstasyon sıraları; komşu istasyonu bulmak için. */
    private static final String[] RAIL = {
        "M33 M32 M29 M30 M28 M31 M26 M24 M27 M34 M25 M1 M2 M3 M4 M5 M6 M7 M8 M9 M10 M11 M12 M21 M19 M22 M18 M13 M14 M23 M17 M15 M16 M20",
        "M41 M42 M43 M44 M45 M46 M47 M48 M49 M410 M411 M412", "A14 A12 A10 A8 A6 A4 A2 M1 A3 A5 A7"};
    private static List<String> neighbours(String k) {
        List<String> r = new ArrayList<>();
        for (String l : RAIL) { List<String> s = Arrays.asList(l.split(" ")); int i = s.indexOf(k); if (i > 0) r.add(s.get(i - 1)); if (i >= 0 && i + 1 < s.size()) r.add(s.get(i + 1)); }
        return r;
    }
    private static boolean metro(JSONObject l) { return l.optString("routeShortName").matches("[MA]\\d.*"); }
    private static boolean metro(Cand c) { for (JSONObject l : c.ride) if (metro(l)) return true; return false; }
    /** Aynı raylı hatta istasyonu geçip geri dönen yollar atılır. */
    private static boolean turnsBack(Cand c) {
        for (int i = 1; i < c.ride.size(); i++) { JSONObject a = c.ride.get(i - 1), b = c.ride.get(i); if (metro(a) && metro(b) && a.optString("routeShortName").split("-")[0].equals(b.optString("routeShortName").split("-")[0])) return true; }
        return false;
    }

    /** Durağa kadar olan yola hedefe yürüyüşü ekler. */
    private static JSONArray finish(JSONArray legs, Place to, double metre) throws JSONException {
        JSONArray n = new JSONArray(); int last = legs.length(); while (last > 0 && legs.getJSONObject(last - 1).getString("mode").equals("WALK")) last--;
        if (last == 0) return legs;
        for (int i = 0; i < last; i++) n.put(legs.getJSONObject(i));
        JSONObject s = legs.getJSONObject(last - 1).getJSONObject("to");
        return n.put(new JSONObject().put("mode", "WALK").put("distance", Math.round(metre)).put("duration", Math.round(metre / 70 * 60)).put("from", s)
                .put("to", new JSONObject().put("name", to.ad).put("lat", to.lat).put("lon", to.lng)));
    }

    private static List<Cand> pick(List<Cand> all, Map<String, List<Integer>> times, int start, long day) throws JSONException {
        Map<String, Cand> best = new LinkedHashMap<>();
        for (Cand c : all) {
            double now = start; boolean bad = false, first = true; int shortRides = 0; double pre = 0; List<double[]> t = new ArrayList<>(); StringBuilder sig = new StringBuilder();
            for (int i = 0; i < c.legs.length() && !bad; i++) {
                JSONObject l = c.legs.getJSONObject(i); double dur = Math.max(1, l.optDouble("duration", 60) / 60);
                if (l.getString("mode").equals("WALK")) { double w = l.optDouble("distance", 0) / 65; t.add(new double[]{now, now + w}); now += w; if (first) pre += w; continue; }
                List<Integer> p = times.get(l.optString("routeShortName") + "|" + kod(l.getJSONObject("from"))); int dep = -1;
                for (int x : p == null ? new ArrayList<Integer>() : p) if (x >= now + (first ? 2 : 4)) { dep = x; break; }
                if (dep < 0) { bad = true; break; }
                if (first) { c.start = (long) (day + (dep - pre - 2) * 60000); t.clear(); if (i > 0) t.add(new double[]{dep - pre - 2, dep - 2}); }
                first = false; t.add(new double[]{dep, dep + dur}); now = dep + dur;
                JSONArray m = l.optJSONArray("intermediateStops"); if (dur <= 5 || (m == null ? 0 : m.length()) < 2) shortRides++;
                sig.append(l.optString("routeShortName")).append('|').append(kod(l.getJSONObject("from"))).append('|').append(kod(l.getJSONObject("to"))).append(';');
            }
            if (bad || t.size() != c.legs.length()) continue;
            c.end = (long) (day + now * 60000);
            c.cost = now - start + 15 * c.transfers + c.walk / 80 + Math.max(0, c.walk - 1000) / 60 + (c.transfers > 0 ? 10 * shortRides : 0);
            JSONArray n = new JSONArray(); for (int i = 0; i < c.legs.length(); i++) n.put(new JSONObject(c.legs.getJSONObject(i).toString()).put("startTime", iso((long) (day + t.get(i)[0] * 60000))).put("endTime", iso((long) (day + t.get(i)[1] * 60000))));
            Cand o = best.get(sig.toString()); if (o != null && o.cost <= c.cost) continue;
            Cand z = new Cand(); z.legs = n; z.ride = c.ride; z.walk = c.walk; z.cost = c.cost; z.start = c.start; z.end = c.end; z.transfers = c.transfers; best.put(sig.toString(), z);
        }
        List<Cand> s = new ArrayList<>(best.values()), keep = new ArrayList<>(); s.sort(Comparator.comparingDouble(x -> x.cost));
        for (Cand x : s) {
            if (!keep.isEmpty() && x.cost > keep.get(0).cost * 1.35 + 10) continue;
            boolean drop = false;
            for (Cand y : keep) {
                // Aynı duraktan binip aynı durakta inilen hatlar tek öneride toplanır: "487 ya da 487-3".
                if (same(x, y)) { merge(y, x); drop = true; break; }
                if (y.transfers < x.transfers && y.end <= x.end + 12 * 60000 && y.walk <= x.walk + 700) { drop = true; break; }
            }
            if (!drop && keep.size() < 5) keep.add(x);
        }
        // Daha az aktarmalı yol, yürüyüşü uzun diye gizlenmez; çok geç kalmıyorsa başa konur.
        if (!keep.isEmpty()) { Cand top = keep.get(0);
            for (int k = top.transfers - 1; k >= 0; k--) for (Cand x : s) if (x.transfers == k) {
                if (x.walk > 5000 || x.end > top.end + 45 * 60000L) continue;
                keep.remove(x); keep.add(x.walk <= 3000 && x.end <= top.end + 20 * 60000L ? 0 : Math.min(1, keep.size()), x); break;
            }
        }
        // Metro ya da Ankaray makul bir sürede götürüyorsa listede mutlaka yer alır, ikinci sıraya konur.
        boolean has = false; for (Cand x : keep) if (metro(x)) has = true;
        if (!has && !keep.isEmpty()) for (Cand x : s) if (metro(x)) {
            if (x.cost <= keep.get(0).cost * 1.5 + 30) { if (keep.size() >= 5) keep.remove(keep.size() - 1); keep.add(1, x); }
            break;
        }
        return keep;
    }
    private static boolean same(Cand x, Cand y) throws JSONException {
        if (x.legs.length() != y.legs.length()) return false; int diff = 0;
        for (int i = 0; i < x.legs.length(); i++) {
            JSONObject a = x.legs.getJSONObject(i), b = y.legs.getJSONObject(i); if (!a.getString("mode").equals(b.getString("mode"))) return false;
            if (a.getString("mode").equals("WALK")) continue;
            if (!kod(a.getJSONObject("from")).equals(kod(b.getJSONObject("from"))) || !kod(a.getJSONObject("to")).equals(kod(b.getJSONObject("to")))) return false;
            if (!a.optString("routeShortName").equals(b.optString("routeShortName"))) { if (!a.getString("mode").equals("BUS")) return false; diff++; }
        }
        return diff > 0;
    }
    private static void merge(Cand to, Cand x) throws JSONException {
        for (int i = 0; i < to.legs.length(); i++) {
            JSONObject a = to.legs.getJSONObject(i); if (!a.getString("mode").equals("BUS")) continue;
            String h = a.optString("hatlar", a.optString("routeShortName")), n = x.legs.getJSONObject(i).optString("routeShortName"); if (!Arrays.asList(h.split(",")).contains(n)) a.put("hatlar", h + "," + n);
        }
    }

    private static long lastAsk;
    /** Yaya yolu sunucusu saniyede en çok bir sorgu ister. */
    private static synchronized void turn() throws InterruptedException { long w = lastAsk + 1100 - android.os.SystemClock.elapsedRealtime(); if (lastAsk > 0 && w > 0) Thread.sleep(w); lastAsk = android.os.SystemClock.elapsedRealtime(); }
    /** Valhalla (OpenStreetMap). Haritadaki yaya yolları, en düz ve en kolay olan başta. wide: daha geniş arama. */
    private static List<JSONObject> valhalla(Context x, double a, double b, double c, double d, boolean wide) throws Exception {
        boolean streets = x.getSharedPreferences("ayar", 0).getBoolean("sokak", false); String blind = streets ? ",\"type\":\"blind\"" : "";
        // Dönüş başına ceza verilir; ikinci sorgu ana caddelerde kalan yolları bulur.
        String[] o = {"\"maneuver_penalty\":30", "\"maneuver_penalty\":200,\"walkway_factor\":1.3,\"alley_factor\":4,\"driveway_factor\":8,\"step_penalty\":60"};
        List<JSONObject> r = new ArrayList<>(); Exception err = null; boolean far = TripEngine.dist(a, b, c, d) > 8000;
        for (int i = 0; i < (wide && !far ? 2 : 1); i++) try {
            turn();
            String q = "{\"locations\":[{\"lat\":" + a + ",\"lon\":" + b + "},{\"lat\":" + c + ",\"lon\":" + d + "}],\"costing\":\"pedestrian\",\"costing_options\":{\"pedestrian\":{" + o[i] + blind + "}}," + (far ? "" : "\"alternates\":2,") + "\"language\":\"tr-TR\",\"units\":\"kilometers\"}";
            JSONObject j = new JSONObject(get("https://valhalla1.openstreetmap.de/route?json=" + e(q))); one(j.getJSONObject("trip"), r);
            JSONArray n = j.optJSONArray("alternates"); for (int k = 0; n != null && k < n.length(); k++) one(n.getJSONObject(k).getJSONObject("trip"), r);
        } catch (IOException | JSONException z) { err = z; }
        if (r.isEmpty()) throw err != null ? err : new IOException("yol yok");
        IdentityHashMap<JSONObject, Double> w = new IdentityHashMap<>(); for (JSONObject t : r) w.put(t, Leg.guideOf(t).effort());
        r.sort(Comparator.comparingDouble(w::get)); return r;
    }
    private static void one(JSONObject t, List<JSONObject> r) throws JSONException {
        JSONObject l = t.getJSONArray("legs").getJSONObject(0); r.add(new JSONObject().put("shape", l.getString("shape")).put("maneuvers", l.getJSONArray("maneuvers")).put("length", t.getJSONObject("summary").getDouble("length")));
    }

    // --- Kullanıcının yürüyerek kaydettiği yollar ---
    static JSONArray myPaths(Context c) { try { return new JSONArray(c.getSharedPreferences("ayar", 0).getString("yollarim", "[]")); } catch (JSONException e) { return new JSONArray(); } }
    static List<double[]> pts(JSONObject o) { List<double[]> r = new ArrayList<>(); JSONArray p = o.optJSONArray("pts"); for (int i = 0; p != null && i < p.length(); i++) r.add(new double[]{p.optJSONArray(i).optDouble(0), p.optJSONArray(i).optDouble(1)}); return r; }
    static JSONArray json(List<double[]> p) throws JSONException { JSONArray a = new JSONArray(); for (double[] x : p) a.put(new JSONArray().put(x[0]).put(x[1])); return a; }

    /** Bulunulan yerden hedefe giden kayıtlı yollar. Dönüş için ters yönde de kullanılır. */
    private static List<JSONObject> own(Context c, double a, double b, String kod, double lat, double lng) throws JSONException {
        List<JSONObject> r = new ArrayList<>(); JSONArray all = myPaths(c);
        for (int i = 0; i < all.length(); i++) {
            JSONObject o = all.getJSONObject(i); List<double[]> p = pts(o); if (p.size() < 2) continue; String k = o.optString("kod"); double[] end = p.get(p.size() - 1), first = p.get(0);
            // Karşı kaldırımdaki durak karışmasın: durak kaydedildiyse numarası tutmalı.
            boolean there = !k.isEmpty() && !kod.isEmpty() ? k.equals(kod) : TripEngine.dist(end[0], end[1], lat, lng) <= 20, back = TripEngine.dist(first[0], first[1], lat, lng) <= 40;
            if (!there && !back) continue;
            if (!there) Collections.reverse(p);
            List<double[]> q = Track.from(p, a, b, 60); if (q == null || Track.length(q) < 15) continue;
            r.add(new JSONObject().put("ad", o.optString("ad")).put("yan", there ? o.optString("yan") : "").put("pts", json(q)));
        }
        return r;
    }

    static String mins(long m) { return m < 60 ? m + " dakika" : m / 60 + " saat" + (m % 60 == 0 ? "" : " " + m % 60 + " dakika"); }
    /** Seçilen yolun yürüyüşlerine ayrıntılı yaya tarifi ekler; alınamazsa eldeki yol kalır. */
    static JSONArray detailWalks(Context x, JSONArray legs, double a, double b) throws JSONException {
        for (int i = 0; i < legs.length(); i++) {
            JSONObject l = legs.getJSONObject(i); if (!l.getString("mode").equals("WALK") || l.has("yaya") || l.has("kendi")) continue;
            JSONObject f = l.getJSONObject("from"), t = l.getJSONObject("to"); double la = i == 0 ? a : f.getDouble("lat"), ln = i == 0 ? b : f.getDouble("lon"), c = t.getDouble("lat"), d = t.getDouble("lon");
            if (TripEngine.dist(la, ln, c, d) < 25) continue;
            List<JSONObject> mine = own(x, la, ln, kod(t), c, d); if (!mine.isEmpty()) { l.put("kendi", mine.get(0)); continue; }
            try { l.put("yaya", valhalla(x, la, ln, c, d, false).get(0)); } catch (Exception ignored) { }
        }
        return legs;
    }

    // --- Yaya geçidi, ışık, alt ve üst geçit ---
    static JSONArray marks(Context c) { try { return new JSONArray(c.getSharedPreferences("ayar", 0).getString("isaretler", "[]")); } catch (JSONException e) { return new JSONArray(); } }
    static JSONObject overpass(String q) throws IOException, JSONException {
        IOException err = null; byte[] body = ("data=" + e(q)).getBytes(StandardCharsets.UTF_8);
        for (String u : new String[]{"https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"}) {
            HttpURLConnection h = (HttpURLConnection) new URL(u).openConnection(); h.setConnectTimeout(5000); h.setReadTimeout(9000); h.setDoOutput(true); h.setRequestProperty("User-Agent", UA);
            try {
                try (OutputStream o = h.getOutputStream()) { o.write(body); }
                if (h.getResponseCode() != 200) throw new IOException("Sunucu yanıtı " + h.getResponseCode());
                JSONObject j = new JSONObject(read(h)); if (j.has("remark")) throw new IOException(j.optString("remark")); return j;
            } catch (IOException x) { err = x; } finally { h.disconnect(); }
        }
        throw err;
    }
    /** Yürüyüşlere yol çevresindeki geçitleri ve kullanıcının kendi işaretlerini ekler. */
    static JSONArray addSpots(Context x, JSONArray legs) throws JSONException {
        if (!x.getSharedPreferences("ayar", 0).getBoolean("gecit", true)) return legs;
        for (int i = 0; i < legs.length(); i++) {
            JSONObject l = legs.getJSONObject(i); if (!l.getString("mode").equals("WALK") || l.has("gecit") && !l.optBoolean("gecitHata")) continue;
            List<double[]> p = Leg.parse(l, "").path; if (p.size() < 2 || Track.length(p) < 25) continue; JSONArray r = null;
            try { r = Crossings.parse(overpass(Crossings.query(p))); l.remove("gecitHata"); } catch (IOException | JSONException e) { r = new JSONArray(); l.put("gecitHata", true); }
            JSONArray n = Crossings.known(); for (int k = 0; k < n.length(); k++) r.put(n.getJSONObject(k));
            JSONArray m = marks(x); for (int k = 0; k < m.length(); k++) r.put(m.getJSONObject(k)); l.put("gecit", r);
        }
        return legs;
    }

    static Route route(JSONArray legs, String dest) throws JSONException {
        Route t = new Route(); t.raw = legs;
        for (int j = 0; j < legs.length(); j++) { Leg l = Leg.parse(legs.getJSONObject(j), dest); l.stopLike = j + 1 < legs.length(); t.legs.add(l); }
        // Gerçek yürüyüş ilk hesaptan uzunsa daha erken çıkılır.
        if (t.legs.size() > 1 && t.legs.get(0).type == Leg.WALK && t.legs.get(1).type != Leg.WALK) { Leg w = t.legs.get(0); long late = w.end - (t.legs.get(1).start - 2 * 60000); if (late > 0) { w.start -= late; w.end -= late; } }
        t.start = t.legs.get(0).start; t.end = t.legs.get(t.legs.size() - 1).end;
        return t;
    }
    /** Yalnızca yürüyüş yolu. */
    private static Route one(String key, JSONObject y, double a, double b, Place to, double m) throws JSONException {
        long now = System.currentTimeMillis();
        Route r = route(new JSONArray().put(new JSONObject().put("mode", "WALK").put("distance", m).put("startTime", iso(now)).put("endTime", iso(now + (long) (m / 65 * 60000)))
                .put("from", new JSONObject().put("name", "").put("lat", a).put("lon", b)).put("to", new JSONObject().put("name", to.ad).put("lat", to.lat).put("lon", to.lng)).put(key, y)), to.ad);
        r.title = key.equals("kendi") ? y.optString("ad") : ""; return r;
    }
    /** Yürüyerek gidiş seçenekleri: önce kendi yolları, sonra haritadan; az dönüşlü olan önce. */
    static List<Route> walks(Context x, double a, double b, Place to) throws Exception {
        List<Route> r = new ArrayList<>(), n = new ArrayList<>();
        for (JSONObject o : own(x, a, b, to.kod, to.lat, to.lng)) r.add(one("kendi", o, a, b, to, Track.length(pts(o))));
        try { for (JSONObject y : valhalla(x, a, b, to.lat, to.lng, true)) n.add(one("yaya", y, a, b, to, y.getDouble("length") * 1000)); } catch (Exception e) { if (r.isEmpty()) throw e; }
        double min = Double.MAX_VALUE; for (Route q : n) min = Math.min(min, q.walk()); Set<String> seen = new HashSet<>(); int k = 0; double top = 0;
        for (Route q : n) {   // aynı sokaklardan geçen yollar bir kez gösterilir
            double w = q.legs.get(0).guide(null).effort(); if (k == 0) top = w;
            if (k > 0 && (w > top * 1.25 || q.walk() > min * 1.35 + 80) || !seen.add(q.legs.get(0).outline().replaceAll("[\\d,.]+ (kilo)?metre", ""))) continue;
            r.add(q); if (++k == 3) break;
        }
        return r;
    }
    static Route path(JSONObject o, boolean back) throws JSONException {
        List<double[]> p = pts(o); if (back) Collections.reverse(p); double[] f = p.get(0), e = p.get(p.size() - 1); Place to = new Place(); to.ad = back ? o.optString("ad") + " yolunun başı" : o.optString("durak").isEmpty() ? o.optString("ad") + " yolunun sonu" : o.optString("durak") + " durağı"; to.lat = e[0]; to.lng = e[1];
        return one("kendi", new JSONObject().put("ad", o.optString("ad")).put("yan", back ? "" : o.optString("yan")).put("pts", json(p)), f[0], f[1], to, Track.length(p));
    }
    static Leg walk(Context x, double a, double b, double c, double d, String ad, boolean stop) throws Exception {
        Place p = new Place(); p.ad = ad; p.lat = c; p.lng = d; Route r = one("yaya", valhalla(x, a, b, c, d, true).get(0), a, b, p, 0);
        Leg l = route(addSpots(x, r.raw), ad).legs.get(0); l.to = ad; l.stopLike = stop; return l;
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
