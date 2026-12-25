package tr.buzluk.seslidurak;

import java.io.*;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;
import java.util.zip.*;
import org.json.*;

/** Google'dan indirilen dosyalardaki ve paylaşılan bağlantılardaki yerleri okur. Android'e bağımlı değildir. */
public final class PlaceImport {
    private PlaceImport() {}
    public static final class Item {
        public String ad = "", adres = "", list = "";
        public double lat = Double.NaN, lng = Double.NaN;            // kesin konum
        public double nearLat = Double.NaN, nearLng = Double.NaN;    // yer kimliğinden çıkan kaba konum
        public boolean rough;                                        // konum adından bulundu
        public boolean known() { return !Double.isNaN(lat); }
    }

    /** Zip, json, csv ya da kml. Bozuk ya da ilgisiz dosyalar atlanır. */
    public static List<Item> read(InputStream in, String name) throws IOException {
        List<Item> all = new ArrayList<>(); BufferedInputStream b = new BufferedInputStream(in); b.mark(8); int p = b.read(), k = b.read(); b.reset();
        if (p == 'P' && k == 'K') {
            ZipInputStream z = new ZipInputStream(b); ZipEntry e; int n = 0;
            while ((e = z.getNextEntry()) != null && n++ < 20000) { String f = e.getName().toLowerCase(Locale.ROOT); if (!e.isDirectory() && (f.endsWith(".json") || f.endsWith(".geojson") || f.endsWith(".csv") || f.endsWith(".kml"))) try { parse(text(z), e.getName(), all); } catch (JSONException | IllegalArgumentException x) { /* başka dosya */ } }
        } else try { parse(text(b), name == null ? "" : name, all); } catch (JSONException x) { throw new IOException("Dosya okunamadı."); }
        // Aynı yer hem yıldızlı hem listede olabilir.
        List<Item> r = new ArrayList<>();
        for (Item i : all) {
            i.ad = i.ad.trim(); if (i.ad.isEmpty()) i.ad = i.adres.trim(); if (i.ad.isEmpty()) { if (!i.known()) continue; i.ad = "Adsız yer"; }
            Item same = null; for (Item o : r) if (Names.fold(o.ad).equals(Names.fold(i.ad)) && (!o.known() || !i.known() || TripEngine.dist(o.lat, o.lng, i.lat, i.lng) < 100)) { same = o; break; }
            if (same == null) r.add(i); else if (!same.known() && i.known()) { same.lat = i.lat; same.lng = i.lng; }
        }
        return r;
    }
    private static String text(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[16384]; int n;
        while ((n = in.read(b)) > 0) { o.write(b, 0, n); if (o.size() > 25_000_000) throw new IOException("Dosya çok büyük."); }
        String s = new String(o.toByteArray(), StandardCharsets.UTF_8); return s.startsWith("\uFEFF") ? s.substring(1) : s;
    }
    private static void parse(String s, String file, List<Item> r) throws JSONException {
        String t = s.trim(), base = file.substring(file.lastIndexOf('/') + 1).replaceAll("\\.[^.]*$", "");
        if (t.startsWith("{")) json(new JSONObject(t), r); else if (t.startsWith("<")) kml(t, r); else if (t.contains("http") && !t.startsWith("[")) csv(t, base, r);
    }

    private static String str(JSONObject o, String... keys) { if (o != null) for (String k : keys) { String v = o.isNull(k) ? "" : o.optString(k); if (!v.trim().isEmpty()) return v.trim(); } return ""; }
    private static void json(JSONObject o, List<Item> r) {
        JSONArray f = o.optJSONArray("features"); if (f == null) return;
        for (int i = 0; i < f.length(); i++) {
            JSONObject x = f.optJSONObject(i); if (x == null) continue; JSONObject g = x.optJSONObject("geometry"), p = x.optJSONObject("properties"); if (p == null) p = new JSONObject();
            // Yorumlar dosyası da aynı biçimdedir; yorum yazılan yer kayıtlı yer değildir.
            if (p.has("five_star_rating_published") || p.has("review_text_published") || p.has("Star Rating")) continue;
            JSONObject l = p.optJSONObject("location"); if (l == null) l = p.optJSONObject("Location"); Item n = new Item(); n.ad = str(p, "name", "Title", "title"); if (n.ad.isEmpty()) n.ad = str(l, "name", "Business Name");
            n.adres = str(p, "address"); if (n.adres.isEmpty()) n.adres = str(l, "address", "Address");
            link(str(p, "google_maps_url", "Google Maps URL", "url"), n);
            JSONArray c = g == null ? null : g.optJSONArray("coordinates"); if (c != null && "Point".equals(g.optString("type", "Point"))) set(n, c.optDouble(1), c.optDouble(0));
            if (!n.ad.isEmpty() || !n.adres.isEmpty() || n.known()) r.add(n);
        }
    }
    private static boolean set(Item n, double la, double ln) {
        if (Double.isNaN(la) || Double.isNaN(ln) || Math.abs(la) > 90 || Math.abs(ln) > 180 || Math.abs(la) < 0.01 && Math.abs(ln) < 0.01) return false;
        n.lat = la; n.lng = ln; return true;
    }

