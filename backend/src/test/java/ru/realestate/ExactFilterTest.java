package ru.realestate;
import org.junit.jupiter.api.Test;import static org.junit.jupiter.api.Assertions.*;
class ExactFilterTest{@Test void legacyDjangoIntegerField(){assertNull(CatalogRules.exact("1,000"));assertNull(CatalogRules.exact("abc"));assertEquals(-1000L,CatalogRules.exact("-1000"));assertEquals(1000L,CatalogRules.exact("1000.5"));assertEquals(1000L,CatalogRules.exact("1e3"));assertEquals(0L,CatalogRules.exact("1e-90000"));assertEquals(Long.MAX_VALUE,CatalogRules.exact("1e90000"));}}
