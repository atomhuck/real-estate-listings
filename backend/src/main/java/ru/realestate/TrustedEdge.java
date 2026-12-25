package ru.realestate;

import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.URI;
import java.util.*;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.*;
import org.springframework.core.Ordered;
import org.springframework.web.filter.OncePerRequestFilter;

/** Only the exact protected proxy socket + mounted token can establish the public HTTPS scheme. */
@Configuration
@Profile("production")
class TrustedEdge {
 @Bean FilterRegistrationBean<Gate> productionEdgeFilter(ProductionConfig cfg){
  var f=new FilterRegistrationBean<>(new Gate(cfg));f.setOrder(Ordered.HIGHEST_PRECEDENCE+5);f.addUrlPatterns("/*");return f;
 }
 static final class Gate extends OncePerRequestFilter{
  final ProductionConfig cfg;Gate(ProductionConfig cfg){this.cfg=cfg;}
  static boolean hidden(String n){String k=n.toLowerCase(Locale.ROOT);return k.equals("forwarded")||k.equals("x-real-ip")||k.startsWith("x-forwarded-")||k.startsWith("x-estate-edge-")||k.equals("x-estate-client-ip");}
  static boolean one(HttpServletRequest r,String h,String expected){var values=Collections.list(r.getHeaders(h));return values.size()==1&&Objects.equals(expected,values.getFirst());}
  static boolean health(HttpServletRequest r){return Set.of("127.0.0.1","::1","0:0:0:0:0:0:0:1").contains(r.getRemoteAddr())&&Set.of("GET","HEAD").contains(r.getMethod())&&Set.of("/actuator/health/readiness","/actuator/health/liveness").contains(r.getRequestURI());}
  @Override protected void doFilterInternal(HttpServletRequest r,HttpServletResponse res,FilterChain next)throws ServletException,IOException{
   if(health(r)){next.doFilter(r,res);return;}
   var tokens=Collections.list(r.getHeaders("X-Estate-Edge-Token"));
   if(!cfg.edgeAddress.equals(r.getRemoteAddr())||tokens.size()!=1||!cfg.tokenMatches(tokens.getFirst())||!one(r,"Host",cfg.authority)||!one(r,"X-Forwarded-Proto","https")){
    res.sendError(HttpServletResponse.SC_BAD_REQUEST);return;
   }
   var clients=Collections.list(r.getHeaders("X-Estate-Client-IP"));
   String client=clients.size()==1&&ProductionConfig.ipLiteral(clients.getFirst())?clients.getFirst():r.getRemoteAddr();
   HttpServletRequest wrapped=new HttpServletRequestWrapper(r){
    @Override public boolean isSecure(){return true;}
    @Override public String getScheme(){return "https";}
    @Override public String getServerName(){return cfg.host;}
    @Override public int getServerPort(){return cfg.publicPort;}
    @Override public StringBuffer getRequestURL(){return new StringBuffer(cfg.origin+getRequestURI());}
    @Override public String getRemoteAddr(){return client;}
    @Override public String getRemoteHost(){return client;}
    @Override public String getHeader(String n){return hidden(n)?null:super.getHeader(n);}
    @Override public Enumeration<String> getHeaders(String n){return hidden(n)?Collections.emptyEnumeration():super.getHeaders(n);}
    @Override public Enumeration<String> getHeaderNames(){return Collections.enumeration(Collections.list(super.getHeaderNames()).stream().filter(n->!hidden(n)).toList());}
   };
   next.doFilter(wrapped,new RedirectResponse(res,cfg,r.getRequestURI()));
  }
 }
 /** Tomcat may otherwise turn a relative sendRedirect into absolute HTTP using the raw connector scheme.
  * Only the verified same-origin public HTTPS authority is ever emitted. */
 static final class RedirectResponse extends HttpServletResponseWrapper{
  final ProductionConfig cfg;final String requestPath;
  RedirectResponse(HttpServletResponse res,ProductionConfig cfg,String path){super(res);this.cfg=cfg;requestPath=path;}
  String safeLocation(String location){
   try{
    if(location==null||location.isEmpty()||location.indexOf(13)>=0||location.indexOf(10)>=0||location.startsWith("//"))throw new IllegalArgumentException();
    URI x=URI.create(location), target;
    if(x.isAbsolute()){
     if(!Set.of("http","https").contains(x.getScheme())||!cfg.authority.equals(x.getRawAuthority())||x.getRawUserInfo()!=null)throw new IllegalArgumentException();
     String path=x.getRawPath()==null||x.getRawPath().isEmpty()?"/":x.getRawPath();
     target=URI.create(cfg.origin+path+(x.getRawQuery()==null?"":"?"+x.getRawQuery())+(x.getRawFragment()==null?"":"#"+x.getRawFragment()));
    }else{
     if(x.getRawAuthority()!=null)throw new IllegalArgumentException();
     target=URI.create(cfg.origin+requestPath).resolve(x);
    }
    if(!"https".equals(target.getScheme())||!cfg.authority.equals(target.getRawAuthority())||target.getRawUserInfo()!=null)throw new IllegalArgumentException();
    return target.toASCIIString();
   }catch(Exception ex){throw new IllegalArgumentException("Unsafe redirect location");}
  }
  @Override public void setHeader(String n,String value){super.setHeader(n,"Location".equalsIgnoreCase(n)&&value!=null?safeLocation(value):value);}
  @Override public void addHeader(String n,String value){super.addHeader(n,"Location".equalsIgnoreCase(n)&&value!=null?safeLocation(value):value);}
  @Override public String encodeRedirectURL(String url){return safeLocation(url);}
  @Override public void sendRedirect(String location)throws IOException{sendRedirect(location,SC_FOUND,true);}
  @Override public void sendRedirect(String location,int status)throws IOException{sendRedirect(location,status,true);}
  @Override public void sendRedirect(String location,boolean clear)throws IOException{sendRedirect(location,SC_FOUND,clear);}
  @Override public void sendRedirect(String location,int status,boolean clear)throws IOException{
   if(isCommitted())throw new IllegalStateException("Response already committed");
   String safe=safeLocation(location);
   if(clear)resetBuffer();
   super.setStatus(status);super.setHeader("Location",safe);flushBuffer();
  }
 }

}
