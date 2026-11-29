from html.parser import HTMLParser
import re
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.hidden = 0; self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript', 'template'): self.hidden += 1
        if not self.hidden: self.parts.append(' ')
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript', 'template'): self.hidden = max(0, self.hidden-1)
        if not self.hidden: self.parts.append(' ')
    def handle_data(self, data):
        if not self.hidden: self.parts.append(data)
def to_text(data):
    parser = Parser(); parser.feed(data)
    return re.sub(r'\s+', ' ', ''.join(parser.parts)).strip()
