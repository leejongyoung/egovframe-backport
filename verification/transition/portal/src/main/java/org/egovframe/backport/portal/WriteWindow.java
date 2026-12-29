package org.egovframe.backport.portal;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/** 재기동 전까지 모든 업무 경로에 같은 쓰기 정책을 적용한다. */
@Component
public final class WriteWindow {
    private final boolean paused;

    public WriteWindow(Environment environment) {
        paused = paused(environment);
    }

    static boolean paused(Environment environment) {
        return switch (environment.getProperty("portal.paused", "false")) {
            case "true" -> true;
            case "false" -> false;
            default -> throw new IllegalArgumentException("portal.paused는 true 또는 false여야 합니다.");
        };
    }

    public boolean paused() {
        return paused;
    }

    public void requireOpen() {
        if (paused) {
            throw new IllegalStateException("업무 변경이 일시 중단되었습니다.");
        }
    }
}
