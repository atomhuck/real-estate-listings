package ru.realestate;
import jakarta.servlet.http.HttpServletRequest;import org.springframework.http.*;import org.springframework.web.bind.annotation.*;import java.net.URI;
@RestController class CanonicalRoutes {
 @RequestMapping(path={"/form","/{n:[0-9]+}","/admin","/api-auth/login","/api-auth/logout"},method={RequestMethod.GET,RequestMethod.HEAD,RequestMethod.POST}) ResponseEntity<Void> slash(HttpServletRequest r){String path=r.getRequestURI()+"/",q=r.getQueryString();return ResponseEntity.status(r.getMethod().equals("POST")?307:301).location(URI.create(path+(q==null?"":"?"+q))).build();}
}
