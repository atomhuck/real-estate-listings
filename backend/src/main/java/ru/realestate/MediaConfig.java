package ru.realestate;import org.springframework.context.annotation.Configuration;import org.springframework.web.servlet.config.annotation.*;import java.time.Duration;
@Configuration public class MediaConfig implements WebMvcConfigurer {public void addResourceHandlers(ResourceHandlerRegistry r){r.addResourceHandler("/static/**").addResourceLocations("classpath:/static/").setCachePeriod(86400);}}
