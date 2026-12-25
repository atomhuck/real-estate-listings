package ru.realestate;
import org.junit.jupiter.api.Test;import static org.junit.jupiter.api.Assertions.*;import java.util.*;
class LeadRulesTest {
 private Map<String,String> fixture(){return new HashMap<>(Map.of("name","Тест","lastname","Примеров","middle_name","Иванович","phone_number","+79990000001","from_email","test@example.invalid","consent","on","intent",UUID.randomUUID().toString()));}
 @Test void valid(){assertTrue(LeadRules.errors(fixture()).isEmpty());}
 @Test void consent(){var f=fixture();f.remove("consent");assertTrue(LeadRules.errors(f).containsKey("consent"));}
 @Test void nonRu(){var f=fixture();f.put("phone_number","+19999999999");assertTrue(LeadRules.errors(f).containsKey("phone_number"));}
 @Test void realDate(){var f=fixture();f.put("time_of_calling","31/02/2026 10:00");assertTrue(LeadRules.errors(f).containsKey("time_of_calling"));}
}
