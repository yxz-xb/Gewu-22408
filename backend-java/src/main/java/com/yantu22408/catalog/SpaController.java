package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.TimeUnit;

/** 托管前端构建产物（frontend/dist）并支持 SPA 路由回退。 */
@RestController
public class SpaController {

    private static final Map<String, String> MIME = Map.ofEntries(
            Map.entry("html", "text/html;charset=UTF-8"),
            Map.entry("js", "application/javascript;charset=UTF-8"),
            Map.entry("mjs", "application/javascript;charset=UTF-8"),
            Map.entry("css", "text/css;charset=UTF-8"),
            Map.entry("json", "application/json;charset=UTF-8"),
            Map.entry("svg", "image/svg+xml"),
            Map.entry("png", "image/png"),
            Map.entry("jpg", "image/jpeg"),
            Map.entry("jpeg", "image/jpeg"),
            Map.entry("webp", "image/webp"),
            Map.entry("gif", "image/gif"),
            Map.entry("ico", "image/x-icon"),
            Map.entry("woff", "font/woff"),
            Map.entry("woff2", "font/woff2"),
            Map.entry("ttf", "font/ttf"),
            Map.entry("map", "application/json"),
            Map.entry("txt", "text/plain;charset=UTF-8"),
            Map.entry("xml", "application/xml")
    );

    private final AppProps props;

    public SpaController(AppProps props) {
        this.props = props;
    }

    private static String contentType(Path path) {
        String name = path.getFileName().toString().toLowerCase(Locale.ROOT);
        int dot = name.lastIndexOf('.');
        if (dot >= 0) {
            String ct = MIME.get(name.substring(dot + 1));
            if (ct != null) return ct;
        }
        try {
            String probed = Files.probeContentType(path);
            if (probed != null) return probed;
        } catch (Exception ignored) {
            // ignore
        }
        return MediaType.APPLICATION_OCTET_STREAM_VALUE;
    }

    @GetMapping("/{*path}")
    public ResponseEntity<?> serve(@PathVariable(value = "path", required = false) String rawPath) {
        String path = rawPath == null ? "" : rawPath;
        while (path.startsWith("/")) path = path.substring(1);
        if (path.equals("api") || path.startsWith("api/")) {
            throw ApiException.notFound("接口不存在");
        }
        Path base = Paths.get(props.getStaticDir()).toAbsolutePath().normalize();
        Path index = base.resolve("index.html");
        if (!path.isEmpty()) {
            try {
                Path candidate = base.resolve(path).normalize();
                if (candidate.startsWith(base) && Files.isRegularFile(candidate)) {
                    boolean asset = path.startsWith("assets/");
                    return ResponseEntity.ok()
                            .contentType(MediaType.parseMediaType(contentType(candidate)))
                            .cacheControl(asset ? CacheControl.maxAge(365, TimeUnit.DAYS).cachePublic()
                                    : CacheControl.noCache())
                            .body(new FileSystemResource(candidate));
                }
            } catch (Exception ignored) {
                // fall through to index
            }
        }
        if (Files.isRegularFile(index)) {
            ResponseEntity.BodyBuilder builder = ResponseEntity.ok()
                    .contentType(MediaType.parseMediaType("text/html;charset=UTF-8"))
                    .header("Cache-Control", "no-cache, no-store, must-revalidate");
            Resource resource = new FileSystemResource(index);
            return builder.body(resource);
        }
        ObjectNode out = JsonUtil.obj();
        out.put("message", "前端尚未构建。请在 frontend 目录执行 npm install && npm run build，或将 STATIC_DIR 指向构建产物目录。");
        out.put("api", "/docs");
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON).body(out);
    }
}
