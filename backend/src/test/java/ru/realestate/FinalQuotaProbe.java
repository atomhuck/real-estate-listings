package ru.realestate;
import java.nio.file.*;
/** Initializes only the disposable tmpfs directory required by FileQuotaProbe. */
public class FinalQuotaProbe{
 public static void main(String[] args)throws Exception{
 Path root=Path.of("/media");if(Files.getFileStore(root).getTotalSpace()>1024*1024)throw new IllegalStateException("Disposable fixture only");Files.createDirectories(root.resolve("images"));FileQuotaProbe.main(args);
 }
}
