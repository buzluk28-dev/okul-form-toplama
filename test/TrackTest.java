import tr.buzluk.seslidurak.*; import java.util.*;
public class TrackTest { public static void main(String[] z){ int bad=0;
  // Evden çık, 130 m düz, sola dön, 120 m; durak solda. Gürültülü GPS.
  for(int seed=0;seed<400;seed++){ Random r=new Random(seed); double k=Math.cos(Math.toRadians(40.24)); List<double[]> raw=new ArrayList<>(); double nx=0,ny=0;
    double[][] c={{0,0},{130,0},{130,120}}; for(int s=0;s<6;s++)raw.add(new double[]{40.24+r.nextGaussian()*2/111195,33.03+r.nextGaussian()*2/111195/k,8});
    for(int i=1;i<c.length;i++){double L=Math.hypot(c[i][0]-c[i-1][0],c[i][1]-c[i-1][1]);for(double d=0;d<L;d+=1.1){nx=nx*.9+r.nextGaussian()*1.3;ny=ny*.9+r.nextGaussian()*1.3;double x=c[i-1][0]+(c[i][0]-c[i-1][0])*d/L+nx,y=c[i-1][1]+(c[i][1]-c[i-1][1])*d/L+ny;raw.add(new double[]{40.24+y/111195,33.03+x/111195/k,8});}}
    for(int s=0;s<8;s++)raw.add(new double[]{40.24+(120+r.nextGaussian())/111195,33.03+(130+r.nextGaussian())/111195/k,8});
    List<double[]> p=Track.clean(raw); double m=Track.length(p); WalkGuide g=new WalkGuide(p,new ArrayList<>(),null); String side=Track.side(p,40.24+122/111195.0,33.03+121/111195.0/k);
    if(seed<2)System.out.println(p.size()+" nokta "+Math.round(m)+" m: "+g.outline()+" yan "+side);
    if(m<230||m>275||g.realTurns()!=1||!side.equals("sol")||!g.outline().contains("ola dönün")){bad++;if(bad<9)System.out.println("sorun "+seed+" "+Math.round(m)+" "+g.realTurns()+" "+side+" "+g.outline());} }
  // Gerçek köşeler kaybolmamalı: 60 m, sağa 30 m, sola 70 m, sola 50 m
  int kayip=0; for(int seed=0;seed<400;seed++){ Random r=new Random(seed); double k=Math.cos(Math.toRadians(40.24)); List<double[]> raw=new ArrayList<>(); double nx=0,ny=0; double[][] c={{0,0},{60,0},{60,-30},{130,-30},{130,20}};
    for(int i=1;i<c.length;i++){double L=Math.hypot(c[i][0]-c[i-1][0],c[i][1]-c[i-1][1]);for(double d=0;d<L;d+=1.1){nx=nx*.9+r.nextGaussian()*1.3;ny=ny*.9+r.nextGaussian()*1.3;raw.add(new double[]{40.24+(c[i-1][1]+(c[i][1]-c[i-1][1])*d/L+ny)/111195,33.03+(c[i-1][0]+(c[i][0]-c[i-1][0])*d/L+nx)/111195/k,8});}}
    WalkGuide g=new WalkGuide(Track.clean(raw),new ArrayList<>(),null); if(g.realTurns()!=4&&g.realTurns()!=3||!g.outline().matches("(?s).*[Ss]ağa.*[Ss]ola.*[Ss]ola.*")){kayip++;if(kayip<4)System.out.println("sorun zigzag "+g.outline());} }
  System.out.println("L yolu hata "+bad+"/400, zigzag hata "+kayip+"/400"); if(bad<=8&&kayip<=20)bad=0;
  // Yavaş yürüyüş, telefon cepte ters duruyor: yanlış yön uyarısı olmamalı; geri yürüyünce olmalı.
  for(int geri=0;geri<2;geri++){ List<double[]> p=new ArrayList<>(); p.add(new double[]{40.24,33.03}); p.add(new double[]{40.2422,33.03}); List<String> dedi=new ArrayList<>();
    WalkGuide g=new WalkGuide(p,new ArrayList<>(),new WalkGuide.Listener(){public void say(String t,boolean u){dedi.add(t);}public void arrived(){}public void lostPath(){}});
    for(int t=0;t<150;t++){double y=geri==1&&t>70?56-(t-70)*.8:t*.8; g.onLocation(40.24+y/111195,33.03,8,180,t*1000L);}
    boolean w=dedi.toString().contains("Geri gidiyorsunuz"); if(w!=(geri==1)){bad++;System.out.println("sorun ters "+geri+" "+dedi);} else System.out.println("GECTI ters yon "+geri); }
  System.out.println(bad==0?"TUMU GECTI":"HATA "+bad); } }
