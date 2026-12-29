package org.egovframe.backport;

import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.StringUtils;

/** 한 신청의 복수 선택값과 수정 사본을 서로 다른 Spring Core에서 처리한다. */
public final class VisitChoices {
    public static void main(String[] args) {
        LinkedMultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        for (String day : StringUtils.tokenizeToStringArray(args[0], ",")) {
            form.add("day", day);
        }
        LinkedMultiValueMap<String, String> edit = form.deepCopy();
        edit.get("day").remove(0);
        edit.add("day", "금");

        System.out.println("spring=" + StringUtils.class.getPackage().getImplementationVersion());
        System.out.println("original=" + form.get("day"));
        System.out.println("edited=" + edit.get("day"));
        System.out.println("first=" + edit.toSingleValueMap().get("day"));
    }
}
