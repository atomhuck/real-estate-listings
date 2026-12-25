package ru.realestate;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import java.util.*;

final class OfficeRights {
 static final Map<String,String> labels;
 static { Map<String,String> m=new LinkedHashMap<>();
  m.put("CAT_VIEW","Просматривать каталог");m.put("CAT_ADD","Добавлять жилые комплексы");m.put("CAT_CHANGE","Редактировать ЖК и вложения");m.put("CAT_DELETE","Удалять жилые комплексы");
  m.put("LEAD_VIEW","Просматривать обращения");m.put("LEAD_ADD","Добавлять обращения вручную");m.put("LEAD_CHANGE","Редактировать обращения");m.put("LEAD_RETRY","Повторять уведомления после проверки");labels=Collections.unmodifiableMap(m);}
 static boolean has(Authentication a,String code){if(a==null||!labels.containsKey(code))return false;
  return a.getAuthorities().stream().map(x->x.getAuthority()).anyMatch(p->p.equals("ROLE_OWNER")||p.equals("O_"+code)||(p.equals("ROLE_EDITOR")&&code.startsWith("CAT_"))||(p.equals("ROLE_MANAGER")&&code.startsWith("LEAD_")));}
 static boolean area(Authentication a,String prefix){return labels.keySet().stream().filter(k->k.startsWith(prefix)).anyMatch(k->has(a,k));}
 static boolean allowed(Authentication a,HttpServletRequest r){
  String p=r.getServletPath();boolean read=r.getMethod().equals("GET")||r.getMethod().equals("HEAD");
  if(p.equals("/admin/")||p.equals("/admin/profile/"))return area(a,"CAT_")||area(a,"LEAD_");
  if(p.startsWith("/admin/catalog/")||p.startsWith("/admin/newbuildings/building/")){
    if(p.equals("/admin/catalog/0/")||p.equals("/admin/newbuildings/building/add/"))return has(a,"CAT_ADD");
    if(p.contains("/selection/")||p.endsWith("/delete"))return has(a,"CAT_DELETE");
    return read?area(a,"CAT_"):has(a,"CAT_CHANGE");}
  if(p.startsWith("/admin/leads/")||p.startsWith("/admin/newbuildings/person/")){
    if(p.contains("/selection/"))return a!=null&&a.getAuthorities().stream().anyMatch(x->x.getAuthority().equals("ROLE_OWNER"));if(p.endsWith("/add/"))return has(a,"LEAD_ADD");if(p.endsWith("/retry"))return has(a,"LEAD_RETRY");
    if(p.endsWith("/delete"))return a!=null&&a.getAuthorities().stream().anyMatch(x->x.getAuthority().equals("ROLE_OWNER"));
    return read?area(a,"LEAD_"):has(a,"LEAD_CHANGE");}return false;
 }
 static List<String> checked(List<String> codes){var set=new TreeSet<String>();if(codes!=null)set.addAll(codes);if(!labels.keySet().containsAll(set))Admin.bad();return List.copyOf(set);}
}
