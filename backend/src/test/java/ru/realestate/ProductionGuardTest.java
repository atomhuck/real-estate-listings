package ru.realestate;

import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.mock.web.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mail.javamail.JavaMailSenderImpl;
import jakarta.servlet.http.HttpServletRequest;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ProductionGuardTest{
 @TempDir Path dir;
 MockEnvironment env;
 final String token="test-only-0123456789abcdef0123456789abcdef";
 @BeforeEach void setup()throws Exception{
  env=new MockEnvironment();env.setActiveProfiles("production");
  Map<String,String> props=new LinkedHashMap<>();
  props.put("estate.production.enabled",ProductionConfig.APPROVED);props.put("estate.production.local-test",ProductionConfig.LOCAL_TEST);props.put("estate.public.origin","https://estate.test.invalid:18477");props.put("estate.edge.trusted-address","10.202.0.3");props.put("estate.mail.mode","quarantine");props.put("spring.datasource.url","jdbc:postgresql://db:5432/estate");props.put("spring.datasource.username","estate_app");props.put("spring.mail.host","tlsmail");props.put("spring.mail.port","587");props.put("spring.mail.protocol","smtp");
  props.put("spring.mail.properties.mail.smtp.auth","true");props.put("spring.mail.properties.mail.smtp.starttls.enable","true");props.put("spring.mail.properties.mail.smtp.starttls.required","true");props.put("spring.mail.properties.mail.smtp.ssl.enable","false");props.put("spring.mail.properties.mail.smtp.ssl.checkserveridentity","true");props.put("spring.mail.properties.mail.smtp.ssl.protocols","TLSv1.2 TLSv1.3");props.put("spring.mail.properties.mail.smtp.from","sender@example.invalid");
  props.put("server.forward-headers-strategy","none");props.put("server.servlet.session.cookie.secure","true");props.put("server.servlet.session.cookie.http-only","true");props.put("server.servlet.session.cookie.same-site","lax");props.put("server.servlet.session.tracking-modes","cookie");props.put("server.error.include-message","never");props.put("server.error.include-stacktrace","never");props.put("logging.level.org.hibernate.orm.jdbc.bind","OFF");props.put("management.endpoint.health.show-details","never");
  props.forEach(env::setProperty);
  for(var e:Map.of("estate.edge.token",token,"spring.datasource.password","db-fixture-secret-123456789012","spring.mail.username","synthetic","spring.mail.password","synthetic-fixture-password","estate.mail.from","sender@example.invalid","estate.mail.to","recipient@example.invalid").entrySet()){
   Files.writeString(dir.resolve(e.getKey()),e.getValue());env.setProperty(e.getKey(),e.getValue());
  }
 }
 ProductionConfig cfg(){return ProductionConfig.checked(env,dir);}
 @Test void explicitProductionQuarantineAndFixedTargets(){
  var c=cfg();assertTrue(c.production);assertTrue(c.localTest);assertFalse(c.delivering);assertEquals("https://estate.test.invalid:18477",c.origin);assertEquals("recipient@example.invalid",c.to);
  env.setProperty("estate.mail.mode","deliver");assertThrows(IllegalStateException.class,this::cfg);
  env.setProperty("estate.mail.delivery-approved",ProductionConfig.DELIVERY_APPROVED);assertTrue(cfg().delivering);
 }
 @Test void failClosedInvalidProductionProperties(){
  for(var x:Map.of("estate.production.enabled","false","spring.datasource.url","jdbc:postgresql://elsewhere.invalid:5432/estate","estate.public.origin","http://estate.test.invalid:18477","estate.edge.trusted-address","0.0.0.0","spring.mail.properties.mail.smtp.starttls.required","false","spring.mail.properties.mail.smtp.ssl.checkserveridentity","false","server.forward-headers-strategy","framework","server.servlet.session.cookie.secure","false","spring.mail.password","different-fixture-value","spring.mail.port","25").entrySet()){
   String old=env.getProperty(x.getKey());env.setProperty(x.getKey(),x.getValue());assertThrows(IllegalStateException.class,this::cfg,x.getKey());env.setProperty(x.getKey(),old);
  }
  env.setProperty("spring.mail.properties.mail.smtp.ssl.trust","*");assertThrows(IllegalStateException.class,this::cfg);
 }
 @Test void rejectActualProductionReservedRecipientsAndHost(){
  env.setProperty("estate.production.local-test","false");assertThrows(IllegalStateException.class,this::cfg);
  assertThrows(IllegalStateException.class,()->ProductionConfig.address("sender@example.invalid",false));
  assertThrows(IllegalStateException.class,()->ProductionConfig.origin("https://127.0.0.1",false));
  assertThrows(IllegalStateException.class,()->ProductionConfig.origin("https://safe.example.ru?x=y",false));
 }
 @Test void implicitModeRequiresExact465AndNoStarttlsMix(){
  env.setProperty("estate.mail.tls-mode","implicit");env.setProperty("spring.mail.port","465");
  assertThrows(IllegalStateException.class,this::cfg);
  env.setProperty("spring.mail.properties.mail.smtp.ssl.enable","true");env.setProperty("spring.mail.properties.mail.smtp.starttls.enable","false");env.setProperty("spring.mail.properties.mail.smtp.starttls.required","false");assertTrue(cfg().implicitTls);
 }
 MockHttpServletRequest request(String remote,String host,String proto,String suppliedToken){
  var r=new MockHttpServletRequest("GET","/form/");r.setRemoteAddr(remote);r.addHeader("Host",host);r.addHeader("X-Forwarded-Proto",proto);if(suppliedToken!=null)r.addHeader("X-Estate-Edge-Token",suppliedToken);return r;
 }
 @Test void trustedProxyOnlyAndCanonicalSecureRequest()throws Exception{
  var gate=new TrustedEdge.Gate(cfg());
  for(var r:List.of(request("10.202.0.4","estate.test.invalid:18477","https",token),request("10.202.0.3","evil.invalid","https",token),request("10.202.0.3","estate.test.invalid:18477","http",token),request("10.202.0.3","estate.test.invalid:18477","https","wrong"))){
   var res=new MockHttpServletResponse();gate.doFilter(r,res,(a,b)->fail("untrusted request reached app"));assertEquals(400,res.getStatus());
  }
  var r=request("10.202.0.3","estate.test.invalid:18477","https",token);r.addHeader("X-Estate-Client-IP","192.0.2.1");r.addHeader("Forwarded","for=evil");
  var seen=new AtomicReference<HttpServletRequest>();gate.doFilter(r,new MockHttpServletResponse(),(a,b)->seen.set((HttpServletRequest)a));
  assertTrue(seen.get().isSecure());assertEquals("https",seen.get().getScheme());assertEquals("estate.test.invalid",seen.get().getServerName());assertEquals(18477,seen.get().getServerPort());assertEquals("https://estate.test.invalid:18477/form/",seen.get().getRequestURL().toString());assertEquals("192.0.2.1",seen.get().getRemoteAddr());assertNull(seen.get().getHeader("Forwarded"));assertNull(seen.get().getHeader("x-estate-edge-token"));
 }
 @Test void redirectNeverDowngradesOrLeavesCanonicalOrigin()throws Exception{
  var gate=new TrustedEdge.Gate(cfg());var r=request("10.202.0.3","estate.test.invalid:18477","https",token);
  var res=new MockHttpServletResponse();gate.doFilter(r,res,(a,b)->((jakarta.servlet.http.HttpServletResponse)b).sendRedirect("/login?updated"));
  assertEquals(302,res.getStatus());assertEquals("https://estate.test.invalid:18477/login?updated",res.getHeader("Location"));
  r=request("10.202.0.3","estate.test.invalid:18477","https",token);res=new MockHttpServletResponse();gate.doFilter(r,res,(a,b)->((jakarta.servlet.http.HttpServletResponse)b).setHeader("Location","http://estate.test.invalid:18477/form/"));
  assertEquals("https://estate.test.invalid:18477/form/",res.getHeader("Location"));
  var bad=request("10.202.0.3","estate.test.invalid:18477","https",token);
  assertThrows(IllegalArgumentException.class,()->gate.doFilter(bad,new MockHttpServletResponse(),(a,b)->((jakarta.servlet.http.HttpServletResponse)b).sendRedirect("https://wrong.invalid/")));
 }
 @Test void onlyLoopbackExactHealthBypassesProxy()throws Exception{
  var gate=new TrustedEdge.Gate(cfg());var r=new MockHttpServletRequest("GET","/actuator/health/readiness");r.setRemoteAddr("127.0.0.1");var seen=new AtomicReference<Boolean>(false);gate.doFilter(r,new MockHttpServletResponse(),(a,b)->seen.set(true));assertTrue(seen.get());
  r=new MockHttpServletRequest("POST","/actuator/health/readiness");r.setRemoteAddr("127.0.0.1");var res=new MockHttpServletResponse();gate.doFilter(r,res,(a,b)->fail("non-probe reached app"));assertEquals(400,res.getStatus());
 }
 JavaMailSenderImpl sender(ProductionConfig c){
  var m=new JavaMailSenderImpl();m.setHost(c.smtpHost);m.setPort(c.smtpPort);m.setProtocol("smtp");m.setUsername(c.username);m.setPassword(c.password);
  for(String k:List.of("auth","starttls.enable","starttls.required","ssl.checkserveridentity"))m.getJavaMailProperties().setProperty("mail.smtp."+k,"true");
  m.getJavaMailProperties().setProperty("mail.smtp.ssl.enable","false");m.getJavaMailProperties().setProperty("mail.smtp.ssl.protocols","TLSv1.2 TLSv1.3");m.getJavaMailProperties().setProperty("mail.smtp.from",c.from);return m;
 }
 @Test void quarantineNeverTouchesOutboxOrMailer(){
  var c=cfg();var db=mock(JdbcTemplate.class);var mail=spy(sender(c));var worker=new Delivery(db,mail,c);clearInvocations(mail);worker.run();verifyNoInteractions(db);verifyNoInteractions(mail);
  mail.getJavaMailProperties().setProperty("mail.smtp.ssl.trust","*");assertThrows(IllegalStateException.class,()->new Delivery(db,mail,c));
 }
}
