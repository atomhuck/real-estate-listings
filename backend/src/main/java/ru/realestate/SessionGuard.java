package ru.realestate;
import jakarta.servlet.*;import jakarta.servlet.http.*;import java.io.IOException;import org.springframework.jdbc.core.JdbcTemplate;import org.springframework.security.core.context.SecurityContextHolder;import org.springframework.web.filter.OncePerRequestFilter;
class SessionGuard extends OncePerRequestFilter {
 final JdbcTemplate db;SessionGuard(JdbcTemplate db){this.db=db;}
 protected void doFilterInternal(HttpServletRequest req,HttpServletResponse rsp,FilterChain chain)throws IOException,ServletException{var auth=SecurityContextHolder.getContext().getAuthentication();if(auth!=null&&auth.getPrincipal() instanceof StaffPrincipal p){var ok=db.queryForObject("select exists(select 1 from staff where username=? and enabled and auth_epoch=?)",Boolean.class,p.getUsername(),p.epoch);if(!Boolean.TRUE.equals(ok)){var s=req.getSession(false);if(s!=null)s.invalidate();SecurityContextHolder.clearContext();rsp.sendError(403);return;}}chain.doFilter(req,rsp);}
}
