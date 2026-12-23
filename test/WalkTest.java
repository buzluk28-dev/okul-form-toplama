import tr.buzluk.seslidurak.*;
import java.util.*;
public class WalkTest {
    static final String G="_ulvkAqx|~}@`Dsp@??fMzB|DnApCnArDvA??_@cLQoS??sGiC??{AoPmBsY??fGW??[gb@]ep@??aCN??oA{_@??gAa\\Ao@B[P[PMbc@}E\\GJ]@]w@eO??xJw@??lWqB";
    public static void main(String[] z){
        List<double[]> p=WalkGuide.decode(G,6); System.out.println(p.size()+" nokta, son "+Arrays.toString(p.get(p.size()-1)));
        List<Object[]> st=new ArrayList<>(); st.add(new Object[]{0,"",false}); st.add(new Object[]{1,"Zafer Sokak",false}); st.add(new Object[]{6,"Horasan Sokak",false});
        int[] fails={0};
        for(int mode=0;mode<4;mode++){
            List<String> ev=new ArrayList<>(); boolean[] f=new boolean[2]; Random r=new Random(3);
            WalkGuide g=new WalkGuide(p,st,new WalkGuide.Listener(){public void say(String t,boolean u){ev.add((u?"! ":"  ")+t);}public void arrived(){f[0]=true;}public void lostPath(){f[1]=true;}});
            if(mode==0)System.out.println("uzunluk "+Math.round(g.length())+" donus "+g.turnCount());
            long t=0; double noise=mode==1?6:0;
            outer: for(int i=1;i<p.size();i++){double[] a=p.get(i-1),b=p.get(i);double d=TripEngine.dist(a[0],a[1],b[0],b[1]);int n=(int)Math.max(1,d/1.2);double h=TripEngine.bearing(a[0],a[1],b[0],b[1]);
                for(int k=0;k<n;k++){t+=1000; double la=a[0]+(b[0]-a[0])*k/n+r.nextGaussian()*noise/111000,ln=a[1]+(b[1]-a[1])*k/n+r.nextGaussian()*noise/85000;
                    if(mode==2&&t>60000){la=40.2300-(t-60000)/1000*0.00001;ln=33.0298-(t-60000)/1000*0.00001;} // yoldan sapma
                    if(mode==3)h=(TripEngine.bearing(a[0],a[1],b[0],b[1])+180)%360;
                    g.onLocation(la,ln,8,h,t); if(mode==2&&t>190000)break outer; if(mode==3&&t>30000)break outer;}}
            for(int k=0;k<5&&mode<2;k++)g.onLocation(p.get(p.size()-1)[0],p.get(p.size()-1)[1],8,0,t+=1000);
            System.out.println("mod "+mode+" vardi="+f[0]+" kayip="+f[1]+" sozler="+ev.size()); if(mode!=1)for(String s:ev)System.out.println("   "+s);
            boolean ok=mode<2?f[0]&&!f[1]&&ev.stream().noneMatch(s->s.contains("ayrıldınız")):mode==2?f[1]:ev.stream().anyMatch(s->s.contains("saat 6")); System.out.println(ok?"GECTI":"KALDI"); if(!ok)fails[0]++;
        }
        System.out.println(fails[0]==0?"TUMU GECTI":"HATA"); }
}
