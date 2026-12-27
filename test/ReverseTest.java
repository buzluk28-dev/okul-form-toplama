import tr.buzluk.seslidurak.*; import java.util.*; import java.nio.file.*;
/** Gerçek 266 ve 487 duraklarıyla dönüş denemesi. */
public class ReverseTest { public static void main(String[] z) throws Exception {
  Map<String,List<Stop>> h=new HashMap<>(); List<Stop> c=null;
  for(String s:Files.readAllLines(Paths.get(z[0]))){ if(s.startsWith("HAT")){h.put(s.split(" ")[1],c=new ArrayList<>());continue;} String[] p=s.split("\\|",-1); if(p.length<4)continue; String[] q=p[3].split(","); boolean v=q.length==2; c.add(new Stop(Integer.parseInt(p[0]),p[1],Names.speak(p[2]),v?Double.parseDouble(q[0]):Double.NaN,v?Double.parseDouble(q[1]):Double.NaN)); }
  List<Stop> a=h.get("266"),b=h.get("487"); int bad=0,all=0,none=0; Random r=new Random(5); List<String> show=new ArrayList<>(); int turn=0;
  for(int i=0;i<b.size();i++) if(i<b.size()-1&&TripEngine.dist(b.get(i).lat,b.get(i).lng,b.get(0).lat,b.get(0).lng)>TripEngine.dist(b.get(turn).lat,b.get(turn).lng,b.get(0).lat,b.get(0).lng)) turn=i;
  System.out.println("487 dönüş yeri "+b.get(turn).sira+" "+b.get(turn).ad);
  for(int yon=0;yon<2;yon++) for(int t=0;t<3000;t++){ int ab=r.nextInt(30), ai=31+r.nextInt(8); // Bağlum'dan merkeze
    // 266'dan inilen yere yakın, Çubuk yönündeki 487 durağı
    int bb=-1; for(int k=turn;k<b.size()-8;k++) if(bb<0||TripEngine.dist(b.get(k).lat,b.get(k).lng,a.get(ai).lat,a.get(ai).lng)<TripEngine.dist(b.get(bb).lat,b.get(bb).lng,a.get(ai).lat,a.get(ai).lng)) bb=k;
    if(!(TripEngine.dist(b.get(bb).lat,b.get(bb).lng,a.get(ai).lat,a.get(ai).lng)<500)) continue; int bi=bb+6+r.nextInt(b.size()-bb-6); if(!b.get(bi).hasPos()) continue;
    List<List<Stop>> L=Arrays.asList(a,b); List<int[]> T=Arrays.asList(new int[]{ab,ai},new int[]{bb,bi}), R=Reverse.find(L,T); all++;
    if(R==null){none++; if(none<6)System.out.println("yok: "+a.get(ab).ad+" "+b.get(bi).ad);continue;}
    if(yon==1){ L=Arrays.asList(b,a); T=R; R=Reverse.find(L,T); if(R==null){none++;continue;} Collections.reverse(L); }
    List<Stop> l1=yon==0?b:a,l2=yon==0?a:b; int[] x=R.get(0),y=R.get(1); Stop bin=l1.get(x[0]),ak=l1.get(x[1]),ab2=l2.get(y[0]),son=l2.get(y[1]); Stop B0=yon==0?b.get(bi):a.get(T.get(1)[1]), S0=yon==0?a.get(ab):b.get(T.get(0)[0]);
    double g1=TripEngine.dist(bin.lat,bin.lng,B0.lat,B0.lng),g2=TripEngine.dist(ak.lat,ak.lng,ab2.lat,ab2.lng),g3=TripEngine.dist(son.lat,son.lng,S0.lat,S0.lng); int n0=yon==0?(bi-bb):0,n1=x[1]-x[0];
    String m=(yon==0?"487 ":"266 ")+bin.sira+" "+bin.ad+" > "+ak.sira+" "+ak.ad+" | "+Math.round(g2)+" m | "+ab2.sira+" "+ab2.ad+" > "+son.sira+" "+son.ad+"  (biniş farkı "+Math.round(g1)+", son fark "+Math.round(g3)+", durak "+n0+"/"+n1+")";
    if(t<4) System.out.println("Gidiş "+a.get(ab).ad+" > "+a.get(ai).ad+", "+b.get(bb).ad+" > "+b.get(bi).ad+"\n   dönüş "+m);
    if(g1>500||g2>500||g3>500||yon==0&&n1>n0*1.6+8){bad++; if(bad<12)System.out.println("KÖTÜ "+a.get(ab).ad+" > "+b.get(bi).ad+": "+m);} }
  System.out.println(all+" deneme, kötü "+bad+", bulunamayan "+none); } }
