package ru.realestate;
import org.springframework.security.core.userdetails.User;import org.springframework.security.core.authority.SimpleGrantedAuthority;import java.util.*;
public class StaffPrincipal extends User{
 final long epoch;StaffPrincipal(String user,String hash,boolean active,List<String> roles,long epoch){this(user,hash,active,roles,List.of(),epoch);}StaffPrincipal(String user,String hash,boolean active,List<String> roles,List<String> grants,long epoch){super(user,hash,active,true,true,true,java.util.stream.Stream.concat(roles.stream().map(r->"ROLE_"+r),grants.stream().filter(OfficeRights.labels::containsKey).map(r->"O_"+r)).map(SimpleGrantedAuthority::new).toList());this.epoch=epoch;}
}
