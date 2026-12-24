package tr.buzluk.seslidurak;

/** Hat üzerindeki bir durak. */
public final class Stop {
    public final int sira;
    public final String kod;
    public final String ad;      // seslendirmeye uygun ad
    public int dk = -1;          // tarifede ilk seferin bu duraktan geçişi (günün dakikası), -1: bilinmiyor
    /** Bu duraktan geçiş saatleri; 0 hafta içi, 1 cumartesi, 2 pazar. Bilinmeyen gün null. */
    public final String[] saat = new String[3];
    public double lat = Double.NaN, lng = Double.NaN;

    public Stop(int sira, String kod, String ad, double lat, double lng) {
        this.sira = sira; this.kod = kod; this.ad = ad; this.lat = lat; this.lng = lng;
    }
    public boolean hasPos() {
        return !Double.isNaN(lat) && !Double.isNaN(lng) && lat > 35 && lat < 43 && lng > 25 && lng < 46;
    }
}
