package ru.realestate;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import jakarta.mail.*;
import jakarta.mail.internet.*;
import org.springframework.mail.javamail.JavaMailSenderImpl;

/** Explicit offline operator entry point, not an HTTP route or application runner.
 * Sends exactly one synthetic message to a separate operator-configured test address.
 * Never reads the database or lead payload, and never changes the outbox. */
public final class ProductionSmtpProbe {
 private ProductionSmtpProbe(){}
 private static String file(String name,int max)throws IOException{
  Path p=ProductionConfig.SECRET_DIR.resolve(name);
  if(!Files.isRegularFile(p)||Files.isSymbolicLink(p)||Files.size(p)>max+4)throw new IOException("Required mounted secret missing");
  if(!ProductionConfig.LOCAL_TEST.equals(System.getenv("ESTATE_PRODUCTION_LOCAL_TEST")))ProductionConfig.securePosixFile(p);
  String v=Files.readString(p,StandardCharsets.UTF_8).strip();
  if(v.isBlank()||v.length()>max||v.indexOf('\r')>=0||v.indexOf('\n')>=0||v.indexOf('\0')>=0)throw new IOException("Invalid mounted secret");
  return v;
 }
 static void run(BufferedReader input)throws Exception{
  if(!ProductionConfig.APPROVED.equals(System.getenv("ESTATE_PRODUCTION_ENABLED"))||
     !"quarantine".equals(System.getenv("ESTATE_MAIL_MODE"))||
     !ProductionConfig.APPROVED.equals(System.getenv("ESTATE_SMTP_PROBE_ENABLED"))||
     !"SEND-ONE-SYNTHETIC-SMTP-PROBE".equals(input.readLine()))
   throw new IllegalStateException("Explicit quarantined synthetic probe approval required");
  boolean fixture=ProductionConfig.LOCAL_TEST.equals(System.getenv("ESTATE_PRODUCTION_LOCAL_TEST"));
  if(!fixture&&System.getProperty("javax.net.ssl.trustStore")!=null)throw new IllegalStateException("Nonstandard TLS trust rejected");
  var origin=ProductionConfig.origin(System.getenv("ESTATE_PUBLIC_ORIGIN"),fixture);
  String host=System.getenv("SPRING_MAIL_HOST"),mode=Objects.toString(System.getenv("ESTATE_MAIL_TLS_MODE"),"starttls");
  int port=ProductionConfig.integer(System.getenv("SPRING_MAIL_PORT"),"SMTP port");
  boolean implicit="implicit".equals(mode);
  ProductionConfig.require(implicit||"starttls".equals(mode),"Invalid SMTP TLS mode");
  ProductionConfig.require(implicit?port==465:port==587||fixture&&port>=1024&&port<=65535,"Invalid SMTP submission port");
  ProductionConfig.require((ProductionConfig.hostname(host)||fixture&&"tlsmail".equals(host))&&(fixture||!ProductionConfig.reservedHost(host)),"Invalid SMTP provider host");
  String from=ProductionConfig.address(file("estate.mail.from",254),fixture),normal=ProductionConfig.address(file("estate.mail.to",254),fixture),recipient=ProductionConfig.address(file("estate.mail.test-recipient",254),fixture);
  ProductionConfig.require(!recipient.equalsIgnoreCase(normal)&&!recipient.equalsIgnoreCase(from),"Separate explicit test recipient required");
  String user=file("spring.mail.username",254),password=file("spring.mail.password",512);
  ProductionConfig.require(password.length()>=8,"Invalid mounted SMTP password");
  var sender=new JavaMailSenderImpl();sender.setHost(host);sender.setPort(port);sender.setProtocol("smtp");sender.setUsername(user);sender.setPassword(password);
  var p=sender.getJavaMailProperties();
  p.setProperty("mail.smtp.auth","true");p.setProperty("mail.smtp.starttls.enable",Boolean.toString(!implicit));p.setProperty("mail.smtp.starttls.required",Boolean.toString(!implicit));p.setProperty("mail.smtp.ssl.enable",Boolean.toString(implicit));p.setProperty("mail.smtp.ssl.checkserveridentity","true");p.setProperty("mail.smtp.ssl.protocols","TLSv1.2 TLSv1.3");p.setProperty("mail.smtp.from",from);p.setProperty("mail.smtp.connectiontimeout","5000");p.setProperty("mail.smtp.timeout","10000");p.setProperty("mail.smtp.writetimeout","10000");
  MimeMessage msg=sender.createMimeMessage();msg.setFrom(new InternetAddress(from));msg.setRecipient(Message.RecipientType.TO,new InternetAddress(recipient));msg.setSubject("Synthetic delivery probe — no customer data","UTF-8");msg.setText("This explicitly approved one-time test contains no customer or lead information. No production queue entry is changed.","UTF-8");msg.saveChanges();msg.setHeader("Message-ID","<"+UUID.randomUUID()+"@"+origin.getHost()+">");
  sender.send(msg);System.out.println("One synthetic SMTP probe delivered to the separately configured test recipient.");
 }
 public static void main(String[] args){
  try{if(args.length!=0)throw new IllegalStateException();run(new BufferedReader(new InputStreamReader(System.in,StandardCharsets.UTF_8)));}
  catch(Exception e){System.err.println("Synthetic SMTP probe refused or failed. No recipient, credentials, provider details or message data were logged.");System.exit(2);}
 }
}
