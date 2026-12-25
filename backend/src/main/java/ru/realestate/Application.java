package ru.realestate;
import org.springframework.boot.*;import org.springframework.boot.autoconfigure.*;import org.springframework.scheduling.annotation.*;import org.flywaydb.core.Flyway;import java.nio.file.*;
@SpringBootApplication @EnableScheduling public class Application{
 public static void main(String[] args)throws Exception{
 if("1".equals(System.getenv("MIGRATE_ONLY"))){Flyway.configure().dataSource("jdbc:postgresql://db:5432/estate","estate_migrator",Files.readString(Path.of("/run/secrets/migrator")).strip()).load().migrate();return;}
 var app=new SpringApplication(Application.class);app.addInitializers(new LabBoundary());app.run(args);}
}
