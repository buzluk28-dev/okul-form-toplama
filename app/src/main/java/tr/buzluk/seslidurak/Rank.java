package tr.buzluk.seslidurak;

import java.util.*;

/** Arama sonuçlarından asıl yeri ayırır: durak, kapı, taksi, büfe gibi yan sonuçlar "diğer" olur. Android'e bağımlı değildir. */
public final class Rank {
    private Rank() {}
    public static final class C {
        public Object ref; public String ad, adres, tag = ""; public double lat, lng; public int src;   // 0 telefonun adres servisi, 1 OpenStreetMap, 2 EGO durağı
        public boolean main, stop, station, area; int miss, extra; List<String> tok;
        public C(Object ref, String ad, String adres, double lat, double lng, int src, String tag) { this.ref = ref; this.ad = ad; this.adres = adres; this.lat = lat; this.lng = lng; this.src = src; this.tag = tag == null ? "" : tag; }
        /** Listede okunan metin. */
        public String label() {
            String a = adres.replaceAll("\\b\\d{5}\\b ?", "").replaceAll(",? ?Türkiye$", "").replaceAll("^-$", "").trim(), k = station && !Names.fold(ad).contains("istasyon") ? " istasyonu" : "";
            if (Names.fold(a).startsWith(Names.fold(ad))) a = a.substring(Math.min(a.length(), ad.length())).replaceAll("^[ ,]+", "");
            return ad + k + (area ? ", semt" : "") + (a.isEmpty() ? "" : ", " + a);
        }
    }
    private static final Set<String> GENERIC = new HashSet<>(Arrays.asList("ankara", "cubuk", "akyurt", "kalecik", "altindag", "cankaya", "kecioren", "yenimahalle", "etimesgut", "sincan", "mamak", "pursaklar", "golbasi", "polatli", "avm", "alisveris", "merkezi", "universitesi", "ve", "duragi", "t", "c", "turkiye"));
    private static final Set<String> JUNK = new HashSet<>(Arrays.asList("railway=proposed", "railway=construction", "railway=stop", "railway=platform", "public_transport=platform", "public_transport=stop_position", "highway=motorway_junction", "highway=proposed", "information=board", "tourism=information", "highway=service", "highway=footway"));
    static List<String> tokens(String s) { List<String> r = new ArrayList<>(); for (String t : Names.fold(s).split("[^a-z0-9]+")) if (!t.isEmpty()) r.add(t); return r; }
    /** Çekim eki farkı sayılmaz: "adliye" ile "adliyesi" aynıdır. */
    private static boolean same(String a, String b) { if (a.equals(b)) return true; int n = Math.min(a.length(), b.length()); return n >= 4 && Math.abs(a.length() - b.length()) <= 3 && a.regionMatches(0, b, 0, n) || n >= 6 && a.regionMatches(0, b, 0, n - 1) && Math.abs(a.length() - b.length()) <= 2; }
    private static boolean has(List<String> l, String w) { for (String t : l) if (same(t, w)) return true; return false; }

    private static final Set<String> CITY = new HashSet<>(Arrays.asList(("adana adiyaman afyonkarahisar afyon agri aksaray amasya antalya ardahan artvin aydin balikesir bartin batman bayburt bilecik bingol bitlis bolu burdur bursa canakkale cankiri corum denizli diyarbakir duzce edirne elazig erzincan erzurum eskisehir gaziantep giresun gumushane hakkari hatay igdir isparta istanbul izmir kahramanmaras karabuk karaman kars kastamonu kayseri kilis kirikkale kirklareli kirsehir kocaeli konya kutahya malatya manisa mardin mersin mugla mus nevsehir nigde ordu osmaniye rize sakarya samsun sanliurfa siirt sinop sirnak sivas tekirdag tokat trabzon tunceli usak van yalova yozgat zonguldak").split(" ")));
    private static final Set<String> SKIP = new HashSet<>(Arrays.asList("ankara", "turkiye", "mahallesi", "mahalle", "mh", "sokak", "sokagi", "sok", "sk", "caddesi", "cadde", "cad", "cd", "bulvari", "no", "kat", "daire", "ve"));
    /** Sorguda adı geçen Ankara dışı il; yoksa boş. */
    public static String city(String q) { for (String t : tokens(q)) if (CITY.contains(t)) return t; return ""; }
    /** Sorgudan ili çıkarır; geriye bir şey kalmıyorsa olduğu gibi bırakır. */
    public static String without(String q, String city) { StringBuilder b = new StringBuilder(); for (String w : q.trim().split("\\s+")) if (!tokens(w).contains(city)) b.append(b.length() > 0 ? " " : "").append(w); return b.length() == 0 ? q : b.toString(); }
    public static boolean exact(C c) { return c.tok != null && c.miss == 0 && c.extra == 0; }
    public static boolean full(C c) { return c.tok != null && c.miss == 0; }
    /** Aranan sözcüklerin hepsi adda ya da adreste var mı? */
    public static boolean covers(String q, C c) { List<String> t = tokens(c.ad + " " + c.adres); for (String w : tokens(q)) if (w.length() > 1 && !w.matches("\\d.*") && !SKIP.contains(w) && !has(t, w)) return false; return true; }

