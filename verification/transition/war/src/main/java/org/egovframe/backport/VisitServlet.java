package org.egovframe.backport;

import java.io.IOException;

import jakarta.servlet.ServletContext;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import static java.nio.charset.StandardCharsets.UTF_8;

public final class VisitServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws IOException {
        request.setCharacterEncoding(UTF_8);
        HttpSession session = request.getSession();
        synchronized (session) {
            Integer previous = (Integer) session.getAttribute("visits");
            int visits = previous == null ? 1 : previous + 1;
            session.setAttribute("visits", visits);
            response.setIntHeader("X-Visit-Count", visits);
        }
        doGet(request, response);
    }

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
