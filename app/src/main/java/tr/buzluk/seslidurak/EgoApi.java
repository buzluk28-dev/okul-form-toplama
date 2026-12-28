package tr.buzluk.seslidurak;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.util.*;

/** Durakları EGO'nun sunucusundan alır ve telefona kaydeder. Resmi bir geliştirici hizmeti değildir. */
final class EgoApi {
    interface Progress { void at(int done, int total); }
    private static final String BASE = "https://egocptsrvand.ego.gov.tr/hibrit/action.asp?FNC=";

    private static File file(Context c, String hat) {
        return new File(c.getFilesDir(), "hat_" + hat.replaceAll("[^0-9A-Za-z-]", "_") + ".json");
    }

    /** Bütün hatlar: {kod, okunacak satır}. İlk seferde EGO'dan alınır, telefonda saklanır. */
    static List<String[]> lines(Context c, boolean fresh) throws Exception {
        File f = new File(c.getFilesDir(), "hatlar.json"); JSONArray t = null;
        if (!fresh && f.exists()) try (InputStream in = new FileInputStream(f)) { t = new JSONArray(new String(all(in), StandardCharsets.UTF_8)); } catch (Exception ignored) { }
        if (t == null || t.length() == 0) {
            JSONArray q = table("HatAra&QUERY="); t = new JSONArray();
            for (int i = 0; i < q.length(); i++) { JSONObject o = q.getJSONObject(i); t.put(new JSONArray().put(o.optString("kod").trim()).put(o.optString("ad").trim()).put(o.optString("tur"))); }
            if (t.length() == 0) throw new IOException("Hat listesi boş geldi");
            try (OutputStream o = new FileOutputStream(f)) { o.write(t.toString().getBytes(StandardCharsets.UTF_8)); }
        }
        List<String[]> r = new ArrayList<>();
        for (int i = 0; i < t.length(); i++) { JSONArray o = t.getJSONArray(i); r.add(new String[]{o.getString(0), Names.line(o.getString(0), o.getString(1), o.getString(2))}); }
        r.sort((a, b) -> { int x = head(a[0]), y = head(b[0]); return x != y ? Integer.compare(x, y) : a[0].length() != b[0].length() ? Integer.compare(a[0].length(), b[0].length()) : a[0].compareTo(b[0]); });
        return r;
    }
    /** Raylı hatlar en sona gelir. */
    private static int head(String k) { java.util.regex.Matcher m = java.util.regex.Pattern.compile("^\\d+").matcher(k); return m.find() ? Integer.parseInt(m.group()) : 100000 + k.charAt(0); }
    static boolean has(Context c, String hat) { return file(c, hat).exists(); }

    static List<Stop> cached(Context c, String hat) { return load(c, hat, true); }