    /** Asıl sonuçlar main olarak işaretlenir ve başa gelir. */
    public static List<C> rank(String q, List<C> in) {
        List<String> all = tokens(q), words = new ArrayList<>(); for (String w : all) if (!GENERIC.contains(w)) words.add(w); if (words.isEmpty()) words = all;
        boolean address = q.matches(".*\\d.*") || has(all, "sokak") || has(all, "caddesi") || has(all, "mahallesi") || has(all, "cad") || has(all, "sok") || has(all, "bulvari");
        List<C> l = new ArrayList<>();
        for (C c : in) {
            if (JUNK.contains(c.tag) || c.tag.startsWith("highway=") && !c.tag.equals("highway=bus_stop") && Names.fold(c.ad).contains("kavsa")) continue;
            c.stop = c.src == 2 || c.tag.equals("highway=bus_stop"); c.station = c.tag.equals("railway=station") || Names.fold(c.ad).contains("istasyonu") && c.stop; if (c.station) c.stop = false; c.area = c.tag.startsWith("place=");
            c.tok = tokens(c.ad); c.miss = 0; c.extra = 0; for (String w : words) if (!has(c.tok, w)) c.miss++;
            for (String t : c.tok) if (!GENERIC.contains(t) && !has(words, t)) c.extra++;
            // Sorguda ilçe ya da il geçiyorsa ad ya da adreste aranır.
            for (String w : all) if (GENERIC.contains(w) && !w.equals("ankara") && !has(c.tok, w) && !has(tokens(c.adres), w) && !words.contains(w)) c.miss++;
            l.add(c);
        }
        List<C> hit = new ArrayList<>(); for (C c : l) if (c.miss == 0 && !c.stop) hit.add(c);
        hit.sort(Comparator.comparingInt((C c) -> c.extra).thenComparingInt(c -> weight(c)));
        List<C> main = new ArrayList<>();
        for (C c : hit) {
            boolean part = false;
            for (C m : main) {
                double d = TripEngine.dist(m.lat, m.lng, c.lat, c.lng);
                // Aynı adlı ya da daha uzun adlı yakın sonuç, aynı yerin bir parçasıdır.
                if (m.station == c.station && (d < 120 || d < 900 && !c.tag.startsWith("highway=") || d < 1500 && m.tag.startsWith("highway=") && c.tag.startsWith("highway=") && Names.fold(m.ad).equals(Names.fold(c.ad)))) { part = true; break; }
            }
            if (!part) main.add(c);
        }
        if (address) { List<C> g = new ArrayList<>(); for (C c : l) if (c.src == 0 && !main.contains(c)) g.add(c); main.addAll(0, g.subList(0, Math.min(2, g.size()))); }
        int exact = 0; for (C m : main) if (m.extra == 0) exact++;
        // Birebir aynı adlı yer varsa benzer adlılar geri plana düşer.
        if (exact > 0 && !address) for (Iterator<C> i = main.iterator(); i.hasNext(); ) { C m = i.next(); if (m.extra > 0 && !near(m, main)) i.remove(); }
        if (has(all, "ankara") && !address) { boolean any = false; for (C m : main) any |= has(m.tok, "ankara"); if (any) main.removeIf(m -> !has(m.tok, "ankara")); }
        if (exact == 0) { C s = null; for (C c : l) if (c.stop && c.miss == 0 && (s == null || c.extra < s.extra)) s = c; if (s != null && (main.isEmpty() || s.extra == 0)) main.add(s.extra == 0 && !address ? 0 : main.size(), s); }
        if (main.isEmpty()) for (C c : l) if (c.src == 0) { main.add(c); break; }
        List<C> r = new ArrayList<>(main.subList(0, Math.min(4, main.size()))); for (C c : r) c.main = true;
        l.sort(Comparator.comparingInt(c -> c.miss));
        for (C c : l) { boolean dup = r.contains(c); for (C o : r) if (!dup && TripEngine.dist(o.lat, o.lng, c.lat, c.lng) < 40 && (o.stop == c.stop || Names.fold(o.ad).equals(Names.fold(c.ad)))) dup = true; if (!dup && r.size() < 20) r.add(c); }
        return r;
    }
    /** AŞTİ gibi istasyonla aynı adı taşıyan büyük yer kaybolmasın. */
    private static boolean near(C m, List<C> all) { boolean st = false; for (C o : all) if (o != m && o.extra == 0) { if (!o.station) return false; if (TripEngine.dist(o.lat, o.lng, m.lat, m.lng) < 700) st = true; } return st; }
    private static int weight(C c) {
        String t = c.tag; if (c.src == 0) return 0; if (t.startsWith("amenity=hospital") || t.startsWith("historic=") || t.startsWith("shop=mall") || t.startsWith("amenity=bus_station") || t.contains("train_station") || t.startsWith("amenity=school")) return 1;
        if (t.startsWith("place=")) return 2; if (t.startsWith("military=")) return 9; return t.startsWith("highway=") ? 6 : 4;
    }
}
