package ru.realestate;
import org.junit.jupiter.api.Test;import static org.junit.jupiter.api.Assertions.*;
class CatalogRulesTest {
 @Test void parsesLegacyFormatting(){assertEquals(1200450L,CatalogRules.price("1 200,450"));assertNull(CatalogRules.price(""));assertNull(CatalogRules.price("abc"));}
 @Test void pagination(){assertEquals(1,CatalogRules.page("x",3));assertEquals(3,CatalogRules.page("0",3));assertEquals(3,CatalogRules.page("-5",3));assertEquals(2,CatalogRules.page("2",3));assertEquals(3,CatalogRules.page("99999999999999999999999",3));}
}
