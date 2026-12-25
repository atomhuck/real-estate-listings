package ru.realestate;

import java.awt.image.BufferedImage;
import java.nio.file.*;
import javax.imageio.ImageIO;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ArchivedJfifMediaTest {
    @TempDir Path dir;
    MockMvc mvc;
    @BeforeEach void setup() throws Exception { Files.createDirectories(dir.resolve("images")); mvc=MockMvcBuilders.standaloneSetup(new Media(dir)).build(); }
    @Test void preservedJfifIsJpegThroughGetAndHeadIncludingEncodedFilename() throws Exception {
        String name="Дом №1 + 5% #тест.JFIF";
        Path f=dir.resolve("images").resolve(name);
        Assertions.assertTrue(ImageIO.write(new BufferedImage(2,2,BufferedImage.TYPE_INT_RGB),"jpeg",f.toFile()));
        byte[] original=Files.readAllBytes(f);
        mvc.perform(get("/media/images/{name}",name)).andExpect(status().isOk()).andExpect(content().contentType("image/jpeg"))
            .andExpect(header().string("X-Content-Type-Options","nosniff")).andExpect(content().bytes(original));
        mvc.perform(head("/media/images/{name}",name)).andExpect(status().isOk()).andExpect(content().contentType("image/jpeg"))
            .andExpect(header().string("X-Content-Type-Options","nosniff"));
    }
    @Test void invalidJfifAndUnlistedFilesStillNotServed() throws Exception {
        Files.write(dir.resolve("images/empty.jfif"),new byte[]{0,1,2});
        Files.writeString(dir.resolve("images/notes.txt"),"synthetic");
        mvc.perform(get("/media/images/empty.jfif")).andExpect(status().isNotFound());
        mvc.perform(get("/media/images/notes.txt")).andExpect(status().isNotFound());
        mvc.perform(get("/media/images/not-found.jfif")).andExpect(status().isNotFound());
    }
}
