from locust import HttpUser,task,between
class WebsiteUser(HttpUser):
    wait_time=between(1,3)
    @task
    def load_test(self):
        self.client.get('/api/v1/health')
        with self.client.post('/api/v1/auth/login',json={"email":"missing@example.invalid","password":"negative-test"},catch_response=True) as response:
            if response.status_code==401 and response.json().get('code')=='UNAUTHORIZED':response.success()
            else:response.failure('Expected 401')
