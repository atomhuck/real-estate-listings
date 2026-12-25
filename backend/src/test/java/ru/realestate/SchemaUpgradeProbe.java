package ru.realestate;
import java.nio.file.*;import org.flywaydb.core.Flyway;
/** Test-only synthetic predecessor, never shipped inside the release JAR. */
public class SchemaUpgradeProbe {public static void main(String[] args)throws Exception{
 int v=Integer.parseInt(System.getProperty("local.test.target"));if(v<1||v>99)throw new IllegalArgumentException();
 Flyway.configure().target(Integer.toString(v)).dataSource("jdbc:postgresql://db:5432/estate","estate_migrator",Files.readString(Path.of("/run/secrets/migrator")).strip()).load().migrate();
}}
