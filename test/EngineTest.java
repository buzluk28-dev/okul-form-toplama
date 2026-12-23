import tr.buzluk.seslidurak.*;
import java.util.*;
public class EngineTest {
    static int fails=0;
    static void ok(boolean b,String m){ System.out.println((b?"GECTI ":"KALDI ")+m); if(!b) fails++; }
    // Çubuk'ta gidiş ve dönüş durakları (EGO konumları); aralarında ayrıca dönüş yolu var.
    static Object[][] D={
     {4,"KURBAN TEPE CD. DURAĞI",40.239363,33.025679},{5,"KÖPRÜBAŞI",40.238903,33.027844},{6,"ŞEHİR MÜZESİ",40.238875,33.031557},
     {7,"ESKİ ŞABANÖZÜ DURAĞI",40.237762,33.03264},{8,"ÇUBUK LİSESİ",40.235904,33.032783},{9,"ÇAYIRYOLU DURAĞI",40.231405,33.033397},{10,"HASTANE ACİL GİRİŞİ",40.229636,33.033582},
     {154,"HASTANE ACİL GİRİŞİ",40.229794,33.033927},{155,"ÇAYIRYOLU DURAĞI",40.231602,33.033671},{156,"ÇUBUK LİSESİ",40.235043,33.033166},{157,"ESKİ ŞABANÖZÜ DURAĞI",40.237908,33.03296},
     {158,"YAVUZ SELİM İLKÖĞRETİM OKULU",40.240933,33.032713},{159,"GAZİEMİR CD.",40.243546,33.031462}};
    static List<Stop> seg(int a,int b){List<Stop> r=new ArrayList<>();for(int i=a;i<=b;i++)r.add(new Stop((Integer)D[i][0],"",Names.speak((String)D[i][1]),(Double)D[i][2],(Double)D[i][3]));return r;}
    static List<String> drive(int a,int b,int endAt,double noise,int gapFrom,int gapTo,boolean show){
        List<String> ev=new ArrayList<>(); TripEngine e=new TripEngine(seg(a,b),(k,t)->{ev.add(k+": "+t);if(show)System.out.println("   "+k+": "+t);});
        Random r=new Random(7); long t=0;
        for(int i=a;i<endAt;i++){double la=(Double)D[i][2],lo=(Double)D[i][3],lb=(Double)D[i+1][2],lc=(Double)D[i+1][3];
          int n=(int)Math.max(2,TripEngine.dist(la,lo,lb,lc)/9);
          for(int k=0;k<=n;k++){t+=1000; if(i>=gapFrom&&i<gapTo)continue;
            e.onLocation(la+(lb-la)*k/n+r.nextGaussian()*noise/111000,lo+(lc-lo)*k/n+r.nextGaussian()*noise/85000,10,t);}}
        return ev;}
    static long c(List<String> l,String p){return l.stream().filter(x->x.startsWith(p)).count();}
    public static void main(String[] z){
        for(String s:new String[]{"GÜLBABA CD. 2.DURAK","ULUS 1.SK.","ÇUBUK TOKİ","KÜLTÜR VE TURİZM BAKANLIĞI","ÖSYM SINAV MERKEZİ","PURSAKLAR BEL.EK HİZMET BİNASI","ÇAĞDAŞ SK.","1001 GÜL PARKI","IĞDIR CD."})System.out.println("   "+s+" -> "+Names.speak(s));
        System.out.println("Yolculuk: Kurbantepe'den Hastane'ye");
        List<String> l=drive(0,6,6,0,-1,-1,true);
        ok(c(l,"ARRIVED")==1&&c(l,"NEXT_IS_EXIT")==1&&c(l,"NEAR_EXIT")==1,"inis uyarilari birer kez");
        ok(l.size()==8,"her durak bir kez soylendi, olay="+l.size());
        
        l=drive(0,6,6,12,-1,-1,false); ok(c(l,"ARRIVED")==1&&c(l,"MISSED")==0,"12 m sapmayla varis");
        l=drive(6,12,12,8,-1,-1,false); ok(c(l,"ARRIVED")==1,"donus yonu varis");
        l=drive(0,12,12,5,-1,-1,true); ok(c(l,"ARRIVED")==1&&l.size()==14&&c(l,"MISSED")==0,"gidis+donus: hicbir durak atlanmadi, olay="+l.size());
        int bad=0; for(int s=0;s<13;s++) for(int en=s+1;en<13;en++){ l=drive(s,en,en,6,-1,-1,false); if(c(l,"ARRIVED")!=1||c(l,"MISSED")!=0||!l.get(l.size()-1).startsWith("ARRIVED")){bad++;System.out.println("   sorun "+s+"-"+en+" "+l);} } ok(bad==0,"78 farkli binis-inis cifti");
        l=drive(0,6,6,5,2,4,false); ok(c(l,"ARRIVED")==1&&c(l,"NEXT_IS_EXIT")==1,"konum iki durak kesilince toparladi");
        // iniş durağı 120 m kaçırılırsa
        List<Stop> q=seg(0,4); q.get(4).lng+=0.0012; List<String> ev=new ArrayList<>(); TripEngine e=new TripEngine(q,(k,t)->ev.add(k+": "+t));
        long t=0; for(int i=0;i<6;i++)for(int k=0;k<40;k++)e.onLocation((Double)D[i][2]+((Double)D[i+1][2]-(Double)D[i][2])*k/40,(Double)D[i][3]+((Double)D[i+1][3]-(Double)D[i][3])*k/40,10,t+=1000);
        ok(c(ev,"NEAR_EXIT")==1&&c(ev,"MISSED")==1,"durak konumu yanlissa da uyardi: "+ev.get(ev.size()-1));
        System.out.println(fails==0?"TUMU GECTI":"HATA "+fails); System.exit(fails);
    }
}
