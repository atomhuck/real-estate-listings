package ru.realestate;
import java.util.*;import org.junit.jupiter.api.*;import static org.junit.jupiter.api.Assertions.*;
class RuleBoundariesTest{
 Map<String,String> good(){return new HashMap<>(Map.of("name","А","lastname","Б","middle_name","В","phone_number","8 (999) 000-00-01","from_email","test@example.invalid","consent","on","intent",UUID.randomUUID().toString()));}
 @Test void lengthLimits(){for(String k:List.of("name","lastname","middle_name","comment_text")){int n=k.equals("comment_text")?300:50;var x=good();x.put(k,"я".repeat(n));assertFalse(LeadRules.errors(x).containsKey(k));x.put(k,"я".repeat(n+1));assertTrue(LeadRules.errors(x).containsKey(k));}}
 @Test void phoneMailDateAndToken(){var x=good();assertTrue(LeadRules.errors(x).isEmpty());x.put("time_of_calling","01/01/2027 23:59");assertTrue(LeadRules.errors(x).isEmpty());x.put("time_of_calling","01/01/2027 24:00");assertTrue(LeadRules.errors(x).containsKey("time_of_calling"));for(String s:List.of("x","x@","x test@example.invalid","a".repeat(30)+"@example.invalid")){x.put("from_email",s);assertTrue(LeadRules.errors(x).containsKey("from_email"));}x.put("intent","bad");assertTrue(LeadRules.errors(x).containsKey("intent"));assertEquals("+79990000001",LeadRules.phone("79990000001"));assertEquals("+79990000001",LeadRules.phone("9990000001"));}
 @Test void fingerprintsBindRouteAndData(){var f=good();assertNotEquals(LeadRules.fingerprint(f,null),LeadRules.fingerprint(f,1L));var fp=LeadRules.fingerprint(f,1L);f.put("comment_text","Новый");assertNotEquals(fp,LeadRules.fingerprint(f,1L));}
 @Test void filterNumbers(){assertNull(CatalogRules.price(null));assertEquals(Long.MAX_VALUE,CatalogRules.price("9".repeat(40)));assertEquals(1,CatalogRules.page(null,1));assertEquals(1,CatalogRules.page("n".repeat(120),5));}
}
