Данный инструмент был создан для автоматизированного поиска информации в сети Darknet. Его основная задача — находить сайты с доменом .onion и анализировать их содержимое на предмет ключевых слов, которые задаёт пользователь.

Программа подключается через сеть Tor, чтобы обеспечить анонимность и доступ к скрытым ресурсам. В ней реализован отдельный модуль управления цепочкой Tor, который позволяет менять IP-адрес во время работы, что делает краулер более устойчивым и снижает риск блокировок.

Для обработки страниц я использовал библиотеку BeautifulSoup, которая позволяет извлекать текст и ссылки из HTML. Краулер не просто открывает сайты, но и углубляется на несколько уровней по найденным ссылкам, расширяя охват поиска. Найденные совпадения с ключевыми словами сохраняются в формате JSON, а также выводятся в удобном виде в консоль, включая контекст — несколько слов вокруг найденного ключевого слова.


This tool was created for the automated search of information in the Darknet. Its main task is to find websites with the .onion domain and analyze their content for keywords specified by the user.

The program connects through the Tor network to ensure anonymity and access to hidden resources. It includes a dedicated Tor control module that allows changing the IP address during operation, which makes the crawler more stable and reduces the risk of blocking.

For page processing, I used the BeautifulSoup library, which makes it possible to extract text and links from HTML. The crawler not only opens websites but also goes deeper through several levels of discovered links, expanding the scope of the search. The detected keyword matches are saved in JSON format and also displayed in a convenient way in the console, including the context — a few words around the found keyword.
