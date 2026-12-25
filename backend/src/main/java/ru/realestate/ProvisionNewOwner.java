package ru.realestate;

import java.io.*;import java.nio.charset.StandardCharsets;import java.nio.file.*;import java.sql.*;import java.util.Arrays;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

/** Explicit offline operator command, never scanned as a Spring bean or reachable by HTTP. */
public final class ProvisionNewOwner {
 private ProvisionNewOwner(){}
 static final class Refusal extends Exception{Refusal(String s){super(s);}}
 static boolean exists(Connection c,String sql)throws SQLException{try(var q=c.prepareStatement(sql);var r=q.executeQuery()){r.next();return r.getBoolean(1);}}
 static void create(String user,String password)throws Exception{
  if(user==null||!user.matches("[A-Za-z][A-Za-z0-9._-]{2,63}")||password==null||password.length()<24||password.getBytes(StandardCharsets.UTF_8).length>64)throw new Refusal("Invalid new credentials; use 24-64 UTF-8 bytes for password.");
  String dbPass=Files.readString(Path.of("/run/secrets/db_pass"),StandardCharsets.UTF_8).strip();
  try(var c=DriverManager.getConnection("jdbc:postgresql://db:5432/estate?connectTimeout=5&socketTimeout=15","estate_app",dbPass)){
   c.setAutoCommit(false);
   try {
    try(var lock=c.createStatement()){lock.execute("set local lock_timeout to '5s'");lock.execute("lock table staff,staff_role,membership,group_role in share row exclusive mode");}
    if(!exists(c,"select exists(select 1 from import_batch) and exists(select 1 from staff where not enabled)"))throw new Refusal("Not an imported local database with inactive accounts.");
    if(exists(c,"select exists(select 1 from staff s where enabled and (exists(select 1 from staff_role r where r.staff_id=s.id and r.role='OWNER') or exists(select 1 from membership m join group_role g using(group_id) where m.staff_id=s.id and g.role='OWNER')))"))throw new Refusal("An active owner already exists; no changes made.");
    try(var q=c.prepareStatement("select exists(select 1 from staff where username=?)")){q.setString(1,user);try(var r=q.executeQuery()){r.next();if(r.getBoolean(1))throw new Refusal("This username already exists; choose a different, new username.");}}
    String encoded=new BCryptPasswordEncoder(12).encode(password);long id;
    try(var q=c.prepareStatement("insert into staff(username,pass_hash,enabled) values(?,?,true) returning id")){q.setString(1,user);q.setString(2,encoded);try(var r=q.executeQuery()){r.next();id=r.getLong(1);}}
    try(var q=c.prepareStatement("insert into staff_role(staff_id,role) values(?,'OWNER')")){q.setLong(1,id);q.executeUpdate();}
    try(var q=c.prepareStatement("insert into audit(staff_name,action,entity_id) values(?,'PROVISION_NEW_OWNER',?)")){q.setString(1,user);q.setLong(2,id);q.executeUpdate();}
    c.commit();
   }catch(Exception ex){c.rollback();throw ex;}
  }
 }
 public static void main(String[] args){try{var in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.UTF_8));if(!"NEW-OWNER".equals(in.readLine()))throw new Refusal("Missing operator acknowledgement.");String user=in.readLine();String password=in.readLine();create(user,password);System.out.println("New owner created. Historical logins remain unchanged.");}catch(Refusal e){System.err.println(e.getMessage());System.exit(2);}catch(Exception e){System.err.println("Owner provision failed. No credentials or database values were logged.");System.exit(3);}}
}
