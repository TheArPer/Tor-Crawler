import os
import sys
import time
import random
import requests
import socks
import socket
from urllib.parse import urljoin, urlparse, quote_plus
from bs4 import BeautifulSoup
from stem import Signal
from stem.control import Controller
from collections import Counter, deque
import re
import json
import logging
import threading
from queue import Queue


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("keyword_crawler.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("Crawler")


TOR_PROXY = "socks5h://127.0.0.1:9050"
TOR_CONTROL_PORT = 9051
TOR_CONTROL_PASSWORD = ""

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; rv:91.0) Gecko/20100101 Firefox/91.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:91.0) Gecko/20100101 Firefox/91.0",
    "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36"
]

SEARCH_ENGINES = {
    "ahmia": "http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/search/?q={}",
    "darksearch": "http://darksearch.io/api/search?query={}",
    "onionland": "http://3bbad7fauom4d6sgppalyqddsqbf5u5p56b5k5uk2zxsy3d6ey2jobad.onion/search?q={}",
    "torch": "http://xmh57jrknzkhv6y3ls3ubitzfqnkrwxhopf5aygthi7d6rplyvk3noyd.onion/cgi-bin/omega/omega?P={}"
}


class TorController:


    def __init__(self, control_port=TOR_CONTROL_PORT, password=TOR_CONTROL_PASSWORD):
        self.control_port = control_port
        self.password = password
        self.controller = None

    def __enter__(self):
        try:
            self.controller = Controller.from_port(port=self.control_port)
            if self.password:
                self.controller.authenticate(password=self.password)
            else:
                self.controller.authenticate()
            return self
        except Exception as e:
            logger.error(f"ошибка подключения к контроллеру Tor: {e}")
            return None

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.controller:
            self.controller.close()

    def change_identity(self):

        try:
            self.controller.signal(Signal.NEWNYM)
            logger.info("цепочка Tor изменена (новый IP)")
            time.sleep(5)
        except Exception as e:
            logger.error(f"ошибка при смене цепочки Tor: {e}")


