package ru.realestate;

import jakarta.mail.internet.InternetAddress;
import java.net.URI;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import org.springframework.core.env.Environment;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mail.javamail.*;
import org.springframework.stereotype.Component;

/** Fail-closed, explicit production configuration. No network lookups or secret logging. */
@Component
final class ProductionConfig {
 static final String APPROVED="explicit-operator-approved", LOCAL_TEST="explicit-local-fixture",
   DELIVERY_APPROVED="explicit-mail-delivery-approved";
 static final Path SECRET_DIR=Path.of("/run/secrets");
 final boolean production, localTest, delivering, implicitTls;
 final String origin, host, authority, edgeToken, edgeAddress, smtpHost, username, password, from, to, testRecipient;
 final int publicPort, smtpPort;

 @Autowired ProductionConfig(Environment e) {this(e,SECRET_DIR);}
 private ProductionConfig(Environment e,Path secrets) {
  production=Arrays.asList(e.getActiveProfiles()).contains("production");
  if(!production) {
   localTest=false;delivering=true;implicitTls=false;origin="http://127.0.0.1:18435";host="127.0.0.1";authority="127.0.0.1:18435";publicPort=18435;
   edgeToken=edgeAddress=smtpHost=username=password=testRecipient=null;smtpPort=1025;from="site@example.invalid";to="operator@example.invalid";return;
  }
  require(e.getActiveProfiles().length==1,"Production must be the only active profile");
  require(APPROVED.equals(e.getProperty("estate.production.enabled")),"Explicit production approval missing");
  localTest=LOCAL_TEST.equals(e.getProperty("estate.production.local-test"));
  require(e.getProperty("estate.production.local-test","").isEmpty()||localTest,"Invalid local fixture marker");
  URI u=origin(e.getProperty("estate.public.origin"),localTest);
  host=u.getHost();publicPort=u.getPort()==-1?443:u.getPort();authority=host+(publicPort==443?"":":"+publicPort);
  origin="https://"+authority;
  edgeAddress=e.getProperty("estate.edge.trusted-address");require(privateIpv4(edgeAddress),"Invalid trusted edge address");
  edgeToken=secret(e,secrets,"estate.edge.token",32,128);
  require(edgeToken.matches("[A-Za-z0-9_-]{32,128}"),"Invalid edge token format");
  require("jdbc:postgresql://db:5432/estate".equals(e.getProperty("spring.datasource.url"))&&"estate_app".equals(e.getProperty("spring.datasource.username")),"Production database target rejected");
  secret(e,secrets,"spring.datasource.password",24,512);
  require(!e.containsProperty("bootstrap.password"),"Production must not include a bootstrap password");
  smtpHost=e.getProperty("spring.mail.host");smtpPort=integer(e.getProperty("spring.mail.port"),"SMTP port");
  String tls=e.getProperty("estate.mail.tls-mode","starttls");require("starttls".equals(tls)||"implicit".equals(tls),"Unsupported SMTP TLS mode");implicitTls="implicit".equals(tls);
  require(implicitTls?smtpPort==465:(smtpPort==587||localTest&&smtpPort>=1024&&smtpPort<=65535),"SMTP submission port/TLS mode rejected");
  require(hostname(smtpHost)||localTest&&"tlsmail".equals(smtpHost),"Invalid SMTP host");
  require(localTest||!reservedHost(smtpHost),"Production SMTP host must be a non-reserved FQDN");
  require(!"mailpit".equals(smtpHost)&&!"faultmail".equals(smtpHost),"Lab mail target rejected in production");
  username=secret(e,secrets,"spring.mail.username",1,254);
  password=secret(e,secrets,"spring.mail.password",8,512);
  from=address(secret(e,secrets,"estate.mail.from",3,254),localTest);
  to=address(secret(e,secrets,"estate.mail.to",3,254),localTest);
  testRecipient=e.containsProperty("estate.mail.test-recipient")?address(secret(e,secrets,"estate.mail.test-recipient",3,254),localTest):null;
  require(testRecipient==null||!testRecipient.equalsIgnoreCase(to),"The test recipient must be separate from normal delivery");
  String mode=e.getProperty("estate.mail.mode");
  require("quarantine".equals(mode)||"deliver".equals(mode),"Production mail mode must be explicit");
  delivering="deliver".equals(mode);
  require(!delivering||DELIVERY_APPROVED.equals(e.getProperty("estate.mail.delivery-approved")),"Explicit SMTP delivery approval missing");
  require("smtp".equals(e.getProperty("spring.mail.protocol")),"Production SMTP protocol rejected");
  require(!e.containsProperty("spring.mail.jndi-name")&&!e.getProperty("spring.mail.test-connection",Boolean.class,false),"Production SMTP startup/JNDI connection prohibited");
  for(String p:List.of("mail.smtp.auth","mail.smtp.ssl.checkserveridentity"))
   require(Boolean.TRUE.equals(e.getProperty("spring.mail.properties."+p,Boolean.class)),"Mandatory SMTP TLS/auth property missing");
  require(Boolean.valueOf(implicitTls).equals(e.getProperty("spring.mail.properties.mail.smtp.ssl.enable",Boolean.class))&&Boolean.valueOf(!implicitTls).equals(e.getProperty("spring.mail.properties.mail.smtp.starttls.enable",Boolean.class))&&Boolean.valueOf(!implicitTls).equals(e.getProperty("spring.mail.properties.mail.smtp.starttls.required",Boolean.class)),"SMTP TLS mode inconsistent");
  require("TLSv1.2 TLSv1.3".equals(e.getProperty("spring.mail.properties.mail.smtp.ssl.protocols")),"SMTP TLS protocols rejected");
  require(!e.containsProperty("spring.mail.properties.mail.smtp.ssl.trust"),"SMTP certificate bypass rejected");
  require("smtp".equals(e.getProperty("spring.mail.protocol")),"Unexpected SMTP protocol");
  require(from.equals(e.getProperty("spring.mail.properties.mail.smtp.from")),"Explicit SMTP envelope sender required");
  require("none".equals(e.getProperty("server.forward-headers-strategy")),"Untrusted forwarded headers rejected");
  require(Boolean.TRUE.equals(e.getProperty("server.servlet.session.cookie.secure",Boolean.class))&&Boolean.TRUE.equals(e.getProperty("server.servlet.session.cookie.http-only",Boolean.class))&&"lax".equalsIgnoreCase(e.getProperty("server.servlet.session.cookie.same-site")),"Secure session cookies required");
  require(!e.containsProperty("server.servlet.session.cookie.domain")&&"cookie".equalsIgnoreCase(e.getProperty("server.servlet.session.tracking-modes")),"Cookie-only session tracking required");
  require(!e.getProperty("server.tomcat.accesslog.enabled",Boolean.class,false)&&"never".equals(e.getProperty("server.error.include-message"))&&"never".equals(e.getProperty("server.error.include-stacktrace"))&&"OFF".equalsIgnoreCase(e.getProperty("logging.level.org.hibernate.orm.jdbc.bind"))&&"never".equals(e.getProperty("management.endpoint.health.show-details"))&&!e.getProperty("spring.mail.properties.mail.debug",Boolean.class,false),"Unsafe diagnostic logging rejected");
  if(!localTest) require(System.getProperty("javax.net.ssl.trustStore")==null,"Custom JVM trust store not permitted in production");
 }
 private ProductionConfig(){
  production=false;localTest=false;delivering=true;implicitTls=false;origin="http://127.0.0.1:18435";host="127.0.0.1";authority="127.0.0.1:18435";publicPort=18435;
  edgeToken=edgeAddress=smtpHost=username=password=testRecipient=null;smtpPort=1025;from="site@example.invalid";to="operator@example.invalid";
 }
 static ProductionConfig lab(){return new ProductionConfig();}
 static ProductionConfig checked(Environment e,Path root){return new ProductionConfig(e,root);}
 static void require(boolean x,String safe){if(!x)throw new IllegalStateException(safe);}
 static int integer(String s,String safe){try{return Integer.parseInt(s);}catch(Exception e){throw new IllegalStateException(safe+" rejected");}}
 static String secret(Environment e,Path root,String name,int min,int max){
  try{
   Path p=root.resolve(name);
   require(Files.isRegularFile(p)&&!Files.isSymbolicLink(p)&&Files.size(p)<=max+4,"Required mounted secret unavailable: "+name);
   if(!LOCAL_TEST.equals(e.getProperty("estate.production.local-test")))securePosixFile(p);
   String raw=Files.readString(p,StandardCharsets.UTF_8).strip();
   require(raw.length()>=min&&raw.length()<=max&&raw.indexOf('\r')<0&&raw.indexOf('\n')<0&&raw.indexOf('\0')<0,"Invalid mounted secret: "+name);
   require(raw.equals(e.getProperty(name)),"Effective secret must match mounted file: "+name);return raw;
  }catch(IllegalStateException ex){throw ex;}catch(Exception ignored){throw new IllegalStateException("Required mounted secret unavailable: "+name);}
 }
 static void securePosixFile(Path p)throws java.io.IOException{
  var perms=Files.getPosixFilePermissions(p);
  require(!perms.contains(java.nio.file.attribute.PosixFilePermission.OTHERS_READ)&&!perms.contains(java.nio.file.attribute.PosixFilePermission.OTHERS_WRITE)&&!perms.contains(java.nio.file.attribute.PosixFilePermission.OTHERS_EXECUTE)&&!perms.contains(java.nio.file.attribute.PosixFilePermission.GROUP_WRITE)&&!perms.contains(java.nio.file.attribute.PosixFilePermission.GROUP_EXECUTE)&&!perms.contains(java.nio.file.attribute.PosixFilePermission.OWNER_EXECUTE),"Unsafe mounted secret permissions");
 }
 static boolean hostname(String h){
  if(h==null||h.length()>253||!h.equals(h.toLowerCase(Locale.ROOT))||!h.contains("."))return false;
  String[] labels=h.split("\\.",-1);
  for(String s:labels)if(!s.matches("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"))return false;
  return labels[labels.length-1].matches("[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?");
 }
 static boolean reservedHost(String h){return h==null||h.equals("localhost")||h.endsWith(".localhost")||h.endsWith(".local")||h.endsWith(".invalid")||h.endsWith(".test")||h.endsWith(".example")||Set.of("example.com","example.net","example.org").contains(h);}
 static URI origin(String raw,boolean fixture){
  try{
   URI u=URI.create(raw);String h=u.getHost();
   require("https".equals(u.getScheme())&&hostname(h)&&u.getRawUserInfo()==null&&u.getQuery()==null&&u.getFragment()==null&&u.getRawPath().isEmpty(),"Invalid canonical HTTPS origin");
   require(u.getPort()==-1||u.getPort()==443||fixture&&u.getPort()>=1024&&u.getPort()<=65535,"Invalid canonical HTTPS port");
   require(fixture?reservedHost(h):!reservedHost(h),"Canonical host not permitted in this profile");
   return u;
  }catch(IllegalStateException ex){throw ex;}catch(Exception ex){throw new IllegalStateException("Invalid canonical HTTPS origin");}
 }
 static String address(String s,boolean fixture){
  try{
   require(s!=null&&s.length()<=254&&s.matches("[A-Za-z0-9._%+\\-]+@[A-Za-z0-9.-]+"),"Single explicit mail address required");
   new InternetAddress(s,true).validate();
   String h=s.substring(s.lastIndexOf('@')+1).toLowerCase(Locale.ROOT);
   require(hostname(h)&&(fixture?reservedHost(h):!reservedHost(h)),"Mail address domain not permitted in this profile");
   return s;
  }catch(IllegalStateException ex){throw ex;}catch(Exception ex){throw new IllegalStateException("Invalid explicit mail address");}
 }
 static boolean ipv4(String s){
  if(s==null||!s.matches("[0-9]{1,3}(?:\\.[0-9]{1,3}){3}"))return false;
  for(String p:s.split("\\."))if(Integer.parseInt(p)>255||p.length()>1&&p.startsWith("0"))return false;
  return true;
 }
 static boolean privateIpv4(String s){if(!ipv4(s))return false;String[] p=s.split("\\.");int a=Integer.parseInt(p[0]),b=Integer.parseInt(p[1]);return a==10||a==172&&b>=16&&b<=31||a==192&&b==168;}
 static boolean ipLiteral(String s){if(ipv4(s))return true;if(s==null||!s.contains(":")||!s.matches("[0-9a-fA-F:.]{2,45}"))return false;try{return java.net.InetAddress.getByName(s) instanceof java.net.Inet6Address;}catch(Exception x){return false;}}
 boolean tokenMatches(String value){return value!=null&&value.length()<=128&&MessageDigest.isEqual(edgeToken.getBytes(StandardCharsets.UTF_8),value.getBytes(StandardCharsets.UTF_8));}
 String messageDomain(){return production?host:"estate.invalid";}
 void verifySender(JavaMailSender sender){
  if(!production)return;
  require(sender instanceof JavaMailSenderImpl,"Unsupported production mail sender");
  JavaMailSenderImpl m=(JavaMailSenderImpl)sender;Properties p=m.getJavaMailProperties();
  require(smtpHost.equals(m.getHost())&&smtpPort==m.getPort()&&"smtp".equals(m.getProtocol())&&username.equals(m.getUsername())&&password.equals(m.getPassword()),"Effective production SMTP target differs");
  for(String key:List.of("mail.smtp.auth","mail.smtp.ssl.checkserveridentity"))
   require("true".equalsIgnoreCase(p.getProperty(key)),"Effective production SMTP TLS/auth differs");
  require(Boolean.toString(implicitTls).equalsIgnoreCase(p.getProperty("mail.smtp.ssl.enable"))&&Boolean.toString(!implicitTls).equalsIgnoreCase(p.getProperty("mail.smtp.starttls.enable"))&&Boolean.toString(!implicitTls).equalsIgnoreCase(p.getProperty("mail.smtp.starttls.required"))&&"TLSv1.2 TLSv1.3".equals(p.getProperty("mail.smtp.ssl.protocols"))&&from.equals(p.getProperty("mail.smtp.from")),"Effective production SMTP sender/TLS differs");
  require(!"true".equalsIgnoreCase(p.getProperty("mail.debug")),"Debug SMTP logging rejected");
  for(Object k:p.keySet()){
   String key=k.toString();require(!(key.startsWith("mail.smtp.ssl.socketFactory")||key.startsWith("mail.smtp.socketFactory")||key.startsWith("mail.smtp.ssl.trust")||key.startsWith("mail.smtp.socks")||key.startsWith("mail.smtp.proxy")),"SMTP transport override rejected");
  }
 }
}
