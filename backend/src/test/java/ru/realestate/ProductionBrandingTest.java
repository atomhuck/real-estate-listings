package ru.realestate;

import org.junit.jupiter.api.Test;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.mock.web.MockHttpServletRequest;

import static org.junit.jupiter.api.Assertions.*;

class ProductionBrandingTest {
    private MockEnvironment valid() {
        return new MockEnvironment()
                .withProperty("estate.public.origin", "https://owner.example.com")
                .withProperty("estate.branding.origin", "https://owner.example.com")
                .withProperty("estate.branding.contact-label", "Тестовый контакт")
                .withProperty("estate.branding.public-phone", "+79990000001")
                .withProperty("estate.branding.public-email", "owner@example.invalid")
                .withProperty("estate.branding.public-whatsapp", "79990000001")
                .withProperty("estate.branding.map-mode", "disabled");
    }

    @Test void fixedCanonicalNeverUsesHeadersOrQuery() {
        var b = new ProductionBranding(valid());
        var r = new MockHttpServletRequest("GET", "/123/");
        r.addHeader("Host", "untrusted.invalid");
        r.addHeader("X-Forwarded-Host", "untrusted.invalid");
        r.setQueryString("next=https://untrusted.invalid/");
        assertEquals("https://owner.example.com/123/", b.canonical(r));
        r.setRequestURI("/form/");assertEquals("https://owner.example.com/form/", b.canonical(r));
        r.setRequestURI("/");assertEquals("https://owner.example.com/", b.canonical(r));
        r.setRequestURI("/admin/");assertNull(b.canonical(r));
        r.setRequestURI("//untrusted.invalid/");assertNull(b.canonical(r));
    }

    @Test void typedPublicContactsAndDisabledMap() {
        var b = new ProductionBranding(valid()).branding();
        assertEquals("Тестовый контакт", b.getContactLabel());
        assertEquals("tel:+79990000001", b.getPhoneHref());
        assertEquals("mailto:owner@example.invalid", b.getEmailHref());
        assertEquals("https://wa.me/79990000001", b.getWhatsappHref());
        assertFalse(b.isMapEnabled());
        assertTrue(b.isHasPhone());assertTrue(b.isHasEmail());assertTrue(b.isHasWhatsapp());
    }

    @Test void unsafeBrandingRefusedBeforeView() {
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.origin","https://wrong.example.com")));
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.contact-label","<script>")));
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.public-phone","javascript:alert(1)")));
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.public-email","x@example.invalid\r\nBcc: other@example.invalid")));
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.public-whatsapp","../evil")));
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.map-mode","invalid")));
        assertThrows(IllegalStateException.class, () -> new ProductionBranding(valid().withProperty("estate.branding.public-phone","").withProperty("estate.branding.public-email","").withProperty("estate.branding.public-whatsapp","")));
    }
}
