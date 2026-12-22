package com.yantu22408.catalog;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.method.support.HandlerMethodArgumentResolver;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

import java.util.List;

@Configuration
public class WebConfig implements WebMvcConfigurer {

    private final UserArgumentResolver userArgumentResolver;
    private final AppProps props;

    public WebConfig(UserArgumentResolver userArgumentResolver, AppProps props) {
        this.userArgumentResolver = userArgumentResolver;
        this.props = props;
    }

    @Override
    public void addArgumentResolvers(List<HandlerMethodArgumentResolver> resolvers) {
        resolvers.add(userArgumentResolver);
    }

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        List<String> origins = props.corsOriginList();
        String[] patterns = origins.isEmpty() ? new String[]{"*"} : origins.toArray(new String[0]);
        registry.addMapping("/**")
                .allowedOriginPatterns(patterns)
                .allowedMethods("*")
                .allowedHeaders("*")
                .exposedHeaders("X-Request-ID")
                .allowCredentials(false)
                .maxAge(3600);
    }
}
