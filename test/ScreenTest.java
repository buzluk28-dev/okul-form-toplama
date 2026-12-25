import tr.buzluk.seslidurak.*; import java.util.*;
public class ScreenTest { public static void main(String[] z){ List<Stop> l=new ArrayList<>(); String[] ad={"Bir","İki","Üç","Dört"}; for(int i=0;i<4;i++){l.add(new Stop(i+1,""+i,ad[i],40.24+i*500/111195.0,33.03));}
  TripEngine e=new TripEngine(l,(k,t)->System.out.println("   * "+t)); System.out.println(e.lines()); int ap=0; String son=""; boolean ok=true;
  for(int t=0;t<=150;t++){ e.onLocation(40.24+t*10/111195.0,33.03,8,t*1000L); String a=e.approach(); if(!a.isEmpty())ap++; if(t<100&&!a.isEmpty())ok=false; if(t%30==5||t==150)System.out.println(t*10+" m "+e.lines()+" "+e.rows()+" "+a); son=e.rows().toString(); }
  ok&=ap>30&&e.isDone()&&e.approach().isEmpty()&&son.contains("4. Dört, geldiniz"); System.out.println(ok?"TUMU GECTI":"HATA "+ap); } }
