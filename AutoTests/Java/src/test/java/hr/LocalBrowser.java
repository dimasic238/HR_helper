package hr;

import com.microsoft.playwright.*;
import org.junit.jupiter.api.*;
import static com.microsoft.playwright.assertions.PlaywrightAssertions.assertThat;
import static org.junit.jupiter.api.Assertions.*;

abstract class LocalBrowser {
    static final String SITE = "http://127.0.0.1:5781";
    static Playwright playwright;
    static Browser browser;
    BrowserContext context;
    Page page;

    @BeforeAll static void startBrowser() {
        playwright = Playwright.create();
        browser = playwright.chromium().launch(new BrowserType.LaunchOptions()
                .setChannel("msedge")
                .setHeadless(!Boolean.getBoolean("headed"))
                .setSlowMo(Double.parseDouble(System.getProperty("delay","0"))));
    }

    @BeforeEach void open() {
        boolean mobile = this instanceof MobileTest;
        context = browser.newContext(new Browser.NewContextOptions()
                .setViewportSize(mobile ? 390 : 1366, mobile ? 844 : 850)
                .setIsMobile(mobile).setHasTouch(mobile)
                .setDeviceScaleFactor(mobile ? 2 : 1).setBaseURL(SITE));
        context.setDefaultTimeout(9000);
        page = context.newPage();
        Response response = page.navigate(SITE + "/");
        assertEquals(200, response.status(), "Start HR Helper on port 5781");
        assertEquals(SITE + "/", page.url());
        assertThat(id("login-submit")).isVisible();
    }

    Locator id(String name) { return page.getByTestId(name); }
    Locator field(String name) { return page.locator("#" + name); }

    void login(String email, String password, String role) {
        id("login-email").fill(email);
        id("login-password").fill(password);
        Response response = page.waitForResponse(SITE + "/api/v1/auth/login",
                () -> id("login-submit").click());
        assertEquals(200, response.status(), "Login failed for " + role);
        page.waitForURL(SITE + "/" + role);
    }

    void logout() {
        page.navigate(SITE + "/logout");
        page.waitForURL(SITE + "/");
        assertThat(id("login-submit")).isVisible();
    }

    void section(String key) {
        id("nav-" + key).click();
        assertThat(page.locator("#content[data-ready='" + key + "'][aria-busy=false]")).isVisible();
        assertThat(id("sidebar")).isVisible();
    }

    @AfterEach void close() {
        try {
            if (page != null && page.url().startsWith(SITE + "/") && !page.url().equals(SITE + "/")) {
                context.request().post(SITE + "/api/v1/auth/logout",
                        com.microsoft.playwright.options.RequestOptions.create().setData(java.util.Map.of()));
            }
        } finally {
            if (context != null) context.close();
        }
    }

    @AfterAll static void stopBrowser() {
        if (browser != null) browser.close();
        if (playwright != null) playwright.close();
    }
}