    private static String unxml(String s) {
        Matcher c = Pattern.compile("(?s)<!\\[CDATA\\[(.*?)]]>").matcher(s); if (c.find()) return c.group(1).trim();
        return s.replaceAll("<[^>]+>", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&apos;", "'").replace("&#39;", "'").replace("&amp;", "&").trim();
    }
    private static void kml(String s, List<Item> r) {
        Matcher m = Pattern.compile("(?s)<Placemark\\b.*?</Placemark>").matcher(s);
        while (m.find()) {
            Matcher c = Pattern.compile("(?s)<Point\\b.*?<coordinates>\\s*([-\\d.eE]+)\\s*,\\s*([-\\d.eE]+)").matcher(m.group()), n = Pattern.compile("(?s)<name>(.*?)</name>").matcher(m.group());
            if (!c.find()) continue; Item i = new Item(); if (n.find()) i.ad = unxml(n.group(1)); if (set(i, Double.parseDouble(c.group(2)), Double.parseDouble(c.group(1)))) r.add(i);
        }
    }

    /** Başlıklar dile göre değişir; ad ilk sütunda, bağlantı "http" ile başlayan sütundadır. */
    private static void csv(String s, String list, List<Item> r) {
        for (List<String> row : rows(s)) {
            String u = null; for (String c : row) if (c.startsWith("http")) { u = c; break; }
            if (u == null || !u.matches("(?i)https?://([a-z.]*google\\.[a-z.]+/(maps|.*[?&]cid=)|maps\\.google\\.|goo\\.gl/maps|maps\\.app\\.goo\\.gl).*")) continue;
            Item i = new Item(); i.list = list; link(u, i); String t = row.get(0).trim(); if (!t.isEmpty() && !t.startsWith("http")) i.ad = t; if (!i.ad.isEmpty() || i.known()) r.add(i);
        }
    }
    static List<List<String>> rows(String s) {
        List<List<String>> r = new ArrayList<>(); List<String> row = new ArrayList<>(); StringBuilder b = new StringBuilder(); boolean q = false;
        for (int i = 0; i <= s.length(); i++) {
            char c = i < s.length() ? s.charAt(i) : '\n';
            if (q && i < s.length()) { if (c == '"') { if (i + 1 < s.length() && s.charAt(i + 1) == '"') { b.append('"'); i++; } else q = false; } else b.append(c); }
            else if (c == '"') q = true; else if (c == ',') { row.add(b.toString()); b.setLength(0); }
            else if (c == '\n') { row.add(b.toString()); b.setLength(0); if (row.size() > 1 || !row.get(0).isEmpty()) r.add(row); row = new ArrayList<>(); }
            else if (c != '\r') b.append(c);
        }
        return r;
    }

    /** Bağlantıdaki ad, konum ve yer kimliği. */
    public static void link(String u, Item n) {
        if (u == null || u.isEmpty()) return;
        String d; try { d = URLDecoder.decode(u.replaceAll("%(?![0-9a-fA-F]{2})", "%25"), "UTF-8"); } catch (UnsupportedEncodingException | IllegalArgumentException e) { d = u; }
        String num = "\\s*(-?\\d{1,3}\\.\\d+)\\s*,\\s*(-?\\d{1,3}\\.\\d+)";
        // Önce yerin kendi konumu; "@" ekranın ortasıdır, en sona kalır.
        for (String p : new String[]{"!3d(-?\\d+\\.\\d+)!4d(-?\\d+\\.\\d+)", "/(?:search|place|dir)/+" + num, "[?&](?:q|query|ll|destination)=(?:loc:)?" + num}) { Matcher m = Pattern.compile(p).matcher(d); if (m.find() && set(n, Double.parseDouble(m.group(1)), Double.parseDouble(m.group(2)))) break; }
        Matcher f = Pattern.compile("0x([0-9a-fA-F]{1,16}):0x[0-9a-fA-F]+").matcher(d);
        if (f.find()) { double[] c = cell(Long.parseUnsignedLong(f.group(1), 16)); if (c != null) { n.nearLat = c[0]; n.nearLng = c[1]; } }
        else { Matcher a = Pattern.compile("@(-?\\d+\\.\\d+),(-?\\d+\\.\\d+)").matcher(d); if (a.find()) { n.nearLat = Double.parseDouble(a.group(1)); n.nearLng = Double.parseDouble(a.group(2)); } }
        String t = ""; Matcher p = Pattern.compile("/place/([^/@]+)").matcher(u), q = Pattern.compile("[?&](?:q|query)=([^&]+)").matcher(u); if (p.find()) t = p.group(1); else if (q.find()) t = q.group(1);
        try { t = URLDecoder.decode(t, "UTF-8").trim(); } catch (UnsupportedEncodingException | IllegalArgumentException e) { t = ""; }
        if (t.isEmpty() || t.matches("(loc:)?[-+\\d., ]+") || t.matches("[-\\d.,°'\" NSEWKDGB]+")) return;
        int k = t.indexOf(','); if (n.ad.isEmpty()) n.ad = k > 0 ? t.substring(0, k).trim() : t; if (n.adres.isEmpty() && k > 0) n.adres = t.substring(k + 1).trim();
    }

    /** Google yer kimliğinin ilk yarısı bir S2 hücresidir; yerin çevresini gösterir. */
    static double[] cell(long c) {
        if (c == 0) return null; int face = (int) (c >>> 61); if (face > 5) return null;
        int[][] kp = {{0, 1, 3, 2}, {0, 2, 3, 1}, {3, 2, 0, 1}, {3, 1, 0, 2}}; int[] ko = {1, 0, 0, 3};
        int o = face & 1, level = 30 - Long.numberOfTrailingZeros(c) / 2; long i = 0, j = 0;
        for (int k = 0; k < level; k++) { int pos = (int) (c >>> (59 - 2 * k)) & 3, ij = kp[o][pos]; i = i * 2 + (ij >> 1); j = j * 2 + (ij & 1); o ^= ko[pos]; }
        double n = Math.pow(2, level), u = uv((i + .5) / n), v = uv((j + .5) / n); double[][] x = {{1, u, v}, {-u, 1, v}, {-u, -v, 1}, {-1, -v, -u}, {v, -1, -u}, {v, u, -1}}; double[] a = x[face];
        return new double[]{Math.toDegrees(Math.atan2(a[2], Math.hypot(a[0], a[1]))), Math.toDegrees(Math.atan2(a[1], a[0]))};
    }
    private static double uv(double s) { return s >= .5 ? (4 * s * s - 1) / 3 : (1 - 4 * (1 - s) * (1 - s)) / 3; }

    /** Haritalar'ın paylaştığı metin: ad, adres ve bağlantı ayrı satırlardadır. */
    public static Item shared(String text) {
        Item n = new Item(); List<String> l = new ArrayList<>();
        for (String x : text.split("\n")) { x = x.replaceAll("https?://\\S+", "").trim(); if (!x.isEmpty()) l.add(x); }
        if (!l.isEmpty()) { n.ad = l.get(0); if (l.size() > 1) n.adres = String.join(", ", l.subList(1, l.size())); }
        return n;
    }
    public static String url(String text) { Matcher m = Pattern.compile("(https?://\\S+|geo:\\S+)").matcher(text); return m.find() ? m.group(1) : ""; }
    /** Yalnızca Google'ın kendi adresleri açılır. */
    public static boolean google(String u) { return u.matches("(?i)https?://(maps\\.app\\.goo\\.gl|goo\\.gl|g\\.co|(www\\.|maps\\.)?google\\.(com|com\\.tr))(:443)?([/?].*)?"); }
    public static boolean isShort(String u) { return u.matches("(?i)https?://(maps\\.app\\.goo\\.gl|goo\\.gl|g\\.co)/.*"); }
    public static boolean isList(String u) { return u.contains("/placelists/") || u.contains("!11m") && !u.contains("/place/"); }
}
