package ru.realestate;
import java.time.*;import java.time.format.*;import java.util.*;import java.nio.charset.StandardCharsets;import java.security.*;
class LeadRules {
 static final DateTimeFormatter DATE=DateTimeFormatter.ofPattern("dd/MM/uuuu HH:mm",Locale.ROOT).withResolverStyle(ResolverStyle.STRICT);
 static LocalDateTime callTime(String value){
  if(value.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"))return LocalDateTime.parse(value,DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm",Locale.ROOT).withResolverStyle(ResolverStyle.STRICT));
  return LocalDateTime.parse(value,DATE);
 }
 static String nativeDate(String value){if(value==null||value.isBlank())return "";try{return callTime(value).format(DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm"));}catch(DateTimeException e){return "";}}
 static String val(Map<String,String> p,String k){return p.getOrDefault(k,"").trim();}
 static String phone(String s){String d=s.replaceAll("[\\s()\\-]","");if(d.matches("8[0-9]{10}"))d="+7"+d.substring(1);if(d.matches("7[0-9]{10}"))d="+"+d;if(d.matches("[0-9]{10}"))d="+7"+d;return d;}
 static boolean ruPhone(String s){try{var u=com.google.i18n.phonenumbers.PhoneNumberUtil.getInstance();var p=u.parse(phone(s),"RU");return u.isValidNumberForRegion(p,"RU") && !p.hasExtension();}catch(com.google.i18n.phonenumbers.NumberParseException e){return false;}}
 static Map<String,String> errors(Map<String,String> f){var e=new LinkedHashMap<String,String>();for(String k:List.of("name","lastname","middle_name"))if(val(f,k).isBlank()||val(f,k).length()>50)e.put(k,"Введите от 1 до 50 символов");if(!ruPhone(val(f,"phone_number")))e.put("phone_number","Введите российский номер");String mail=val(f,"from_email");if(mail.length()>30||!mail.matches("[^\\s@\\p{Cntrl}]+@[^\\s@.\\p{Cntrl}]+(?:\\.[^\\s@.\\p{Cntrl}]+)+"))e.put("from_email","Введите e-mail до 30 символов");if(val(f,"comment_text").length()>300)e.put("comment_text","Максимум 300 символов");try{if(!val(f,"time_of_calling").isEmpty())callTime(val(f,"time_of_calling"));}catch(DateTimeException x){e.put("time_of_calling","Укажите корректные дату и время по Москве");}if(!"on".equals(val(f,"consent")))e.put("consent","Подтвердите согласие");try{UUID.fromString(val(f,"intent"));}catch(Exception x){e.put("intent","Обновите форму");}return e;}
 static String fingerprint(Map<String,String> f,Long b){try{var d=MessageDigest.getInstance("SHA-256");for(String k:List.of("name","lastname","middle_name","phone_number","from_email","time_of_calling","comment_text","consent")){byte[] x=val(f,k).getBytes(StandardCharsets.UTF_8);d.update(java.nio.ByteBuffer.allocate(4).putInt(x.length).array());d.update(x);}return HexFormat.of().formatHex(d.digest(String.valueOf(b).getBytes(StandardCharsets.US_ASCII)));}catch(NoSuchAlgorithmException e){throw new IllegalStateException(e);}}
}
