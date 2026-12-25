package ru.realestate;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Media {
    private final Path mediaDirectory;
    public Media() { this(Path.of("/media")); }
    // Enables a true HTTP fixture without touching a machine's /media directory.
    Media(Path mediaDirectory) { this.mediaDirectory=mediaDirectory; }

    @GetMapping("/media/{*path}")
    ResponseEntity<Resource> get(@PathVariable String path) throws IOException {
        Path root=mediaDirectory.toRealPath();
        String rel=path.startsWith("/")?path.substring(1):path;
        if (rel.isBlank() || rel.indexOf('\\')>=0 || rel.contains(":")) throw notFound();
        Path file=root.resolve(rel).normalize();
        if (!file.startsWith(root) || !Files.isRegularFile(file) || !file.toRealPath().startsWith(root)) throw notFound();
        String n=file.getFileName().toString().toLowerCase(Locale.ROOT);
        String type;
        if (n.endsWith(".jpg") || n.endsWith(".jpeg")) type="image/jpeg";
        else if (n.endsWith(".jfif") && jpegSignature(file)) type="image/jpeg";
        else if (n.endsWith(".png")) type="image/png";
        else if (n.endsWith(".webp")) type="image/webp";
        else if (n.endsWith(".gif")) type="image/gif";
        else throw notFound();
        return ResponseEntity.ok().contentType(MediaType.parseMediaType(type))
            .header("X-Content-Type-Options","nosniff").body(new FileSystemResource(file));
    }
    private static boolean jpegSignature(Path file) throws IOException {
        try (var in=Files.newInputStream(file)) {
            return in.read()==0xff && in.read()==0xd8 && in.read()==0xff;
        }
    }
    private static ResponseStatusException notFound() { return new ResponseStatusException(HttpStatus.NOT_FOUND); }
}
