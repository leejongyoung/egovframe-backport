package org.egovframe.backport;

import java.io.IOException;

import jakarta.servlet.ServletContext;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import static java.nio.charset.StandardCharsets.UTF_8;

public final class VisitServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws IOException {
        ServletContext context = getServletContext();
        response.setContentType("text/plain");
        response.setCharacterEncoding(UTF_8);
        response.getWriter().write(context.getServerInfo() + " | Servlet " + context.getEffectiveMajorVersion()
                + "." + context.getEffectiveMinorVersion() + " | " + request.getRequestURI()
                + ": " + request.getParameter("area") + "\n");
    }
}
