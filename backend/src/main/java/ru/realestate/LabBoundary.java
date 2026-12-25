package ru.realestate;
import org.springframework.context.ApplicationContextInitializer;import org.springframework.context.ConfigurableApplicationContext;import org.springframework.core.env.Environment;
class LabBoundary implements ApplicationContextInitializer<ConfigurableApplicationContext>{
 public void initialize(ConfigurableApplicationContext c){Environment e=c.getEnvironment();if(!"jdbc:postgresql://db:5432/estate".equals(e.getProperty("spring.datasource.url"))||!"estate_app".equals(e.getProperty("spring.datasource.username")))throw new IllegalStateException("Lab database target rejected");String smtp=e.getProperty("spring.mail.host");boolean local="mailpit".equals(smtp)||"faultmail".equals(smtp)&&"true".equals(System.getenv("LAB_FAULT_TEST"));if(!local||!"1025".equals(e.getProperty("spring.mail.port"))||e.containsProperty("spring.mail.username")||e.containsProperty("spring.mail.jndi-name"))throw new IllegalStateException("Lab mail target rejected");}
}
