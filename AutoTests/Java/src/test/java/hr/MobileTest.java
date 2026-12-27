package hr;

import com.microsoft.playwright.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

class MobileTest extends LocalBrowser {
    @Override void section(String key){
        id("menu-toggle").tap();
        id("nav-"+key).tap();
        page.locator("#content[data-ready='"+key+"'][aria-busy=false]").waitFor();
        assertFalse(id("sidebar").isVisible());
        if(key.equals("maps"))assertFalse(page.locator(".quick a[href='/create_test']").isVisible());
    }

    private void stroke(Locator canvas) {
        canvas.evaluate("c=>c.scrollIntoView({block:\"center\"})");
        var box=canvas.boundingBox();
        CDPSession dev=context.newCDPSession(page);
        try {
            for(int i=0;i<=6;i++){
                var args=new com.google.gson.JsonObject();
                args.addProperty("type",i==0?"touchStart":i==6?"touchEnd":"touchMove");
                var points=new com.google.gson.JsonArray();
                if(i<6){
                    var point=new com.google.gson.JsonObject();
                    point.addProperty("x",box.x+box.width*(.25+i*.1));
                    point.addProperty("y",box.y+box.height*.5);
                    points.add(point);
                }
                args.add("touchPoints",points);
                dev.send("Input.dispatchTouchEvent",args);
            }
            page.waitForFunction("()=>!document.querySelector('#undo').disabled");
        }finally{dev.detach();}
    }
    private void phone() { page.setViewportSize(390, 844); }

