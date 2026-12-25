package ru.realestate;
import java.nio.file.*;import java.util.*;import org.springframework.web.server.ResponseStatusException;
public class MediaMatrix{
 public static void main(String[] args)throws Exception{Path root=Path.of("/media/images");if(Files.getFileStore(root).getTotalSpace()>1024*1024)throw new IllegalStateException("bounded fixture only");var media=new Media();
 for(String ext:List.of("jpeg","jpg","png","gif","webp")){String p="temporary."+ext;Files.write(root.resolve(p),new byte[]{0,1,2});if(media.get("/images/"+p).getStatusCode().value()!=200)throw new IllegalStateException();Files.delete(root.resolve(p));}
 Files.writeString(root.resolve("sample.txt"),"fixture");for(String name:List.of("","/images/sample.txt","/images/missing.png","bad:fixture.png","folder\\fixture.png")){try{media.get(name);throw new IllegalStateException("rejection missing");}catch(ResponseStatusException ok){if(ok.getStatusCode().value()!=404)throw ok;}}
 System.out.println("PASS: file types and invalid media requests");}
}
