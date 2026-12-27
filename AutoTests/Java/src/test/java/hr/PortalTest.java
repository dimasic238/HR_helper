package hr;

import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import com.microsoft.playwright.Response;
import static com.microsoft.playwright.assertions.PlaywrightAssertions.assertThat;
import static org.junit.jupiter.api.Assertions.*;

class PortalTest extends LocalBrowser {
    @Test @DisplayName("Логин admin и почта проходят валидацию, ошибочный адрес отклоняется")
    void loginValidation() {
        for (String value : new String[]{"admin","user@example.com","broken",""}) {
            id("login-email").fill(value);
            assertEquals(value.equals("admin") || value.contains("@"),
                    id("login-email").evaluate("el => el.checkValidity()"));
        }
    }

    @Test @DisplayName("Показ и скрытие пароля сохраняют введённое значение")
    void passwordVisibility() {
        id("login-password").fill("demo-value");
        page.locator(".pw-toggle").click();
        assertThat(id("login-password")).hasAttribute("type","text");
        page.locator(".pw-toggle").click();
        assertThat(id("login-password")).hasAttribute("type","password");
        assertThat(id("login-password")).hasValue("demo-value");
    }

    @Test @DisplayName("Ошибка входа без технического идентификатора")
    void failedLogin() {
        id("login-email").fill("ui-" + java.util.UUID.randomUUID() + "@example.com");
        id("login-password").fill("Invalid-demo");
        Response r = page.waitForResponse(SITE + "/api/v1/auth/login", () -> id("login-submit").click());
        assertEquals(401,r.status());
        assertTrue(r.headers().get("content-type").contains("application/json"));
        assertNotNull(r.headers().get("x-request-id"));
        assertThat(id("api-error")).hasText("Неверный email или пароль");
        assertThat(page).hasURL(SITE + "/");
    }

    @Test @DisplayName("Регистрация на телефоне, поля по ролям и возврат ко входу")
    void registration() {
        page.setViewportSize(390,844);
        page.locator("a[href='/register']").click();
        assertThat(field("hr-phone")).isVisible();
        page.check("input[value=hr]");
        assertThat(field("vacancy")).isHidden();
        assertThat(field("hr-phone")).isHidden();
        page.check("input[value=candidate]");
        assertThat(field("vacancy")).isVisible();
        assertEquals(true,page.evaluate("document.documentElement.scrollWidth <= innerWidth"));
        page.locator(".registration-back").click();
        assertThat(page).hasURL(SITE + "/login");
        assertThat(id("login-submit")).isVisible();
    }

    @Test @DisplayName("Гость не может открыть кабинет и журнал аудита")
    void guest() {
        assertEquals(401,context.request().get(SITE + "/api/v1/admin/audit/accounts").status());
        page.navigate(SITE + "/admin");
        assertThat(page).hasURL(SITE + "/login");
    }

    @Test @EnabledIfEnvironmentVariable(named="HR_ADMIN_PASSWORD", matches=".+")
    @DisplayName("Администратор, постоянное меню, фильтры, аудит и выход")
    void admin() {
        login("admin",System.getenv("HR_ADMIN_PASSWORD"),"admin");
        assertThat(id("filter-all")).isVisible();
        id("sidebar").evaluate("el => el.dataset.uiMarker = 'original'");
        for(String role : new String[]{"all","hr","employee","candidate"}) {
            id("filter-"+role).click();
            assertThat(id("filter-"+role)).hasAttribute("aria-pressed","true");
            assertThat(field("directory").locator(".box")).isVisible();
            if (!role.equals("candidate")) assertThat(page.locator(".score-link")).hasCount(0);
        }
        for(String key : new String[]{"people","teams","history","candidates","tests","results","audit"}) {
            section(key);
            assertThat(id("sidebar")).hasAttribute("data-ui-marker","original");
        }
        for(String key : new String[]{"login","sessions","events","stats","errors","accounts"}) {
            page.locator("[data-mode='"+key+"']").click();
            assertThat(field("content").locator(".box")).isVisible();
        }
        id("logout").click();
        assertThat(page).hasURL(SITE + "/");
        assertEquals(401,context.request().get(SITE + "/api/v1/auth/me").status());
    }
}