class KeywordCrawler:


    def __init__(self, tor_proxy=TOR_PROXY):
        self.session = requests.Session()
        self.session.proxies = {'http': tor_proxy, 'https': tor_proxy}
        self.session.headers.update({'User-Agent': random.choice(USER_AGENTS)})

        socks.set_default_proxy(socks.SOCKS5, "127.0.0.1", 9050)
        socket.socket = socks.socksocket

        self.visited_urls = set()
        self.keyword = None
        self.found_results = []
        self.max_pages = 200
        self.max_depth = 5
        self.request_delay = (3, 8)
        self.search_engine = "ahmia"

        self.url_queue = Queue()
        self.threads = []
        self.lock = threading.Lock()

    def set_keyword(self, keyword):

        self.keyword = keyword.lower()
        logger.info(f"установлено ключевое слово для поиска: {self.keyword}")

    def get_random_delay(self):

        return random.uniform(*self.request_delay)

    def search_keyword(self):

        if not self.keyword:
            logger.error("ключевое слово не установлено")
            return []

        encoded_keyword = quote_plus(self.keyword)
        search_url = SEARCH_ENGINES[self.search_engine].format(encoded_keyword)

        try:
            logger.info(f"поиск в {self.search_engine} по запросу: {self.keyword}")
            response = self.session.get(search_url, timeout=30)

            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'lxml')
                results = []


                if self.search_engine == "ahmia":
                    for result in soup.select('.result'):
                        link = result.find('a', href=True)
                        if link and '.onion' in link['href']:
                            results.append(link['href'])

                elif self.search_engine == "onionland":
                    for result in soup.select('.result-title'):
                        link = result.find('a', href=True)
                        if link and '.onion' in link['href']:
                            results.append(link['href'])

                logger.info(f"найдено {len(results)} результатов поиска")
                return results
            else:
                logger.error(f"ошибка при поиске: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"ошибка при выполнении поиска: {e}")
            return []

    def extract_links(self, soup, base_url):

        links = []
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)


            if '.onion' in full_url and full_url not in self.visited_urls:
                links.append(full_url)

        return links

    def check_keyword(self, text, url):

        if not self.keyword:
            return False

        text_lower = text.lower()
        keyword_positions = [m.start() for m in re.finditer(re.escape(self.keyword), text_lower)]

        if keyword_positions:

            context = []
            for pos in keyword_positions[:3]:
                start = max(0, pos - 50)
                end = min(len(text), pos + len(self.keyword) + 50)
                context.append(text[start:end].replace('\n', ' ').strip())

            result = {
                'url': url,
                'keyword': self.keyword,
                'occurrences': len(keyword_positions),
                'context': context,
                'timestamp': time.time()
            }

            with self.lock:
                self.found_results.append(result)

            logger.info(f"найдено совпадение на {url} ({len(keyword_positions)} вхождений)")
            return True

        return False

    def process_page(self, url, depth):

        if url in self.visited_urls or depth > self.max_depth:
            return []

        try:
            time.sleep(self.get_random_delay())

            logger.info(f"обработка: {url} (глубина: {depth})")
            response = self.session.get(url, timeout=30)

            with self.lock:
                self.visited_urls.add(url)

            if response.status_code != 200:
                return []

            soup = BeautifulSoup(response.text, 'lxml')


            for element in soup(['script', 'style', 'meta', 'link']):
                element.decompose()


            text = soup.get_text(separator=' ', strip=True)


            self.check_keyword(text, url)


            if depth < self.max_depth:
                return self.extract_links(soup, url)

            return []

        except Exception as e:
            logger.error(f"ошибка при обработке {url}: {e}")
            return []

    def worker(self):

        while True:
            try:
                url, depth = self.url_queue.get(timeout=30)
                if url is None:
                    break

                new_links = self.process_page(url, depth)


                for link in new_links:
                    if link not in self.visited_urls:
                        self.url_queue.put((link, depth + 1))

                self.url_queue.task_done()

            except Exception as e:
                logger.error(f"ошибка в рабочем потоке: {e}")
                self.url_queue.task_done()

    def save_results(self, filename=None):

        if not filename:
            filename = f"keyword_results_{self.keyword}_{int(time.time())}.json"

        results = {
            'keyword': self.keyword,
            'search_engine': self.search_engine,
            'timestamp': time.time(),
            'total_visited': len(self.visited_urls),
            'total_found': len(self.found_results),
            'results': self.found_results
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        logger.info(f"результаты сохранены в {filename}")
        return filename

    def print_results(self):
        """Вывод результатов в терминал"""
        print(f"\n=== РЕЗУЛЬТАТЫ ПОИСКА: {self.keyword.upper()} ===")
        print(f"посещено страниц: {len(self.visited_urls)}")
        print(f"найдено совпадений: {len(self.found_results)}")
        print("=" * 60)

        for i, result in enumerate(self.found_results[:20], 1):
            print(f"{i}. URL: {result['url']}")
            print(f"   вхождений: {result['occurrences']}")
            print(f"   контекст: {' [...] '.join(result['context'])}")
            print("-" * 40)

        if len(self.found_results) > 20:
            print(f"... и еще {len(self.found_results) - 20} результатов")

    def run(self, num_threads=5):

        if not self.keyword:
            logger.error("ключевое слово не установлено")
            return

        logger.info("запуск Crawler")


        initial_urls = self.search_keyword()

        if not initial_urls:
            logger.error("не найдено начальных URL для поиска")
            return


        for url in initial_urls:
            self.url_queue.put((url, 0))


        for _ in range(num_threads):
            thread = threading.Thread(target=self.worker)
            thread.daemon = True
            thread.start()
            self.threads.append(thread)


        def tor_controller_task():
            with TorController() as controller:
                while not self.url_queue.empty():
                    time.sleep(random.randint(120, 300))  # Смена IP каждые 2-5 минут
                    if controller:
                        controller.change_identity()

        tor_thread = threading.Thread(target=tor_controller_task)
        tor_thread.daemon = True
        tor_thread.start()


        try:
            self.url_queue.join()


            for _ in range(num_threads):
                self.url_queue.put((None, 0))

            for thread in self.threads:
                thread.join()

        except KeyboardInterrupt:
            logger.info("получен сигнал прерывания. Остановка краулера...")


        self.save_results()
        self.print_results()

        logger.info("работа краулера завершена")



def main():

    print("=== DARKNET Crawler ===")
    print("Данный инструмент выполняет глубокий поиск по ключевому слову в Darknet")
    print("This tool performs a deep keyword search on the Darknet")
    print("Использовать осторожно, автор не несет никаких последствий")
    print("Use with caution, the author does not bear any consequences")
    print("Перед началом поиска, запустите браузер Tor")
    print("")
    print("=" * 50)


    keyword = input("введите ключевое слово для поиска: ").strip()
    if not keyword:
        print("ошибка: ключевое слово не может быть пустым")
        return


    print("\nдоступные поисковые системы:")
    for i, engine in enumerate(SEARCH_ENGINES.keys(), 1):
        print(f"{i}. {engine}")

    try:
        choice = int(input("\nвыберите поисковую систему (1-4): ").strip())
        engine_list = list(SEARCH_ENGINES.keys())
        if 1 <= choice <= len(engine_list):
            selected_engine = engine_list[choice - 1]
        else:
            selected_engine = "ahmia"
            print("используется поисковая система по умолчанию: ahmia")
    except:
        selected_engine = "ahmia"
        print("используется поисковая система по умолчанию: ahmia")


    crawler = KeywordCrawler()
    crawler.set_keyword(keyword)
    crawler.search_engine = selected_engine


    try:
        max_pages = int(input("максимальное количество страниц (по умолчанию 200): ").strip() or "200")
        crawler.max_pages = max_pages
    except:
        pass

    try:
        max_depth = int(input("максимальная глубина поиска (по умолчанию 5): ").strip() or "5")
        crawler.max_depth = max_depth
    except:
        pass

    print(f"\nЗапуск поиска по ключевому слову: {keyword}")
    print(f"Поисковая система: {selected_engine}")
    print(f"Максимальная глубина: {max_depth}")
    print(f"Максимальное количество страниц: {max_pages}")
    print("=" * 50)
    print("Поиск может занять значительное время...")

    #run
    crawler.run()


if __name__ == "__main__":
    main()