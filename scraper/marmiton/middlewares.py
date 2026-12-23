import random

# Quelques identités de navigateurs réels (Chrome, Safari, Firefox sur Mac et Windows)
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]


class RandomUserAgentMiddleware:
    """Avant chaque requête, choisit un User-Agent au hasard dans la liste.

    Un site qui voit 1000 requêtes avec exactement la même identité "robot" peut
    nous bloquer ; varier l'identité rend le scraper plus discret (conseil du cours).
    """

    def process_request(self, request, spider):
        request.headers["User-Agent"] = random.choice(USER_AGENTS)
