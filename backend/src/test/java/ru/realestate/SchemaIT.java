package ru.realestate;
import java.nio.file.*;import java.time.*;import java.util.*;import java.util.regex.*;import org.junit.jupiter.api.*;import static org.junit.jupiter.api.Assertions.*;import org.testcontainers.containers.*;import org.testcontainers.containers.startupcheck.*;import org.testcontainers.containers.wait.strategy.Wait;import org.testcontainers.images.builder.Transferable;import org.testcontainers.utility.MountableFile;
class SchemaIT{
 static void migrate(Network net,String pw,Integer predecessor){
  try(var m=new GenericContainer<>("eclipse-temurin:21-jre").withNetwork(net).withCopyToContainer(Transferable.of(pw),"/run/secrets/migrator").withCopyFileToContainer(MountableFile.forHostPath("target/krasnodar-1.0.0-local.jar"),"/tmp/app.jar").withStartupCheckStrategy(new OneShotStartupCheckStrategy().withTimeout(Duration.ofSeconds(75)))){
   if(predecessor==null)m.withEnv("MIGRATE_ONLY","1").withCommand("java","-jar","/tmp/app.jar");
   else m.withCopyFileToContainer(MountableFile.forHostPath("target/test-classes/ru/realestate/SchemaUpgradeProbe.class"),"/qa/ru/realestate/SchemaUpgradeProbe.class").withCommand("java","-Dlocal.test.target="+predecessor,"-Dloader.main=ru.realestate.SchemaUpgradeProbe","-Dloader.path=/qa","-cp","/tmp/app.jar","org.springframework.boot.loader.launch.PropertiesLauncher");m.start();
  }
 }
 static String sql(GenericContainer<?> pg,String statement)throws Exception{var result=pg.execInContainer("psql","-XAtq","-v","ON_ERROR_STOP=1","-U","postgres","-d","estate","-c",statement);assertEquals(0,result.getExitCode());return result.getStdout().trim();}
 @Test void migrateFreshUpgradeAndRepeatWithoutPublishedPorts()throws Exception{
  var pattern=Pattern.compile("V([0-9]+)__.+\\.sql");List<Integer> versions;
  try(var paths=Files.list(Path.of("src/main/resources/db/migration"))){versions=paths.map(p->pattern.matcher(p.getFileName().toString())).filter(Matcher::matches).map(m->Integer.parseInt(m.group(1))).sorted().toList();}assertTrue(versions.size()>=2);
  int predecessor=versions.contains(7)?5:versions.get(versions.size()-2);String pw=UUID.randomUUID().toString();
  try(Network net=Network.builder().createNetworkCmdModifier(c->c.withInternal(true)).build();
      var pg=new GenericContainer<>("postgres:17.11-bookworm").withNetwork(net).withNetworkAliases("db").withEnv("POSTGRES_PASSWORD",pw).withEnv("POSTGRES_DB","estate").withCopyToContainer(Transferable.of(pw),"/run/secrets/migrator").withCopyToContainer(Transferable.of(pw),"/run/secrets/app").withCopyFileToContainer(MountableFile.forHostPath("../ops/db/01-roles.sh",0755),"/docker-entrypoint-initdb.d/01-roles.sh").waitingFor(Wait.forLogMessage(".*database system is ready to accept connections.*\\n",2))){
    pg.start();assertTrue(pg.getContainerInfo().getHostConfig().getPortBindings().getBindings().isEmpty());
    migrate(net,pw,predecessor);assertEquals(String.valueOf(predecessor),sql(pg,"select max(version::integer) from flyway_schema_history where success"));
    sql(pg,"insert into building(id,name_text,price,pub_date,address_text,layout_text,builder,img) values(91,'upgrade fixture',10,now(),'test','fixture','fixture','images/test.png')");
    migrate(net,pw,null);migrate(net,pw,null);
    assertEquals(String.valueOf(versions.size()),sql(pg,"select count(*) from flyway_schema_history where success"));assertEquals("1",sql(pg,"select count(*) from building where id=91 and name_text='upgrade fixture' and price=10"));
    assertEquals("f|f|t",sql(pg,"select has_schema_privilege('estate_app','public','create'),has_table_privilege('estate_app','legacy_access_archive','select'),has_table_privilege('estate_app','lead','insert')"));
  }}
}
