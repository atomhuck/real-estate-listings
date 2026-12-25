package ru.realestate;
import java.math.*;
class CatalogRules{
 static Long price(String s){if(s==null)return null;String n=s.replaceAll("[^0-9]","");if(n.isEmpty())return null;return n.length()>18?Long.MAX_VALUE:Long.parseLong(n);}
 static Long exact(String raw){if(raw==null||raw.isBlank()||raw.length()>150)return null;try{var d=new BigDecimal(raw.strip());long length=(long)d.precision()-d.scale();if(length<=0)return 0L;if(length>18)return d.signum()<0?Long.MIN_VALUE:Long.MAX_VALUE;return d.toBigInteger().longValue();}catch(NumberFormatException e){return null;}}
 static int page(String s,int pages){if(s==null||s.length()>100&&!s.matches("[0-9]+"))return 1;try{var n=new BigInteger(s);return n.signum()<1||n.compareTo(BigInteger.valueOf(pages))>0?pages:n.intValue();}catch(NumberFormatException e){return 1;}}
}
