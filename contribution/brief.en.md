# Show how to find a source JAR for an eGov build in the runtime README

> For review by the eGovFrame Center · Unsubmitted, unpublished draft

I propose adding **one `spring-webmvc` example** below the library version table in the runtime README. It would show readers how to go from a version in the table to the files distributed by the Center. No code or dependencies would change.

1. In the [root POM](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L508-L514) for `v5.1.0-Beta-2`, check the [Spring Framework BOM version](https://github.com/eGovFramework/egovframe-runtime/blob/617153f5854ed707b93a3783f2b95743035460b1/pom.xml#L73). [That BOM](https://maven.egovframe.go.kr/maven/org/springframework/spring-framework-bom/6.2.19-egov.2/spring-framework-bom-6.2.19-egov.2.pom) manages `spring-webmvc` at `6.2.19-egov.2`.
2. Check the coordinates `org.springframework:spring-webmvc:6.2.19-egov.2` in the [module POM](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2.pom), then find the [source JAR](https://maven.egovframe.go.kr/maven/org/springframework/spring-webmvc/6.2.19-egov.2/spring-webmvc-6.2.19-egov.2-sources.jar) with the same coordinates and the `sources` classifier.

An application may package a different version, and the source JAR alone cannot establish which fix commits were included.

## Questions for the Center

1. Would you welcome a README PR addressing just the part of [#503](https://github.com/eGovFramework/egovframe-runtime/issues/503) about finding published files? If public links identify the tag or commit used to build this module and list the Spring commits incorporated, I would like to include them.
2. Separately from the README change, for `5.1.0-Beta-2`, `CVE-2026-40984` appears in the [update instructions FAQ](https://www.egovframe.go.kr/home/faqinfo/faqinfoRead.do?menuNo=68&faqId=FAQ_0000000000000944) but not in the [release notice](https://egovframe.go.kr/home/ntt/nttRead.do?pagerOffset=0&searchKey=&searchValue=&menuNo=74&bbsId=6&nttId=1972). Which list should readers cite for this runtime’s remediation history?

The scope of Spring Boot support is a separate discussion in [#505](https://github.com/eGovFramework/egovframe-runtime/issues/505) and would stay outside this example.