    private void width(String name) {
        String result = String.valueOf(page.evaluate("() => JSON.stringify({viewport:innerWidth,document:document.documentElement.scrollWidth,body:document.body.scrollWidth,oversized:[...document.querySelectorAll('body *')].filter(e => {const r=e.getBoundingClientRect();return r.width && (r.right > innerWidth+1 || r.left < -1) && getComputedStyle(e).position !== 'fixed'}).slice(0,8).map(e => e.tagName.toLowerCase()+'.'+e.className)})"));
        System.out.println("MOBILE " + name + " " + result);
        assertTrue((boolean)page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), name + " has horizontal document scrolling");
    }

    @Test void guestAndRegistration() {
        phone(); width("login");
        page.setViewportSize(320, 700); width("login-320");
        phone();
        page.locator("a[href='/register']").click();
        page.waitForURL(SITE + "/register"); width("register");
        page.setViewportSize(320, 700); width("register-320");
    }

    @Test @EnabledIfEnvironmentVariable(named="HR_ADMIN_PASSWORD", matches=".+")
    void adminSections() {
        phone(); login("admin",System.getenv("HR_ADMIN_PASSWORD"),"admin");
        page.locator("#content[data-ready='overview']").waitFor();
        width("overview");
        page.screenshot(new Page.ScreenshotOptions().setPath(java.nio.file.Path.of("target/mobile-overview.png")));
        page.setViewportSize(320, 700); width("overview-320"); phone();
        for(String key : new String[]{"people","teams","history","candidates","resumes","tests","results","maps","audit"}) {
            System.out.println("MOBILE section " + key);
            section(key); width(key);
        }
        page.navigate(SITE + "/create_test"); width("create_test");
        page.navigate(SITE + "/create_map"); width("create_map");
        page.setViewportSize(320, 700); width("create_map-320");
        id("menu-toggle").waitFor();
        Locator canvas=field("drawing-canvas");
        page.locator("#size-slider").evaluate("n=>{n.value=18;n.dispatchEvent(new Event('input'))}");
        String center="c=>c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data[0]";
        stroke(canvas);
        assertEquals(0,canvas.evaluate(center));
        page.screenshot(new Page.ScreenshotOptions().setPath(java.nio.file.Path.of("target/map-touch.png")));
        field("undo").scrollIntoViewIfNeeded();
        field("undo").tap();
        page.locator("#undo:disabled").waitFor();
        assertEquals(255,canvas.evaluate(center));
        page.setViewportSize(390,844);
        stroke(canvas);
        assertEquals(0,canvas.evaluate(center));
        field("eraser").tap();
        page.locator("#eraser.active").waitFor();
        stroke(canvas);
        assertEquals(255,canvas.evaluate(center));
        id("menu-toggle").tap();
        id("sidebar").waitFor();
        page.screenshot(new Page.ScreenshotOptions().setPath(java.nio.file.Path.of("target/drawer.png")));
        page.keyboard().press("Escape");
        assertFalse(id("sidebar").isVisible());
    }

    @Test @EnabledIfEnvironmentVariable(named="HR_DEMO_PASSWORD", matches=".+")
    void recruiterSections() {
        phone(); login("hr.demo@example.com",System.getenv("HR_DEMO_PASSWORD"),"hr");
        page.locator("#content[data-ready='candidates']").waitFor();
        width("hr-candidates");
        for(String key : new String[]{"resumes","tests","results","maps","reports","notes"}) {
            section(key); width("hr-" + key);
        }
    }

    @Test @EnabledIfEnvironmentVariable(named="EMPLOYEE_DEMO_PASSWORD", matches=".+")
    void employeePortal() {
        phone(); login("qa.one@example.com",System.getenv("EMPLOYEE_DEMO_PASSWORD"),"employee");
        page.locator("#skillsChart").waitFor();
        width("employee");
        page.setViewportSize(320, 700); width("employee-320");
    }

    @Test @EnabledIfSystemProperty(named="mobileCandidate", matches="true")
    void candidatePortal() {
        phone();
        String hrPassword=System.getenv("HR_DEMO_PASSWORD");
        assertNotNull(hrPassword,"Local demo HR account is required");
        login("hr.demo@example.com",hrPassword,"hr");
        String hrPhone=String.valueOf(page.evaluate("async () => (await (await fetch('/api/v1/auth/me')).json()).user.phone"));
        logout();
        String unique=UUID.randomUUID().toString().substring(0,8);
        String email="qa.mobile."+unique+"@example.com";
        String password=UUID.randomUUID()+"Aa1!";
        page.locator("a[href='/register']").click();
        page.waitForURL(SITE + "/register");
        page.check("input[value=candidate]");
        field("surname").fill("Playwright");
        field("name").fill("Мобильный");
        field("email").fill(email);
        field("phone").fill("73"+Long.toString(System.currentTimeMillis()).substring(4));
        field("password").fill(password);
        field("hr-phone").fill(hrPhone);
        field("vacancy").fill("QA");
        Response response=page.waitForResponse(SITE + "/api/v1/auth/register", () -> page.click("button[type=submit]"));
        assertEquals(201,response.status());
        page.waitForURL(SITE + "/");
        login(email,password,"candidate");
        page.locator("#candidate-body .box").waitFor();
        width("candidate-tests");
        for(String key : new String[]{"resume","contacts"}) {
            page.waitForResponse("**/api/v1/candidate/"+(key.equals("contacts")?"recruiter":"profile"),
                    () -> page.locator("nav a[href='#"+key+"']").click());
            width("candidate-"+key);
        }
        System.out.println("MOBILE candidate run " + unique);
    }

    @Test void repeatedRequest() {
        phone();
        AtomicInteger calls = new AtomicInteger();
        page.route("**/api/v1/auth/login", route -> { calls.incrementAndGet(); try {Thread.sleep(750);} catch (InterruptedException ex) {Thread.currentThread().interrupt();} route.resume(); });
        page.evaluate("""
            () => { const data={email:'missing@example.com',password:'invalid'};
              hrApi('auth/login',data).catch(showFailure);
              hrApi('auth/login',data).catch(showFailure); }
            """);
        page.waitForTimeout(1400);
        assertEquals(1,calls.get(),"Rapid repeated action must send one request");
        assertEquals("Неверный email или пароль",page.locator("#api-error").textContent());
        id("login-email").fill("missing@example.com");
        id("login-password").fill("invalid");
        page.evaluate("() => { const form=document.querySelector('[data-api=\"auth/login\"]'); form.requestSubmit(); form.requestSubmit(); }");
        assertTrue(id("login-submit").isDisabled(), "Submit button must stay disabled while request is pending");
        page.waitForTimeout(1400);
        assertEquals(2,calls.get(),"Double form submission must send one additional request");
        assertEquals("Неверный email или пароль",page.locator("#api-error").textContent());
        assertTrue(id("login-submit").isEnabled());
    }
}
