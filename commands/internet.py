import urllib.request
import xml.etree.ElementTree as ET

def handle_internet_commands(text_lower, raw_text):
    """
    Handles live internet queries like Weather and Top News.
    """
    # 1. Weather
    if any(w in text_lower for w in ["weather", "mausam", "temperature", "wehter", "weahter"]):
        if any(w in text_lower for w in ["batao", "btao", "kaisa", "what", "check", "aaj"]):
            try:
                # Try to extract city name
                import re
                city = ""
                match_ka = re.search(r'([a-z]+) ka (?:weather|mausam|temperature|wehter|weahter)', text_lower)
                match_in = re.search(r'(?:weather|mausam|temperature|wehter|weahter) in ([a-z]+)', text_lower)
                
                if match_ka:
                    city = match_ka.group(1)
                elif match_in:
                    city = match_in.group(1)
                    
                url = f"https://wttr.in/{city}?format=3" if city else "https://wttr.in/?format=3"
                
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=5) as response:
                    weather = response.read().decode('utf-8').strip()
                print(f"[COMMAND LOG] Executing weather query.")
                return f"Bhai, mausam ka update yeh hai: {weather}"
            except Exception as e:
                return "Bhai, internet ya server se weather fetch karne mein issue aaya."

    # 2. News
    if "news" in text_lower or "khabar" in text_lower or "samachar" in text_lower:
        if any(w in text_lower for w in ["taaza", "latest", "aaj ki", "tell", "read", "batao", "suna"]):
            try:
                # Fetch Top Google News RSS (India)
                req = urllib.request.Request("https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=5) as response:
                    xml_data = response.read()
                
                root = ET.fromstring(xml_data)
                headlines = []
                for item in root.findall('./channel/item')[:3]:
                    headlines.append(item.find('title').text)
                
                if headlines:
                    resp = "Aaj ki top 3 taaza khabrein yeh hain:\n"
                    for i, h in enumerate(headlines):
                        resp += f"{i+1}. {h}\n"
                    print(f"[COMMAND LOG] Executing news query.")
                    return resp.strip()
                return "Koi fresh news nahi mili bhai."
            except Exception as e:
                return "Bhai, news fetch karne mein problem hui. Internet connection check karo."
                
    return None