    private static List<Stop> load(Context c, String hat, boolean fixed) {
        try (InputStream in = new FileInputStream(file(c, hat))) {
            JSONArray a = new JSONArray(new String(all(in), StandardCharsets.UTF_8));
            List<Stop> r = new ArrayList<>();
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.getJSONObject(i);
                r.add(new Stop(o.getInt("s"), o.getString("k"), o.getString("a"), o.optDouble("y", Double.NaN), o.optDouble("x", Double.NaN)));
                r.get(i).dk = o.optInt("d", -1);
                for (int g = 0; g < 3; g++) if (o.has("t" + g)) r.get(i).saat[g] = o.getString("t" + g);
            }
            if (fixed) applyFixes(c, r);
            return r.isEmpty() ? null : r;
        } catch (Exception e) { return null; }
    }

    static List<Stop> download(Context c, String hat, Progress p) throws Exception {
        JSONArray t = table("DuraklardanGecisSaatleri&HAT=" + URLEncoder.encode(hat, "UTF-8"));
        TreeMap<Integer, Stop> map = new TreeMap<>();
        for (int i = 0; i < t.length(); i++) {
            JSONObject o = t.getJSONObject(i);
            int sira = Integer.parseInt(o.getString("sira").trim());
            if (!map.containsKey(sira))
            {
                Stop s = new Stop(sira, o.getString("kod").trim(), Names.speak(o.getString("ad")), Double.NaN, Double.NaN);
                java.util.regex.Matcher m = java.util.regex.Pattern.compile("(\\d{1,2}):(\\d{2})").matcher(o.optString("saat"));
                if (m.find()) s.dk = Integer.parseInt(m.group(1)) * 60 + Integer.parseInt(m.group(2));
                s.saat[day()] = clean(o.optString("saat"));
                map.put(sira, s);
            }
        }
        if (map.isEmpty()) throw new IOException("Bu numarayla bir hat bulunamadı: " + hat);
        List<Stop> list = new ArrayList<>(map.values());

        // Bir durağın konumu alınır, çevresindeki duraklar tek istekte doldurulur: sunucuya az yük biner.
        Map<String, double[]> pos = new HashMap<>();
        for (int i = 0; i < list.size(); i++) {
            Stop s = list.get(i);
            if (!pos.containsKey(s.kod)) {
                JSONArray one = table("Durak&KOD=" + s.kod);
                if (one.length() > 0) put(pos, one.getJSONObject(0));
                double[] q = pos.get(s.kod);
                if (q != null) {
                    try {
                        JSONArray near = table("YakinDuraklar&LAT=" + q[0] + "&LNG=" + q[1] + "&MSF=1000");
                        for (int j = 0; j < near.length(); j++) put(pos, near.getJSONObject(j));
                    } catch (IOException ignored) { /* duraklar tek tek alınmaya devam eder */ }
                }
            }
            double[] q = pos.get(s.kod);
            if (q != null) { s.lat = q[0]; s.lng = q[1]; }
            p.at(i + 1, list.size());
        }

        List<Stop> old = cached(c, hat);       // başka günlerin kayıtlı saatleri korunur
        if (old != null && old.size() == list.size()) for (int i = 0; i < list.size(); i++)
            for (int g = 0; g < 3; g++) if (list.get(i).saat[g] == null && old.get(i).kod.equals(list.get(i).kod)) list.get(i).saat[g] = old.get(i).saat[g];
        store(c, hat, list); stamp(c, hat);
        applyFixes(c, list);
        return list;
    }

    /** 0 hafta içi, 1 cumartesi, 2 pazar. Gece üçten öncesi önceki günün seferidir. */
    static int day() { Calendar k = Calendar.getInstance(TimeZone.getTimeZone("Europe/Istanbul")); k.add(Calendar.HOUR_OF_DAY, -3); int d = k.get(Calendar.DAY_OF_WEEK); return d == Calendar.SUNDAY ? 2 : d == Calendar.SATURDAY ? 1 : 0; }
    private static String clean(String s) { java.util.regex.Matcher m = java.util.regex.Pattern.compile("\\d{1,2}:\\d{2}").matcher(s); StringBuilder b = new StringBuilder(); while (m.find()) b.append(b.length() > 0 ? " " : "").append(m.group()); return b.toString(); }

    private static String today() { java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyyMMdd", Locale.US); f.setTimeZone(TimeZone.getTimeZone("Europe/Istanbul")); return f.format(new Date(System.currentTimeMillis() - 3 * 3600000L)); }
    /** Bu hattın saatleri bugün EGO'dan alındı mı? Tarife değişebildiği ve resmî tatilde farklı olduğu için her gün yenilenir. */
    static boolean freshTimes(Context c, String hat) { return today().equals(c.getSharedPreferences("saat", 0).getString(hat, "")); }
    private static void stamp(Context c, String hat) { c.getSharedPreferences("saat", 0).edit().putString(hat, today()).apply(); }

    /** Kayıtlı hattın bugünkü saatlerini tek istekle yeniler. EGO'da durak sırası değişmişse true döner. */
    static boolean refreshTimes(Context c, String hat) throws Exception {
        List<Stop> l = load(c, hat, false); if (l == null || freshTimes(c, hat)) return false;
        JSONArray t = table("DuraklardanGecisSaatleri&HAT=" + URLEncoder.encode(hat, "UTF-8")); if (t.length() == 0) return false; int n = 0; boolean other = false; Set<Integer> seen = new HashSet<>();
        Map<Integer, Stop> m = new HashMap<>(); for (Stop s : l) m.put(s.sira, s);
        for (int i = 0; i < t.length(); i++) {
            JSONObject o = t.getJSONObject(i); int sira = Integer.parseInt(o.getString("sira").trim()); if (!seen.add(sira)) continue; Stop s = m.get(sira);
            if (s != null && s.kod.equals(o.getString("kod").trim())) { s.saat[day()] = clean(o.optString("saat")); n++; } else other = true;
        }
        if (n > 0) { store(c, hat, l); if (!other) stamp(c, hat); }
        return other || seen.size() != l.size();
    }

    /** Telefondaki tarifeden bugünkü geçişler, günün dakikası; gece yarısından sonrası 1440 eklenmiş. Kayıt yoksa boş. */
    static List<Integer> saved(Context c, String hat, String kod) {
        TreeSet<Integer> r = new TreeSet<>(); List<Stop> l = load(c, hat, false);
        if (l != null) for (Stop s : l) if (s.kod.equals(kod) && s.saat[day()] != null) for (String x : s.saat[day()].split(" ")) {
            if (x.isEmpty()) continue; int p = x.indexOf(':'), v = Integer.parseInt(x.substring(0, p)) * 60 + Integer.parseInt(x.substring(p + 1)); r.add(v < 180 ? v + 1440 : v);
        }
        return new ArrayList<>(r);
    }
    /** "06:20 06:40" yazısını dakikaya çevirir, sıralar; gece yarısından sonrası sona gelir. */
    static List<Integer> minutes(String saat) {
        TreeSet<Integer> r = new TreeSet<>();
        if (saat != null) for (String x : saat.split(" ")) { int p = x.indexOf(':'); if (p < 0) continue; int v = Integer.parseInt(x.substring(0, p)) * 60 + Integer.parseInt(x.substring(p + 1)); r.add(v < 180 ? v + 1440 : v); }
        return new ArrayList<>(r);
    }
    /** Gidişte ve dönüşte aynı durak kullanılıyorsa EGO iki yönün saatlerini birlikte verir. */
    static boolean bothWays(List<Stop> l, int i, int day) { int n = minutes(l.get(0).saat[day]).size(); return n > 0 && minutes(l.get(i).saat[day]).size() > n * 1.4; }
    /** Dönüş seferinin saatleri ayrı verilen ilk durağı: ilk sefer saatinin bir önceki duraktan kopuk olduğu yer. Yoksa -1. */
    static int returnStart(List<Stop> l, int day) {
        List<Integer> a = null;
        for (int i = 0; i < l.size() - 3; i++) {
            List<Integer> b = minutes(l.get(i).saat[day]); if (b.isEmpty() || bothWays(l, i, day)) continue;
            if (a != null && i > l.size() / 5) { int d = b.get(0) - a.get(0); if (d < 0 || d > 20) return i; }
            a = b;
        }
        return -1;
    }
    static int nowMinute() { Calendar k = Calendar.getInstance(TimeZone.getTimeZone("Europe/Istanbul")); int v = k.get(Calendar.HOUR_OF_DAY) * 60 + k.get(Calendar.MINUTE); return v < 180 ? v + 1440 : v; }

    /** "Tarifeye göre sonraki 487: 16:32, 16:52." Kayıtlı saat yoksa boş yazı. hat null ise telefondaki bütün hatlar. */
    static String schedule(Context c, String hat, String kod) {
        List<String> lines = new ArrayList<>(); StringBuilder b = new StringBuilder();
        if (hat != null) lines.addAll(Arrays.asList(hat.split(",")));
        else { String[] f = c.getFilesDir().list(); if (f != null) for (String x : f) if (x.startsWith("hat_") && x.endsWith(".json")) lines.add(x.substring(4, x.length() - 5)); }
        for (String h : lines) {
            List<Integer> t = saved(c, h, kod); if (t.isEmpty()) continue;
            StringBuilder q = new StringBuilder(); int n = 0;
            for (int v : t) if (v >= nowMinute() && n++ < 3) q.append(n > 1 ? ", " : "").append(String.format(Locale.US, "%02d:%02d", v / 60 % 24, v % 60));
            b.append(b.length() > 0 ? " " : "").append(n == 0 ? "Tarifeye göre bugün başka " + h + " seferi yok." : "Tarifeye göre sonraki " + h + ": " + q + ".");
        }
        return b.toString();
    }

    /** Arızanın kimde olduğunu söyler. */
    static String why(Context c) {
        try {
            android.net.ConnectivityManager m = (android.net.ConnectivityManager) c.getSystemService(Context.CONNECTIVITY_SERVICE);
            android.net.NetworkCapabilities n = m.getNetworkCapabilities(m.getActiveNetwork());
            if (n == null || !n.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED)) return "Telefonunuzun internet bağlantısı yok.";
        } catch (RuntimeException ignored) { }
        return "EGO'nun sunucusu şu anda yanıt vermiyor. Sorun telefonunuzda değil.";
    }

    private static synchronized void store(Context c, String hat, List<Stop> list) throws Exception {
        JSONArray a = new JSONArray();
        for (Stop s : list) {
            JSONObject o = new JSONObject().put("s", s.sira).put("k", s.kod).put("a", s.ad).put("d", s.dk);
            if (s.hasPos()) o.put("y", s.lat).put("x", s.lng);
            for (int g = 0; g < 3; g++) if (s.saat[g] != null) o.put("t" + g, s.saat[g]);
            a.put(o);
        }
        File tmp = new File(c.getFilesDir(), "indirilen.tmp");
        try (OutputStream o = new FileOutputStream(tmp)) { o.write(a.toString().getBytes(StandardCharsets.UTF_8)); }
        if (!tmp.renameTo(file(c, hat))) throw new IOException("Duraklar telefona kaydedilemedi.");
    }

    // --- Kullanıcının düzelttiği durak konumları ---
    static JSONObject fixes(Context c) {
        try { return new JSONObject(c.getSharedPreferences("ayar", 0).getString("duzelt", "{}")); } catch (Exception e) { return new JSONObject(); }
    }
    static void fix(Context c, String kod, double lat, double lng) throws Exception {
        JSONObject o = fixes(c).put(kod, new JSONArray().put(lat).put(lng));
        c.getSharedPreferences("ayar", 0).edit().putString("duzelt", o.toString()).apply();
    }
    private static void applyFixes(Context c, List<Stop> l) {
        JSONObject o = fixes(c);
        for (Stop s : l) {
            JSONArray a = o.optJSONArray(s.kod);
            if (a != null) { s.lat = a.optDouble(0); s.lng = a.optDouble(1); }
        }
    }

    /** Hattın bugün bu duraktan resmi geçiş saatleri, günün dakikası. Gece yarısından sonrası 1440 eklenerek verilir. */
    static List<Integer> times(String hat, String kod) throws Exception {
        JSONArray t = table("DuraktanGecisSaatleri&HAT=" + URLEncoder.encode(hat, "UTF-8") + "&DURAK=" + kod); TreeSet<Integer> r = new TreeSet<>();
        for (int i = 0; i < t.length(); i++) { JSONObject o = t.getJSONObject(i); int v = (int) (num(o, "saat") * 60 + num(o, "dakika")); r.add(v < 180 ? v + 1440 : v); }
        return new ArrayList<>(r);
    }
    /** Noktaya yakın duraklar, yakından uzağa: {kod, metre}. */
    static List<Object[]> near(double lat, double lng, int m) throws Exception {
        JSONArray t = table("YakinDuraklar&LAT=" + lat + "&LNG=" + lng + "&MSF=" + m); List<Object[]> r = new ArrayList<>();
        for (int i = 0; i < t.length(); i++) { JSONObject o = t.getJSONObject(i); r.add(new Object[]{o.optString("kod").trim(), num(o, "msf")}); }
        return r;
    }

    /** Noktanın yakınındaki duraklar, adı ve hatlarıyla. */
    static List<Planner.Place> nearStops(double lat, double lng, int m) throws Exception {
        JSONArray t = table("YakinDuraklar&LAT=" + lat + "&LNG=" + lng + "&MSF=" + m); List<Planner.Place> r = new ArrayList<>();
        for (int i = 0; i < t.length() && r.size() < 6; i++) { JSONObject o = t.getJSONObject(i); Planner.Place p = new Planner.Place(); p.kod = o.optString("kod").trim(); p.ad = Names.speak(o.optString("ad")); p.adres = Math.round(num(o, "msf")) + " metre, hatlar " + o.optString("hatlar"); p.lat = num(o, "lat"); p.lng = num(o, "lng"); r.add(p); }
        return r;
    }

    static List<Planner.Place> findStops(String q) throws Exception {
        JSONArray t = table("Duraklar&QUERY=" + URLEncoder.encode(q, "UTF-8")); List<Planner.Place> r = new ArrayList<>();
        for (int i = 0; i < t.length() && r.size() < 5; i++) {
            JSONObject o = t.getJSONObject(i); Planner.Place p = new Planner.Place(); p.kod = o.optString("kod").trim(); p.ad = Names.speak(o.optString("ad")) + " durağı"; p.adres = Names.speak(o.optString("konum"));
            p.lat = num(o, "lat"); p.lng = num(o, "lng"); if (!Double.isNaN(p.lat)) r.add(p);
        }
        return r;
    }

    // --- Canlı otobüsler ---
    static final class Bus {
        String hat, ad, arac, note;
        int sec = -1, stopsAway = -1;     // sec -1: durağı geçmiş ya da süresi bilinmiyor
        double lat = Double.NaN, lng = Double.NaN;
        long time;                        // konumun alındığı an
        boolean here;                     // EGO "Geldi" diyor: otobüs durakta
        final long asked = android.os.SystemClock.elapsedRealtime();
        boolean live() { return arac != null; }
        boolean coming() { return arac != null && sec >= 0; }
        boolean arrived() { return coming() && here; }
        boolean departs() { return !live() && note != null && note.startsWith("sonraki hareket"); }
        /** Sorgudan beri geçen süre düşülmüş kalan saniye. */
        int left() { return (int) Math.max(0, sec - (android.os.SystemClock.elapsedRealtime() - asked) / 1000); }
        int minutes() { return Math.max(1, (left() + 59) / 60); }
        boolean old() { return time > 0 && System.currentTimeMillis() - time > 180000; }
        String key() { return hat + "|" + (live() ? arac : departs() ? "sefer" : "not"); }
        String text() {
            if (!live()) return hat + ": " + note;
            if (!coming()) return hat + ": bu durağı geçti";
            if (here) return hat + ": şu anda durakta";
            if (left() <= 30) return hat + ": gelmek üzere";
            return hat + ": " + minutes() + " dakika" + (stopsAway > 0 ? ", " + stopsAway + " durak uzakta" : "")
                    + (old() ? ", konum bilgisi eski olabilir" : "");
        }
    }

    /** hat null ise duraktan geçen bütün hatlar. Gelenler önce, süreye göre sıralı. */
    static List<Bus> buses(String hat, String kod) throws Exception {
        String q = hat == null ? "Otobusler&DURAK=" + kod : "Otobus&HAT=" + URLEncoder.encode(hat, "UTF-8") + "&DURAK=" + kod;
        JSONArray t = table2("https://egocptsrvand.ego.gov.tr/hibrit/srv.asp?LAN=tr&FNC=" + q);
        java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("dd.MM.yyyy HH:mm:ss", Locale.US);
        f.setTimeZone(TimeZone.getTimeZone("Europe/Istanbul"));
        List<Bus> r = new ArrayList<>();
        for (int i = 0; i < t.length(); i++) {
            JSONObject o = t.getJSONObject(i); Bus b = new Bus();
            b.hat = o.optString("hat_kod", o.optString("hat_no")).trim(); b.ad = o.optString("hat_ad");
            String arac = o.optString("arac_no", "-").trim(), sure = o.optString("sure").trim();
            if (arac.isEmpty() || arac.equals("-")) {
                b.note = sure.replaceAll("\\s+", " ").replace(" / ", ", ").replace(" sa ", " saat ").replace(" dk ", " dakika ").replace(" sn ", " saniye ").toLowerCase(new Locale("tr", "TR"));
            } else {
                b.arac = arac; b.lat = num(o, "lat"); b.lng = num(o, "lng");
                int sec = (int) (Double.isNaN(num(o, "saniye")) ? -1 : num(o, "saniye"));
                b.here = sure.startsWith("Geldi");
                // "Gidiyor": otobüs duraktan ayrılıyor, artık yetişilemez.
                boolean gone = sec >= 999000 || sure.startsWith("Geçti") || sure.startsWith("Gidiyor") || "gecti".equals(o.optString("durum"));
                b.sec = gone ? -1 : sec;
                double x = num(o, "secili_durak_sira_no") - num(o, "durak_sira_no");
                if (!Double.isNaN(x) && x >= 0) b.stopsAway = (int) x;
                try { b.time = f.parse(o.optString("konum_tarihi")).getTime(); } catch (Exception ignored) { }
            }
            r.add(b);
        }
        r.sort(Comparator.comparingInt(b -> b.coming() ? b.sec : b.live() ? 2000000 : 1000000));
        return r;
    }
    private static double num(JSONObject o, String k) {
        try { return Double.parseDouble(o.optString(k).trim().replace(',', '.').replaceAll("[^0-9.-]", "")); } catch (Exception e) { return Double.NaN; }
    }

    private static void put(Map<String, double[]> m, JSONObject o) {
        try { m.put(o.getString("kod").trim(), new double[]{Double.parseDouble(o.getString("lat").trim()), Double.parseDouble(o.getString("lng").trim())}); }
        catch (Exception ignored) { /* konumu boş durak */ }
    }

    private static JSONArray table(String q) throws Exception { return table2(BASE + q); }

    /** Yanıt en geç yaklaşık 15 saniyede gelir ya da vazgeçilir; kullanıcı beklerken susulmaz. */
    private static JSONArray table2(String address) throws Exception {
        IOException last = null; URL url = new URL(address); int hops = 0;
        for (int i = 0; i < 2; i++) {
            long begin = android.os.SystemClock.elapsedRealtime();
            try {
                HttpURLConnection h = (HttpURLConnection) url.openConnection();
                h.setInstanceFollowRedirects(false);
                h.setConnectTimeout(8000); h.setReadTimeout(10000);
                h.setRequestProperty("User-Agent", "EgoSesliDurak/2.5 (Android)");
                try {
                    int code = h.getResponseCode();
                    if (code / 100 == 3 && h.getHeaderField("Location") != null && hops++ < 4) {
                        // Yalnızca EGO'nun kendi sunucusuna ve güvenli bağlantıyla yönlenilir.
                        URL to = new URL(url, h.getHeaderField("Location"));
                        if (!to.getHost().endsWith(".ego.gov.tr")) throw new IOException("Beklenmeyen yönlendirme");
                        url = new URL("https", to.getHost(), to.getFile()); i--; continue;
                    }
                    if (code != 200) throw new IOException("EGO sunucusu yanıt vermedi, kod " + code);
                    byte[] b; try (InputStream in = h.getInputStream()) { b = all(in); }
                    String s = decode(b).trim();
                    if (s.isEmpty()) return new JSONArray();
                    JSONArray t = new JSONObject(s).optJSONArray("table");
                    return t == null ? new JSONArray() : t;
                } finally { h.disconnect(); }
            } catch (IOException e) { last = e; if (android.os.SystemClock.elapsedRealtime() - begin > 6000) break; Thread.sleep(800); }
        }
        throw last;
    }

    private static String decode(byte[] b) {
        try {
            String s = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(b)).toString();
            return s.startsWith("\uFEFF") ? s.substring(1) : s;
        } catch (CharacterCodingException e) { return new String(b, Charset.forName("windows-1254")); }
    }

    private static byte[] all(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[8192]; int n;
        while ((n = in.read(b)) > 0) o.write(b, 0, n);
        return o.toByteArray();
    }
}
