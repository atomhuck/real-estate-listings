package ru.realestate;
import java.nio.file.*;import java.util.*;import java.io.*;import java.awt.image.BufferedImage;import javax.imageio.ImageIO;
import org.springframework.web.server.ResponseStatusException;import org.springframework.transaction.support.*;import org.springframework.web.multipart.MultipartFile;
/** Direct file boundary probe; runs only in an isolated 1 MiB tmpfs container, no host media path. */
public class FinalMediaMatrix{
 static void reject(Media m,String name)throws Exception{try{m.get(name);throw new IllegalStateException("Media boundary failed");}catch(ResponseStatusException x){if(x.getStatusCode().value()!=404)throw x;}}
 static MultipartFile sample()throws Exception{
 var b=new ByteArrayOutputStream();if(!ImageIO.write(new BufferedImage(4,4,BufferedImage.TYPE_INT_RGB),"PNG",b))throw new IllegalStateException();byte[] raw=b.toByteArray();
 return new MultipartFile(){public String getName(){return "synthetic";}public String getOriginalFilename(){return "fixture.png";}public String getContentType(){return "image/png";}public boolean isEmpty(){return false;}public long getSize(){return raw.length;}public byte[] getBytes(){return raw;}public InputStream getInputStream(){return new ByteArrayInputStream(raw);}public void transferTo(File d)throws IOException{throw new IOException("unused");}};
 }
 public static void main(String[] args)throws Exception{
 Path root=Path.of("/media"),images=root.resolve("images");if(Files.getFileStore(root).getTotalSpace()>1024*1024)throw new IllegalStateException("Disposable fixture only");Files.createDirectories(images);
 var m=new Media();for(String ext:List.of("jpeg","jpg","png","gif","webp")){String p="fixture."+ext;Files.write(images.resolve(p),new byte[]{0,1,2});for(String route:List.of("images/"+p,"/images/"+p)){var response=m.get(route);if(response.getStatusCode().value()!=200||!"nosniff".equals(response.getHeaders().getFirst("X-Content-Type-Options")))throw new IllegalStateException("Media response");}Files.delete(images.resolve(p));}
 Files.writeString(images.resolve("sample.txt"),"fixture");Path outside=Path.of("/tmp/local-boundary-fixture.png");Files.write(outside,new byte[]{1,2,3});
 Files.createSymbolicLink(images.resolve("link.png"),outside);
 for(String route:List.of("","/images/sample.txt","/images/missing.png","bad:fixture.png","folder\\fixture.png","../tmp/local-boundary-fixture.png","/images/link.png"))reject(m,route);
 Files.delete(images.resolve("sample.txt"));Files.delete(images.resolve("link.png"));Files.delete(outside);
 var a=new Admin(null,null);
 for(int status:List.of(TransactionSynchronization.STATUS_COMMITTED,TransactionSynchronization.STATUS_ROLLED_BACK)){
  TransactionSynchronizationManager.initSynchronization();
  Path f=null;try{f=root.resolve(a.store(sample()));if(!Files.isRegularFile(f))throw new IllegalStateException("Synthetic write missing");var callbacks=TransactionSynchronizationManager.getSynchronizations();if(callbacks.size()!=1)throw new IllegalStateException("Compensation missing");callbacks.forEach(c->c.afterCompletion(status));if(Files.exists(f)!=(status==TransactionSynchronization.STATUS_COMMITTED))throw new IllegalStateException("Compensation differs");}finally{TransactionSynchronizationManager.clearSynchronization();if(f!=null)Files.deleteIfExists(f);}
 }
 Files.delete(images);Files.createSymbolicLink(images,Path.of("/tmp"));
 try{a.store(sample());throw new IllegalStateException("Unsafe synthetic parent accepted");}catch(ResponseStatusException x){if(x.getStatusCode().value()!=400)throw x;}
 Files.delete(images);
 System.out.println("PASS: named media/MIME, lexical and symbolic confined paths, committed/rollback file lifecycle, unsafe destination rejection");
 }
}
