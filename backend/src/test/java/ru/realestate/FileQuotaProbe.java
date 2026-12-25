package ru.realestate;
import java.awt.image.BufferedImage;import java.io.*;import java.nio.file.*;import java.util.Random;import javax.imageio.ImageIO;import org.springframework.web.multipart.MultipartFile;import org.springframework.transaction.support.TransactionSynchronizationManager;
public class FileQuotaProbe{
 public static void main(String[] args)throws Exception{if(Files.getFileStore(Path.of("/media/images")).getTotalSpace()>1024*1024)throw new IllegalStateException("Must use small disposable tmpfs");
 var im=new BufferedImage(512,512,BufferedImage.TYPE_INT_RGB);var rnd=new Random(71);for(int y=0;y<512;y++)for(int x=0;x<512;x++)im.setRGB(x,y,rnd.nextInt());var out=new ByteArrayOutputStream();ImageIO.write(im,"PNG",out);byte[] bytes=out.toByteArray();MultipartFile f=new MultipartFile(){public String getName(){return "photo";}public String getOriginalFilename(){return "fixture.png";}public String getContentType(){return "image/png";}public boolean isEmpty(){return false;}public long getSize(){return bytes.length;}public byte[] getBytes(){return bytes;}public InputStream getInputStream(){return new ByteArrayInputStream(bytes);}public void transferTo(File d)throws IOException{throw new IOException("unused");}};
 TransactionSynchronizationManager.initSynchronization();boolean failed=false;try{new Admin(null,null).store(f);}catch(IOException e){failed=true;}finally{TransactionSynchronizationManager.clearSynchronization();}
 if(!failed)throw new IllegalStateException("bounded write did not fail");try(var files=Files.list(Path.of("/media/images"))){if(files.findAny().isPresent())throw new IllegalStateException("Partial file remains");}System.out.println("PASS: bounded ENOSPC, no partial user file");
 }
}
