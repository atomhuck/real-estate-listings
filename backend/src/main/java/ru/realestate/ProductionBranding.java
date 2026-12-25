package ru.realestate;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ModelAttribute;

import java.util.Objects;

/**
 * Public owner-provided branding only. The map browser key never enters the
 * Spring application or model; it is served by the isolated edge viewer.
 */
@Profile("production")
@ControllerAdvice
public final class ProductionBranding {
    private final String origin;
    private final PublicBrand brand;

    public ProductionBranding(Environment env) {
        this.origin = required(env, "estate.public.origin");
        check(Objects.equals(origin, required(env, "estate.branding.origin")), "Branding canonical origin mismatch");
        String label = required(env, "estate.branding.contact-label");
        String phone = env.getProperty("estate.branding.public-phone", "");
        String email = env.getProperty("estate.branding.public-email", "");
        String whatsapp = env.getProperty("estate.branding.public-whatsapp", "");
        String mode = required(env, "estate.branding.map-mode");
        check(label.length() <= 90 && label.strip().equals(label) &&
                label.matches("[\\p{L}\\p{N}_ .,:+()—-]+"), "Invalid public contact label");
        check(phone.isEmpty() || phone.matches("\\+[1-9][0-9]{6,14}"), "Invalid public telephone");
        check(email.isEmpty() || (email.length() <= 200 &&
                email.matches("[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,63}")), "Invalid public email");
        check(whatsapp.isEmpty() || whatsapp.matches("[1-9][0-9]{6,14}"), "Invalid public WhatsApp");
        check(!phone.isEmpty() || !email.isEmpty() || !whatsapp.isEmpty(), "Public contact required");
        check(mode.equals("disabled") || mode.equals("mock") || mode.equals("yandex"), "Invalid map mode");
        boolean fixture = "explicit-local-fixture".equals(System.getenv("ESTATE_PRODUCTION_LOCAL_TEST"));
        check(!mode.equals("mock") || fixture, "Mock map is permitted only in synthetic production fixture");
        check(!mode.equals("yandex") || !fixture, "Live map SDK is prohibited in synthetic production fixture");
        brand = new PublicBrand(label, phone, email, whatsapp, !mode.equals("disabled"));
    }

    private static String required(Environment env, String name) {
        String value = env.getProperty(name);
        check(value != null && !value.isBlank(), "Missing required public branding property: " + name);
        return value;
    }
    private static void check(boolean ok, String safeMessage) {
        if (!ok) throw new IllegalStateException(safeMessage);
    }

    @ModelAttribute("estateBrand")
    public PublicBrand branding() { return brand; }

    @ModelAttribute("canonicalHref")
    public String canonical(HttpServletRequest request) {
        // Origin is fixed by validated production configuration. Neither
        // forwarded Host, raw query text, nor arbitrary paths control canonical.
        String p = request.getRequestURI();
        return p.equals("/") || p.equals("/form/") || p.matches("/[0-9]{1,19}/") ? origin + p : null;
    }

    public static final class PublicBrand {
        private final String contactLabel, publicPhone, publicEmail, publicWhatsapp;
        private final boolean mapEnabled;

        PublicBrand(String label, String phone, String email, String whatsapp, boolean mapEnabled) {
            this.contactLabel = label;
            this.publicPhone = phone;
            this.publicEmail = email;
            this.publicWhatsapp = whatsapp;
            this.mapEnabled = mapEnabled;
        }
        public String getContactLabel() { return contactLabel; }
        public String getPublicPhone() { return publicPhone; }
        public String getPublicEmail() { return publicEmail; }
        public String getPublicWhatsapp() { return publicWhatsapp; }
        public boolean isMapEnabled() { return mapEnabled; }
        public boolean isHasPhone() { return !publicPhone.isEmpty(); }
        public boolean isHasEmail() { return !publicEmail.isEmpty(); }
        public boolean isHasWhatsapp() { return !publicWhatsapp.isEmpty(); }
        public String getPhoneHref() { return "tel:" + publicPhone; }
        public String getEmailHref() { return "mailto:" + publicEmail; }
        public String getWhatsappHref() { return "https://wa.me/" + publicWhatsapp; }
    }
}
