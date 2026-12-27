package hr;

import com.microsoft.playwright.*;
import com.microsoft.playwright.options.SelectOption;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;
import static com.microsoft.playwright.assertions.PlaywrightAssertions.assertThat;

@EnabledIfSystemProperty(named = "hire", matches = "true")
class HiringTest extends LocalBrowser {
    private final String run = UUID.randomUUID().toString().substring(0, 12);
    private final String digits = Long.toString(System.currentTimeMillis()).substring(4);
    private final String password = UUID.randomUUID() + "Aa1!";
    private final String hrPhone = "71" + digits;
    private final String phone = "72" + digits;
    private final String hr = "qa.hr." + run + "@example.com";
    private final String applicant = "qa.candidate." + run + "@example.com";
    private final String title = "Java QA " + run;

    private void register(boolean recruiter) {
        page.locator("a[href='/register']").click();
        page.check("input[value=" + (recruiter ? "hr" : "candidate") + "]");
        field("surname").fill("Playwright");
        field("name").fill(recruiter ? "Анна" : "Иван");
        field("email").fill(recruiter ? hr : applicant);
        field("phone").fill(recruiter ? hrPhone : phone);
        field("password").fill(password);
        if (!recruiter) {
            field("hr-phone").fill(hrPhone);
            field("vacancy").fill("QA");
        }
        Response r = page.waitForResponse(SITE + "/api/v1/auth/register",
                () -> page.click("button[type=submit]"));
        assertEquals(201,r.status());
        page.waitForURL(SITE + "/");
    }

    private void assign() {
        login(hr,password,"hr");
        assertThat(field("content")).containsText(applicant);
        page.locator("main a[href='/create_test']").first().click();
        assertThat(field("num_questions")).isVisible();
        assertTrue(field("num_questions").boundingBox().width > 600);
        field("num_questions").fill("1");
        page.click("button[type=submit]");
        String testId = field("testId").inputValue();
        field("testName").fill(title);
        page.fill(".question-text","Сколько будет 2 + 2?");
        page.fill(".question-points","2");
        page.selectOption(".question-type","single");
        page.fill(".question-options","3\n4");
        page.selectOption(".correct-answer",new SelectOption().setLabel("4"));
        page.click("#testForm button[type=submit]");
        page.waitForURL(SITE + "/hr#tests");
        Locator choices = field("candidate_" + testId);
        assertThat(choices.locator("option")).hasCount(1);
        assertThat(choices).containsText(phone);
        id("assign-" + testId).click();
        assertThat(field("content")).hasAttribute("data-ready","results");
        assertThat(field("content")).containsText(title);
        logout();
    }

    private void answer() {
        login(applicant,password,"candidate");
        assertThat(field("candidate-body")).containsText(title);
        page.locator("a[href*='take_test']").click();
        page.check("input[type=radio][value='4']");
        page.click("#testForm button[type=submit]");
        assertThat(page.locator("#detail h2")).hasText("Ваш результат: 2 из 2");
        logout();
    }

    @Test @DisplayName("Регистрация HR и кандидата → назначение теста → оценка → найм → вход сотрудника")
    void hiringJourney() {
        System.out.println("QA run: " + run);
        register(true);
        register(false);
        assign();
        answer();
        login(hr,password,"hr");
        section("results");
        Locator row = page.locator("#content tbody tr").filter(new Locator.FilterOptions().setHasText(title));
        assertThat(row).containsText("2 / 2");
        row.locator("a[href*='test_results']").click();
        assertThat(field("total-score")).hasText("2");
        page.fill(".score-input","1");
        // At 1366px the sidebar overlaps the submit button.
        page.locator("#resultsForm button[type=submit]").press("Enter");
        assertThat(page).hasURL(SITE + "/hr");
        assertThat(id("api-error")).hasText("Изменения сохранены");
        section("results");
        assertThat(row).containsText("1 / 2");
        section("candidates");
        Locator person = page.locator("#content tbody tr").filter(new Locator.FilterOptions().setHasText(applicant));
        assertThat(person).containsText(phone);
        person.getByText("Нанять").click();
        field("position").fill("QA");
        for (String skill : new String[]{"creativity","tech_skills","communication","time_management","teamwork"})
            field(skill).fill("8");
        Response hired = page.waitForResponse(r -> r.url().endsWith("/hire") && r.request().method().equals("POST"),
                () -> page.click("#evaluationForm button[type=submit]"));
        assertEquals(200,hired.status());
        assertThat(field("evaluationModal")).isHidden();
        logout();
        login(applicant,password,"employee");
        assertThat(page.locator(".user-name")).containsText(phone);
        assertThat(page.locator("h1").first()).containsText("Портал сотрудника");
        logout();
    }
}
