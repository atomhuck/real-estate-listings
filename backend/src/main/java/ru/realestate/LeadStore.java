package ru.realestate;
import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.Transactional;import org.springframework.jdbc.core.*;import org.springframework.web.server.ResponseStatusException;import org.springframework.http.HttpStatus;import java.util.*;import java.time.*;import javax.crypto.Mac;import javax.crypto.spec.SecretKeySpec;import java.security.SecureRandom;
@Service public class LeadStore {
 final JdbcTemplate db;final byte[] salt=new byte[32];LeadStore(JdbcTemplate db){this.db=db;new SecureRandom().nextBytes(salt);}
 String bucket(String addr){try{Mac mac=Mac.getInstance("HmacSHA256");mac.init(new SecretKeySpec(salt,"HmacSHA256"));return HexFormat.of().formatHex(mac.doFinal(addr.getBytes(java.nio.charset.StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}}
 @Transactional public void save(Map<String,String> p,Long building,String remote,String session){
 UUID id=UUID.fromString(p.get("intent"));String fp=LeadRules.fingerprint(p,building);
 // Serialize equal keys. Unique constraint remains the final backstop.
 db.query("select pg_advisory_xact_lock(?)",rs->{},id.getLeastSignificantBits());
 var old=db.queryForList("select body_fingerprint from lead where intent=?",String.class,id);if(!old.isEmpty()){if(!fp.equals(old.getFirst()))throw new ResponseStatusException(HttpStatus.CONFLICT,"Форма уже использована");return;}
 for(String bucketKey:List.of("ip:"+remote,"session:"+session)){int allowed=db.queryForObject("insert into lead_rate(bucket,window_start,count) values(?,now(),1) on conflict(bucket) do update set count=case when lead_rate.window_start<now()-interval '10 minutes' then 1 else lead_rate.count+1 end,window_start=case when lead_rate.window_start<now()-interval '10 minutes' then now() else lead_rate.window_start end returning count",Integer.class,bucket(bucketKey));if(allowed>(bucketKey.startsWith("ip:")?300:30))throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS);}
 String name=null;if(building!=null){var ns=db.queryForList("select name_text from building where id=? for key share",String.class,building);if(ns.isEmpty())throw new ResponseStatusException(HttpStatus.NOT_FOUND);name=ns.getFirst();}
 String date=LeadRules.val(p,"time_of_calling");var when=date.isEmpty()?null:LeadRules.callTime(date).atZone(ZoneId.of("Europe/Moscow")).toOffsetDateTime();
 long lead=db.queryForObject("insert into lead(name,lastname,middle_name,phone_number,from_email,time_of_calling,comment_text,source,building_id,building_snapshot,accepted_at,consent_at,consent_version,intent,body_fingerprint) values(?,?,?,?,?,?,?,?,?,?,now(),now(),'1',?,?) returning id",Long.class,LeadRules.val(p,"name"),LeadRules.val(p,"lastname"),LeadRules.val(p,"middle_name"),LeadRules.phone(LeadRules.val(p,"phone_number")),LeadRules.val(p,"from_email"),when,LeadRules.val(p,"comment_text"),building==null?"GENERAL":"BUILDING",building,name,id,fp);
 db.update("insert into notification_outbox(lead_id,message_id) values(?,?)",lead,UUID.randomUUID());}
}
