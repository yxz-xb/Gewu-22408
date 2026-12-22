package com.yantu22408.catalog;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger("yantu.api");

    private ResponseEntity<JsonNode> detail(int status, String message, HttpHeaders extra) {
        ObjectNode body = JsonUtil.mapper().createObjectNode();
        body.put("detail", message == null ? "请求失败" : message);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        if (extra != null) headers.putAll(extra);
        return new ResponseEntity<>(body, headers, HttpStatus.valueOf(status));
    }

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<JsonNode> handleApi(ApiException ex) {
        HttpHeaders headers = new HttpHeaders();
        ex.getHeaders().forEach(headers::set);
        return detail(ex.getStatus(), ex.getMessage(), headers);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<JsonNode> handleUnreadable(HttpMessageNotReadableException ex) {
        return detail(400, "请求参数格式不正确", null);
    }

    @ExceptionHandler({MissingServletRequestParameterException.class, MethodArgumentTypeMismatchException.class})
    public ResponseEntity<JsonNode> handleBadParam(Exception ex) {
        return detail(400, "请求参数不正确", null);
    }

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<JsonNode> handleMethod(HttpRequestMethodNotSupportedException ex) {
        return detail(405, "请求方法不支持", null);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<JsonNode> handleOther(Exception ex) {
        log.error("未处理的服务端异常", ex);
        return detail(500, "服务暂时不可用，请稍后重试", null);
    }
}
