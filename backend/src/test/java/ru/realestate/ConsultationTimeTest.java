package ru.realestate;
import org.junit.jupiter.api.Test;import static org.junit.jupiter.api.Assertions.*;import java.time.*;
class ConsultationTimeTest {
 @Test void nativeAndOldPostsMeanMoscowTime(){var nativeValue=LeadRules.callTime("2027-01-03T14:40");assertEquals(nativeValue,LeadRules.callTime("03/01/2027 14:40"));assertEquals("2027-01-03T11:40:00Z",nativeValue.atZone(ZoneId.of("Europe/Moscow")).toInstant().toString());assertEquals("2027-01-03T14:40",LeadRules.nativeDate("03/01/2027 14:40"));}
 @Test void validatesWithoutJavascript(){assertEquals("",LeadRules.nativeDate(null));assertEquals("",LeadRules.nativeDate("bad"));assertThrows(DateTimeException.class,()->LeadRules.callTime("2027-02-31T14:40"));assertThrows(DateTimeException.class,()->LeadRules.callTime("2027-12-01T25:00"));}
}
